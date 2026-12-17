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
from django.views.decorators.http import require_POST

from .access import FINANCE, ROLES, require
from .catalog import ACTIONS, BANK, ROUTES, describe, fields
from .domain import Conflict, Invalid, field, must, sha
from .erp import apply_csv, journal, preview
from .intake import attach, enqueue
from .models import Case, Control, Purchase, Source, System, read, seal
from .services import ROLES as ALLOWED
from .services import change, erp_current, refresh, refresh_locked


def asset(request, file):
    paths = {
        "mark.svg": "assets/brand/SVG/OpenInvoCheck-Quer-Negativ.svg",
        "favicon.svg": "assets/brand/Favicon/favicon.svg",
        "style.css": "oic/style.css",
    }
    if file not in paths:
        raise Http404
    return FileResponse(open(settings.BASE / paths[file], "rb"))


def demo_login(request):
    if request.method == "POST" and request.POST.get("role") in ROLES:
        user = get_object_or_404(User, username=request.POST["role"], is_active=True)
        login(request, user)
        return redirect("/")
    return render(request, "login.html", {"options": ROLES})


def health(request):
    ok = System.objects.filter(
        pk=1, buyer=settings.BUYER, profile=settings.PROFILE
    ).exists()
    return JsonResponse({"ready": ok}, status=200 if ok else 503)


@login_required
def home(request):
    if not request.user.groups.filter(name__in=FINANCE).exists():
        return redirect("/betrieb/")
    refresh()
    q = (
        request.POST.get("q", "").strip()[:100]
        if request.method == "POST"
        else request.session.get("q", "")
    )
    request.session["q"] = q
    active = request.GET.get("route", "")
    if active not in (*ROUTES, "mine", "closed"):
        active = ""
    qs = Case.objects.filter(closed=active == "closed")
    if q:
        qs = qs.filter(
            Q(number__icontains=q) | Q(supplier__icontains=q) | Q(order__icontains=q)
        )
    if active == "mine":
        qs = qs.filter(owner=request.user.username)
    counts = {
        row["route"]: row["n"] for row in qs.values("route").annotate(n=Count("id"))
    }
    if active in ROUTES:
        qs = qs.filter(route=active)
    rank = Switch(
        *(When(route=r, then=Value(i)) for i, r in enumerate(ROUTES)),
        default=4,
        output_field=IntegerField(),
    )
    sort = request.GET.get("sort", "")
    page = Paginator(
        qs.order_by(
            *(
                {"date": ["due"], "name": ["supplier"], "recent": ["-updated"]}.get(
                    sort, [rank, "due"]
                )
            ),
            "id",
        ),
        25,
    ).get_page(request.GET.get("page"))
    for c in page:
        describe(c)
        c.details = c.data()
    return render(
        request,
        "home.html",
        dict(
            page=page,
            q=q,
            active=active,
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


def article(id):
    guide = (settings.BASE / "docs/planung/Externe-Pruefungen.md").read_text()
    if id in ("F04", "F05"):
        text = guide.split("## " + id + " · ")[1].split("\n## ")[0].split("\n<a id=")[0]
        return markdown.markdown("### " + text, extensions=["tables"])
    for row in guide.splitlines():
        if row.startswith("| " + id + " · "):
            name, step, check = row.strip("|").split("|")
            return markdown.markdown(
                f"### {name.strip()}\n\n{step.strip()}\n\n**Kontrolle**\n\n{check.strip()}".replace(
                    "(#f04)", "(/hilfe/#f04)"
                )
                .replace("(#f05)", "(/hilfe/#f05)")
                .replace("(../Implementierungsplan.md)", "(/hilfe/?doc=plan)")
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
            messages.success(request, "Prüfakte aktualisiert.")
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
    if case.route not in ("VIER_AUGEN", "REGELPROZESS") or data.get("review"):
        allowed.discard("review")
    if not data.get("review"):
        allowed.discard("reconcile")
    if case.route == "SPERRE":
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
    actions.sort(key=lambda t: t[0] != priority)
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
        and case.route != "SPERRE",
        back=request.GET.get("back", "")
        if request.GET.get("back", "").startswith("/?")
        else "/",
        c=case,
        d=data,
        bank=BANK.get(data.get("bank", {}).get("result", "pending")),
        actions=actions,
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
    require(request.user, "Einkauf", "Buchhaltung")
    rows = None
    entries = None
    error = None
    if request.method == "POST":
        try:
            mode = request.POST.get("mode")
            if mode == "journal":
                request.session.pop("journal", None)
                file = request.FILES.get("file")
                must(file, "Datei fehlt.")
                raw = file.read(2_000_001)
                entries = journal(raw, request.user)
                request.session["journal"] = seal(raw.decode("utf-8-sig"))
            elif mode == "match":
                saved = request.session.pop("journal", None)
                must(saved, "Vorschau abgelaufen.")
                must(
                    sha(saved.encode()) == request.POST.get("batch"),
                    "Andere Vorschau geöffnet. Datei erneut prüfen.",
                )
                count = len(journal(read(saved).encode(), request.user, apply=True))
                messages.success(request, f"{count} Journaleinträge abgeglichen.")
            elif mode == "apply":
                require(request.user, "Einkauf")
                saved = request.session.pop("csv", None)
                must(saved, "Vorschau abgelaufen.")
                must(
                    sha(saved.encode()) == request.POST.get("batch"),
                    "Andere Vorschau geöffnet. Datei erneut prüfen.",
                )
                count = apply_csv(read(saved).encode(), request.user.username)
                messages.success(request, f"{count} Bestellungen aktualisiert.")
            elif mode == "csv":
                require(request.user, "Einkauf")
                request.session.pop("csv", None)
                file = request.FILES.get("file")
                must(file, "Datei fehlt.")
                raw = file.read(2_000_001)
                rows = preview(raw)
                request.session["csv"] = seal(raw.decode("utf-8-sig"))
            else:
                require(request.user, "Buchhaltung")
                if mode == "retry":
                    Source.objects.filter(
                        pk=request.POST.get("id"), status="Fehler", case=None
                    ).update(status="wartet", error="", attempts=0)
                else:
                    file = request.FILES.get("file")
                    must(file, "Beleg fehlt.")
                    source, new = enqueue(
                        file.read(10_000_001), file.name, request.user.username
                    )
                    messages.info(
                        request,
                        "Für Verarbeitung vorgemerkt."
                        if new
                        else "Diese Datei wurde bereits eingelesen.",
                    )
            if rows is None and entries is None:
                return redirect("imports")
        except Invalid as exc:
            error = str(exc)
        except ValidationError:
            error = "Ungültige Eingangs-ID."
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
    require(request.user, "Buchhaltung")
    src = get_object_or_404(Source, id=pk, status="Sichtprüfung")
    error = None
    if request.method == "POST":
        try:
            case = attach(
                pk,
                dict(
                    raw=action_data(request),
                    kind="PDF · manuell",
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
        f'attachment; filename="Beleg-{pk}.{src.label.rsplit(".", 1)[-1].lower()}"'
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
            "Host und Paket",
            "DNS und HTTPS",
            "Anmeldung und Rechte",
            "ERP-Export",
            "Zugriff und Protokolle",
            "Rücksicherung",
            "Update und Ausfall",
            "Optionale Adapter",
            "ERP-Prüfpunkt",
            "Regel- oder Schlüsselwechsel",
        ],
        1,
    )
}


@login_required
def operations(request):
    require(request.user, "Betrieb")
    state = System.objects.get(pk=1)
    cutoff = timezone.now() - timedelta(seconds=90)
    checks = [
        (
            "Datenbank",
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
            state.parser if settings.ISOLATED else "Demo ohne Netzwerkisolation",
            settings.ISOLATED and state.parser and state.parser > cutoff,
            "B01",
        ),
        ("Interner HTTPS-Zugang", request.get_host(), request.is_secure(), "B02"),
        (
            "Anmeldung",
            "Demo" if settings.DEMO else "OIDC mit MFA",
            not settings.DEMO,
            "B03",
        ),
        ("ERP-Import", state.last_csv, bool(state.last_csv), "B04"),
        (
            "Fehlerhafte Importe",
            str(Source.objects.filter(status="Fehler").count()),
            not Source.objects.filter(status="Fehler").exists(),
            "B04",
        ),
    ]
    from .models import ConnectionState

    for name, label in (
        ("mail", "IMAP"),
        ("bank", "BAV-Auftragsdienst"),
        ("erp", "ERP über HTTPS"),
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
    for code, title in CONTROLS.items():
        last = Control.objects.filter(code=code).first()
        result = (
            ("abgelaufen" if last.expires <= timezone.now() else last.result)
            if last
            else "offen"
        )
        controls.append(
            dict(
                code=code,
                title=title,
                guide=article(code),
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
            pending=Source.objects.filter(status="wartet").count(),
        ),
    )


@login_required
def help_page(request):
    name = {
        "plan": "Implementierungsplan.md",
        "ux": "planung/Bedienkonzept.md",
        "ops": "Betrieb.md",
        "connections": "Anschluesse.md",
    }.get(request.GET.get("doc"), "planung/Externe-Pruefungen.md")
    content = (settings.BASE / "docs" / name).read_text()
    q = request.GET.get("q", "").strip()[:80]
    if q:
        ids = [
            line.split(" · ")[0][2:]
            for line in content.splitlines()
            if re.match(r"^\| [BF]\d\d · ", line) and q.casefold() in line.casefold()
        ]
        html = (
            "".join(article(i) for i in ids)
            or "<p>Kein Treffer. Suchen Sie nach Rückruf, ERP oder einer Aufgaben-ID.</p>"
        )
    else:
        content = re.sub(r"\[([^\]]+)\]\((?!https?://|#)[^)]+\)", r"\1", content)
        html = markdown.markdown(content, extensions=["tables", "toc", "fenced_code"])
    return render(request, "help.html", dict(content=html, q=q))


@login_required
def sample(request):
    require(request.user, "Einkauf")
    return FileResponse(
        open(settings.BASE / "examples/bestellungen.csv", "rb"), as_attachment=True
    )


@require_POST
@login_required
def record_control(request, code):
    require(request.user, "Betrieb")
    if code not in CONTROLS:
        raise Http404
    try:
        result = field(request.POST, "result")
        must(result in ("belegt", "fehlgeschlagen", "offen"), "Ergebnis fehlt.")
        ref = field(request.POST, "source", 180)
        must(
            not ref.startswith(("http:", "https:")),
            "Interne Referenz statt externer URL eintragen.",
        )
        days = request.POST.get("days", "")
        must(
            days.isdecimal() and len(days) <= 3 and 1 <= int(days) <= 365,
            "Gültigkeit von 1 bis 365 Tagen erforderlich.",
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
            f"{code} dokumentiert. Der Vermerk ersetzt keinen technischen Test.",
        )
    except Invalid as exc:
        messages.error(request, str(exc))
    return redirect("/betrieb/#" + code)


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
                request, "Abfrage vorgemerkt. Akte in einigen Minuten aktualisieren."
            )
        elif task == "sample":
            assess(request.user, pk, version, request.POST)
            messages.success(request, "Bewertung im Pilotbericht erfasst.")
        else:
            raise Http404
    except Case.DoesNotExist:
        raise Http404
    except Invalid as exc:
        return HttpResponse(
            str(exc),
            status=409 if isinstance(exc, Conflict) else 400,
            content_type="text/plain",
        )
    return redirect("case", pk=pk)
