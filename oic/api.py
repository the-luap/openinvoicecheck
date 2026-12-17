from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import FINANCE, require
from .domain import Conflict, Invalid, must, sha, tag
from .intake import enqueue
from .models import Case, Receipt, Source
from .services import ROLES, change, erp_current, refresh_locked, require_erp, reserve

ACTIONS = {
    "callbacks": "callback",
    "reviews": "review",
    "check-payment": "payment",
    "reconcile": "reconcile",
    "bank-observations": "bank",
    "sight": "sight",
    "channel": "channel",
}


def summary(case):
    return dict(
        case_id=str(case.pk),
        version=case.version,
        draft=case.draft,
        route=case.route,
        reasons=case.reasons,
        closed=case.closed,
    )


class API(APIView):
    @method_decorator(ensure_csrf_cookie)
    def get(self, request, kind, pk=None, action=None):
        if not pk or action:
            return Response({"error": "Nur POST möglich."}, 405)
        require(request.user, *FINANCE)
        if kind == "imports":
            src = get_object_or_404(Source, pk=pk)
            return Response(
                dict(
                    status=src.status,
                    case_id=str(src.case_id) if src.case_id else None,
                    error=src.error,
                )
            )
        with transaction.atomic():
            c = get_object_or_404(Case.objects.select_for_update(), pk=pk)
            refresh_locked(c)
            d = c.data()
            return Response(
                dict(
                    **summary(c),
                    invoice=d["invoice"],
                    payment=d["payment"],
                    expected=d.get("erp"),
                    reviewed=bool(d.get("review")),
                    erp_current=erp_current(),
                    payment_authorized=False,
                )
            )

    def post(self, request, kind, pk=None, action=None):
        require(request.user, *FINANCE)
        try:
            token = request.headers.get("Idempotency-Key", "")
            must(1 <= len(token) <= 128, "Idempotency-Key fehlt.")
            key = tag(settings.SECRET_KEY, request.user.pk, token)
            if kind == "imports" and not pk:
                require(request.user, "Buchhaltung")
                file = request.FILES.get("file")
                must(file and set(request.data) == {"file"}, "Nur file ist zulässig.")
                content = file.read(10_000_001)
                body = [sha(content), file.name]
            else:
                must(
                    (action in ACTIONS or action == "reserve")
                    and type(request.data) is dict,
                    "JSON-Objekt mit Version erforderlich.",
                )
                require(
                    request.user,
                    *(
                        ("Buchhaltung",)
                        if action == "reserve"
                        else ROLES[ACTIONS[action]]
                    ),
                )
                body = request.data.copy()
            fingerprint = tag(settings.SECRET_KEY, request.path, body)
            with transaction.atomic():
                receipt, new = Receipt.objects.get_or_create(
                    key=key, defaults=dict(fingerprint=fingerprint, response={})
                )
                if not new:
                    if receipt.fingerprint != fingerprint:
                        raise Conflict("Schlüssel wurde für andere Daten verwendet.")
                    if action == "reserve":
                        require_erp()
                        current = Case.objects.select_for_update().get(pk=pk)
                        refresh_locked(current)
                        if (
                            current.version != receipt.response["version"]
                            or not current.reservation_set.filter(
                                pk=receipt.response["reservation"], active=True
                            ).exists()
                        ):
                            raise Conflict("Reservierung nicht mehr aktuell.")
                    return Response(receipt.response)
                if kind == "imports":
                    src, _ = enqueue(content, file.name, request.user.username)
                    output = dict(
                        import_id=str(src.id),
                        status=src.status,
                        case_id=str(src.case_id) if src.case_id else None,
                    )
                elif action == "reserve":
                    output = reserve(request.user, pk, body.pop("version", None), body)
                else:
                    output = summary(
                        change(
                            request.user,
                            pk,
                            body.pop("version", None),
                            ACTIONS[action],
                            body,
                        )
                    )
                receipt.response = output
                receipt.save()
                return Response(output, status=202 if kind == "imports" else 200)
        except Case.DoesNotExist:
            return Response({"error": "Akte fehlt."}, 404)
        except Invalid as exc:
            return Response(
                {"error": str(exc), "help": "/hilfe/"},
                409 if isinstance(exc, Conflict) else 400,
            )
