import re
from datetime import timedelta

import markdown
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Case as Switch
from django.db.models import Count, IntegerField, Q, Value, When
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import get_language, gettext
from django.views.decorators.http import require_POST

from .access import FINANCE, ROLES, require
from .catalog import ACTIONS, BANK, ROUTES, describe, fields
from .domain import RULE, Conflict, Invalid, field, must, sha
from .erp import apply_csv, journal, preview
from .intake import attach, enqueue
from .legacy import ORIGINAL
from .models import Case, Control, Purchase, Source, System, read, seal
from .services import ROLES as ALLOWED
from .services import change, erp_current, refresh, refresh_locked
from .templatetags.labels import ui


def asset(request, file):
    paths = {
        "mark.svg": "assets/brand/SVG/OpenInvoCheck-Horizontal-Inverse.svg",
        "favicon.svg": "assets/brand/Favicon/favicon.svg",
        "style.css": "oic/style.css",
    }
    if file not in paths:
        raise Http404
    return FileResponse(open(settings.BASE / paths[file], "rb"))


def demo_login(request):
    if request.method == "POST" and request.POST.get("role") in ROLES:
        role = request.POST["role"]
        username = (
            ORIGINAL[role] if not User.objects.filter(username=role).exists() else role
        )
        user = get_object_or_404(
            User, username=username, is_active=True, groups__name=role
        )
        login(request, user)
        return redirect("/")
    options = sorted(ROLES, key=lambda role: role != "Accounts Payable")
    return render(request, "login.html", {"options": options})


def health(request):
    ok = System.objects.filter(
        pk=1, buyer=settings.BUYER, profile=settings.PROFILE
    ).exists()
    return JsonResponse({"ready": ok}, status=200 if ok else 503)


@login_required
def home(request):
    if not request.user.groups.filter(name__in=FINANCE).exists():
        return redirect("/operations/")
    refresh()
    q = (
        request.POST.get("q", "").strip()[:100]
        if request.method == "POST"
        else request.session.get("q", "")
    )
    request.session["q"] = q
    # Older bookmarks stored the queue selection in the route parameter.
    route = request.GET.get("route", "")
    queue = request.GET.get("queue", route)
    if queue not in ("mine", "closed"):
        queue = ""
    if route not in ROUTES:
        route = ""
    qs = Case.objects.filter(closed=queue == "closed")
    if q:
        qs = qs.filter(
            Q(number__icontains=q) | Q(supplier__icontains=q) | Q(order__icontains=q)
        )
    if queue == "mine":
        qs = qs.filter(owner=request.user.username)
    counts = {
        row["route"]: row["n"] for row in qs.values("route").annotate(n=Count("id"))
    }
    if route:
        qs = qs.filter(route=route)
    rank = Switch(
        *(When(route=r, then=Value(i)) for i, r in enumerate(ROUTES)),
        default=4,
        output_field=IntegerField(),
    )
    ordering = {
        "date": "due",
        "-date": "-due",
        "name": "supplier",
        "-name": "-supplier",
        "recent": "-updated",
    }
    sort = request.GET.get("sort")
    if sort not in ordering:
        sort = ""
    criteria = [ordering[sort]] if sort else [rank, "due"]
    page = Paginator(qs.order_by(*criteria, "id"), 25).get_page(
        1 if request.method == "POST" else request.GET.get("page")
    )
    for c in page:
        describe(c)
        c.details = c.data()
    return render(
        request,
        "home.html",
        dict(
            page=page,
            q=q,
            active=route,
            queue=queue,
            sort=sort,
            total=sum(counts.values()),
            stats=[(k, v, counts.get(k, 0)) for k, v in ROUTES.items()],
        ),
    )


def action_data(request):
    return {
        k: v
        for k, v in request.POST.items()
        if k not in ("csrfmiddlewaretoken", "version")
    }


def documentation(name):
    folder = "oic/locale/de/docs" if get_language() == "de" else "docs"
    return (settings.BASE / folder / name).read_text()


def article(id, guide=None):
    guide = guide or documentation("planning/External-checks.md")
    if id in ("F04", "F05"):
        text = guide.split("## " + id + " · ")[1].split("\n## ")[0].split("\n<a id=")[0]
        return markdown.markdown("### " + text, extensions=["tables"])
    for row in guide.splitlines():
        if row.startswith("| " + id + " · "):
            name, step, check = row.strip("|").split("|")
            return markdown.markdown(
                f"### {name.strip()}\n\n{step.strip()}\n\n**{gettext('Check')}**\n\n{check.strip()}".replace(
                    "(#f04)", "(/help/?q=F04)"
                )
                .replace("(#f05)", "(/help/?q=F05)")
                .replace("(../Implementation.md)", "(/help/?doc=plan)")
            )
    return ""


@login_required
def detail(request, pk, action=None):
    require(request.user, *FINANCE)
    error = None
    status = 200
    if action and action not in ALLOWED:
        raise Http404
    if action:
        require(request.user, *ALLOWED[action])
    if request.method == "POST":
        try:
            change(
                request.user,
                pk,
                request.POST.get("version"),
                action,
                action_data(request),
            )
            messages.success(request, "Case updated.")
            return redirect("case", pk=pk)
        except Case.DoesNotExist:
            raise Http404
        except Conflict as exc:
            error, status = str(exc), 409
        except Invalid as exc:
            error, status = str(exc), 400
    with transaction.atomic():
        case = get_object_or_404(Case.objects.select_for_update(), pk=pk)
        refresh_locked(case)
    describe(case)
    data = case.data()
    roles = set(request.user.groups.values_list("name", flat=True))
    allowed = {key for key, rs in ALLOWED.items() if roles.intersection(rs)}
    if case.closed:
        allowed.clear()
    if case.route not in ("SECOND_REVIEW", "STANDARD") or data.get("review"):
        allowed.discard("review")
    if not data.get("review"):
        allowed.discard("reconcile")
    if case.route == "BLOCKED":
        allowed.intersection_update(["report", "assign", "payment"])
    priority = {
        "F09": "report",
        "F04": "callback",
        "F05": "bank",
        "F07": "review",
        "F06": "sight",
        "F03": "channel",
    }.get(case.help_id)
    if data.get("review"):
        priority = "reconcile"
    actions = [(key, ACTIONS[key][0]) for key in ACTIONS if key in allowed]
    from .observation import RESULTS

    if data.get("bank_job"):
        actions = [item for item in actions if item[0] != "bank"]
    ctx = dict(
        erp_current=erp_current(),
        sample=case.assessments.filter(version=case.version).first(),
        options=RESULTS.items(),
        bank_enabled="bank" in settings.CONNECTIONS
        and bool(data.get("erp"))
        and not data.get("journal")
        and not case.closed
        and case.route != "BLOCKED",
        back=request.GET.get("back", "")
        if request.GET.get("back", "").startswith("/?")
        else "/",
        c=case,
        d=data,
        bank=BANK.get(data.get("bank", {}).get("result", "pending")),
        primary=dict(actions).get(priority),
        actions=actions,
        rule=RULE,
        priority=priority,
        error=error,
        action=action,
        status=status,
        events=case.events.all()[:50],
        helptext=article(case.help_id),
    )
    if action:
        title, id, notice = ACTIONS[action]
        values = data["payment"] if action == "payment" else {}
        if status == 400:
            values = action_data(request)
        ctx.update(
            title=title,
            notice=notice,
            fields=fields(action, values),
            helptext=article(id),
        )
    return render(request, "case.html", ctx, status=status)


@login_required
def imports(request):
    require(request.user, "Procurement", "Accounts Payable")
    rows = None
    entries = None
    error = None
    if request.method == "POST":
        try:
            mode = request.POST.get("mode")
            if mode == "journal":
                request.session.pop("journal", None)
                file = request.FILES.get("file")
                must(file, "File missing.")
                raw = file.read(2_000_001)
                entries = journal(raw, request.user)
                request.session["journal"] = seal(raw.decode("utf-8-sig"))
            elif mode == "match":
                saved = request.session.pop("journal", None)
                must(saved, "Preview expired.")
                must(
                    sha(saved.encode()) == request.POST.get("batch"),
                    "Another preview is open. Check the file again.",
                )
                count = len(journal(read(saved).encode(), request.user, apply=True))
                messages.success(request, f"{count} journal entries reconciled.")
            elif mode == "apply":
                require(request.user, "Procurement")
                saved = request.session.pop("csv", None)
                must(saved, "Preview expired.")
                must(
                    sha(saved.encode()) == request.POST.get("batch"),
                    "Another preview is open. Check the file again.",
                )
                count = apply_csv(read(saved).encode(), request.user.username)
                messages.success(request, f"{count} orders updated.")
            elif mode == "csv":
                require(request.user, "Procurement")
                request.session.pop("csv", None)
                file = request.FILES.get("file")
                must(file, "File missing.")
                raw = file.read(2_000_001)
                rows = preview(raw)
                request.session["csv"] = seal(raw.decode("utf-8-sig"))
            else:
                require(request.user, "Accounts Payable")
                if mode == "retry":
                    Source.objects.filter(
                        pk=request.POST.get("id"), status="Error", case=None
                    ).update(status="Queued", error="", attempts=0)
                else:
                    file = request.FILES.get("file")
                    must(file, "Document missing.")
                    source, new = enqueue(
                        file.read(10_000_001), file.name, request.user.username
                    )
                    messages.info(
                        request,
                        "Queued for processing."
                        if new
                        else "This file was already imported.",
                    )
            if rows is None and entries is None:
                return redirect("imports")
        except Invalid as exc:
            error = str(exc)
        except ValidationError:
            error = "Invalid import ID."
    return render(
        request,
        "imports.html",
        dict(
            rows=rows,
            entries=entries,
            batch=sha(
                request.session.get("journal" if entries else "csv", "").encode()
            ),
            error=error,
            sources=Source.objects.order_by("-created")[:40],
            orders=Purchase.objects.count(),
        ),
    )


@login_required
def manual(request, pk):
    require(request.user, "Accounts Payable")
    src = get_object_or_404(Source, id=pk, status="Visual check")
    error = None
    if request.method == "POST":
        try:
            case = attach(
                pk,
                dict(
                    raw=action_data(request),
                    kind="PDF · Manual",
                    digest=src.document_digest or src.digest,
                ),
            )
            return redirect("case", pk=case.pk)
        except Invalid as exc:
            error = str(exc)
    return render(
        request,
        "manual.html",
        dict(
            source=src,
            fields=fields("manual", request.POST),
            error=error,
            helptext=article("F06"),
        ),
    )


@login_required
def original(request, pk):
    require(request.user, *FINANCE)
    src = get_object_or_404(Source, id=pk)
    response = HttpResponse(
        settings.CIPHER.decrypt(bytes(src.original)),
        content_type="application/octet-stream",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="Document-{pk}.{src.label.rsplit(".", 1)[-1].lower()}"'
    )
    return response


@login_required
def suppliers(request):
    require(request.user, *FINANCE)
    page = Paginator(Purchase.objects.order_by("number"), 40).get_page(
        request.GET.get("page")
    )
    for item in page:
        item.details = read(item.payload)
    return render(request, "suppliers.html", dict(page=page))


CONTROLS = {
    f"B{i:02}": title
    for i, title in enumerate(
        [
            "Host and package",
            "DNS and HTTPS",
            "Sign-in and permissions",
            "ERP export",
            "Access and logging",
            "Restore",
            "Updates and outages",
            "Optional connections",
            "ERP checkpoint",
            "Rule or key changes",
        ],
        1,
    )
}


@login_required
def operations(request):
    require(request.user, "Operations")
    state = System.objects.get(pk=1)
    cutoff = timezone.now() - timedelta(seconds=90)
    checks = [
        (
            "Database",
            connection.vendor,
            connection.vendor == "postgresql" or settings.DEMO,
            "B01",
        ),
        (
            "Worker",
            state.heartbeat,
            state.heartbeat and state.heartbeat > cutoff,
            "B01",
        ),
        (
            "Parser",
            state.parser if settings.ISOLATED else "Demo without network isolation",
            settings.ISOLATED and state.parser and state.parser > cutoff,
            "B01",
        ),
        ("Internal HTTPS access", request.get_host(), request.is_secure(), "B02"),
        (
            "Sign-in",
            "Demo" if settings.DEMO else "OIDC with MFA",
            not settings.DEMO,
            "B03",
        ),
        ("ERP import", state.last_csv, bool(state.last_csv), "B04"),
        (
            "Failed imports",
            str(Source.objects.filter(status="Error").count()),
            not Source.objects.filter(status="Error").exists(),
            "B04",
        ),
    ]
    from .models import ConnectionState

    for name, label in (
        ("mail", "IMAP"),
        ("bank", "BAV job processor"),
        ("erp", "ERP over HTTPS"),
    ):
        if name in settings.CONNECTIONS:
            last = ConnectionState.objects.filter(pk=name).first()
            checks.append(
                (
                    label,
                    last.updated if last else None,
                    last
                    and last.healthy
                    and last.updated > timezone.now() - timedelta(minutes=10),
                    "B08",
                )
            )
    controls = []
    guide = documentation("planning/External-checks.md")
    for code, title in CONTROLS.items():
        last = Control.objects.filter(code=code).first()
        result = (
            ("expired" if last.expires <= timezone.now() else last.result)
            if last
            else "open"
        )
        controls.append(
            dict(
                code=code,
                title=title,
                guide=article(code, guide),
                last=last,
                result=result,
                ref=read(last.evidence)["reference"] if last else "",
            )
        )
    return render(
        request,
        "operations.html",
        dict(
            checks=checks,
            controls=controls,
            pending=Source.objects.filter(status="Queued").count(),
        ),
    )


@login_required
def help_page(request):
    guides = {
        "plan": "Implementation.md",
        "ux": "planning/UX.md",
        "ops": "Operations.md",
        "connections": "Connections.md",
    }
    q = request.GET.get("q", "").strip()[:80]
    doc = request.GET.get("doc") if not q else None
    if doc in guides:
        content = documentation(guides[doc])
        content = re.sub(r"\[([^\]]+)\]\((?!https?://|#)[^)]+\)", r"\1", content)
        html = markdown.markdown(content, extensions=["tables", "toc", "fenced_code"])
        return render(request, "help.html", {"content": html, "doc": doc})

    guide = documentation("planning/External-checks.md")
    tasks = {"F": [], "B": []}
    results = []
    for line in guide.splitlines():
        if not re.match(r"^\| [BF]\d\d · ", line):
            continue
        code, name = line.split("|")[1].strip().split(" · ", 1)
        if q:
            if re.fullmatch(r"[BF]\d\d", q.upper()) and q.upper() != code:
                continue
            text = article(code, guide)
            if q.casefold() in (line + re.sub("<[^>]+>", "", text)).casefold():
                results.append(text)
        else:
            tasks[code[0]].append((code, name))
    if q:
        html = (
            "".join(results)
            or "<p>"
            + gettext("No results. Search for callback, ERP or a task ID.")
            + "</p>"
        )
        return render(request, "help.html", {"q": q, "content": html})

    groups = [
        (gettext("Invoice review"), tasks["F"]),
        (gettext("Operations"), tasks["B"]),
    ]
    return render(request, "help.html", {"tasks": groups})


@login_required
def sample(request):
    require(request.user, "Procurement")
    return FileResponse(
        open(settings.BASE / "examples/orders.csv", "rb"), as_attachment=True
    )


@require_POST
@login_required
def record_control(request, code):
    require(request.user, "Operations")
    if code not in CONTROLS:
        raise Http404
    try:
        result = field(request.POST, "result")
        must(result in ("documented", "failed", "open"), "Result missing.")
        ref = field(request.POST, "source", 180)
        must(
            not ref.startswith(("http:", "https:")),
            "Enter an internal reference instead of an external URL.",
        )
        days = request.POST.get("days", "")
        must(
            days.isdecimal() and len(days) <= 3 and 1 <= int(days) <= 365,
            "Validity must be 1 to 365 days.",
        )
        Control.objects.create(
            code=code,
            result=result,
            actor=request.user.username,
            evidence=seal({"reference": ref}),
            expires=timezone.now() + timedelta(days=int(days)),
        )
        messages.success(
            request,
            f"{code} recorded. This note does not replace a technical test.",
        )
    except Invalid as exc:
        messages.error(request, str(exc))
    return redirect("/operations/#" + code)


@login_required
def pilot(request):
    from .models import Assessment
    from .observation import RESULTS, report

    require(request.user, *ROLES)
    refresh()
    context = report()
    if request.user.groups.filter(name__in=FINANCE).exists():
        findings = (
            Assessment.objects.select_related("case")
            .filter(created__gte=context["since"])
            .exclude(result="correct")
            .order_by("-created", "-pk")
        )
        page = Paginator(findings, 20).get_page(request.GET.get("page"))
        for item in page:
            item.description = RESULTS[item.result]
            item.ticket = read(item.reference)["reference"]
        context["findings"] = page
    return render(request, "pilot.html", context)


@login_required
@require_POST
def external(request, pk, task):
    from .connections import queue_bank
    from .observation import assess

    version = request.POST.get("version")
    try:
        if task == "bank":
            queue_bank(request.user, pk, version, request.POST.get("consent"))
            messages.success(
                request, "Request queued. Refresh the case in a few minutes."
            )
        elif task == "sample":
            assess(request.user, pk, version, request.POST)
            messages.success(request, "Assessment recorded in the pilot report.")
        else:
            raise Http404
    except Case.DoesNotExist:
        raise Http404
    except Invalid as exc:
        return HttpResponse(
            ui(exc),
            status=409 if isinstance(exc, Conflict) else 400,
            content_type="text/plain",
        )
    return redirect("case", pk=pk)
