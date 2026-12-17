import json
import secrets
import subprocess
import time
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .domain import Invalid, must, sha
from .models import Source
from .sandbox import publish, run
from .services import register, system


def enqueue(content, label, actor):
    must(0 < len(content) <= 10_000_000, "Maximal 10 MB je Datei.")
    must(
        Path(label).suffix.lower() in (".pdf", ".xml", ".eml", ".itp", ".json"),
        "Dateityp nicht unterstützt.",
    )
    digest = sha(content)
    return Source.objects.get_or_create(
        digest=digest,
        defaults=dict(
            original=settings.CIPHER.encrypt(content),
            actor=actor,
            label=Path(label).name[-160:],
        ),
    )


def parse(source):
    raw = settings.CIPHER.decrypt(bytes(source.original))
    must(sha(raw) == source.digest, "Original wurde verändert.")
    ext = Path(source.label).suffix.lower()
    if ext in (".itp", ".json"):
        from .itp import inspect

        return inspect(
            raw, dispatch, settings.CONNECTIONS.get("itp"), timezone.now().timestamp()
        )
    return dispatch(raw, ext)


def dispatch(raw, ext):
    if not settings.ISOLATED:
        return run(raw, ext)
    path = settings.SPOOL / (secrets.token_hex(16) + ext + ".in")
    out = path.with_suffix(".out")
    try:
        publish(path, raw)
        for _ in range(400):
            if out.exists():
                must(
                    not out.is_symlink() and out.stat().st_size <= 16000,
                    "Parserausgabe ungültig.",
                )
                return json.loads(out.read_bytes())
            time.sleep(0.1)
        raise TimeoutError
    finally:
        path.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


@transaction.atomic
def attach(source_id, result):
    system()
    source = Source.objects.select_for_update().get(pk=source_id)
    if source.case_id:
        return source.case
    must(source.status in ("läuft", "Sichtprüfung"), "Eingang wurde aktualisiert.")
    digest = result["digest"]
    must(
        isinstance(digest, str)
        and len(digest) == 64
        and all(c in "0123456789abcdef" for c in digest),
        "Digest ungültig.",
    )
    must(
        source.label.lower().endswith(".eml")
        or (source.label.lower().endswith((".itp", ".json")) and result.get("itp"))
        or digest == source.digest,
        "Hash stimmt nicht.",
    )
    formal = result.get(
        "formal", "manual" if source.status == "Sichtprüfung" else "unavailable"
    )
    must(
        formal in ("accepted", "rejected", "unavailable", "manual"),
        "Unbekannter Validierungsstand.",
    )
    case = register(
        result["raw"],
        digest,
        source.actor,
        kind=result["kind"],
        itp=result.get("itp", False),
        formal=formal,
        contradiction=bool(result.get("contradiction")),
    )
    source.case = case
    source.status = "übernommen"
    source.error = ""
    source.save()
    return case


def work(source):
    if not Source.objects.filter(pk=source.pk, status="wartet").update(
        status="läuft", touched=timezone.now(), attempts=source.attempts + 1
    ):
        return
    try:
        result = parse(source)
        if result.get("manual") and source.label.lower().endswith((".pdf", ".eml")):
            status, error = (
                "Sichtprüfung",
                "F06 · Angaben manuell erfassen und gegenprüfen.",
            )
            Source.objects.filter(pk=source.id).update(document_digest=result["digest"])
        else:
            return attach(source.id, result)
    except (TimeoutError, subprocess.TimeoutExpired):
        status, error = (
            "Fehler",
            "Zeitlimit erreicht. Parser prüfen und erneut versuchen.",
        )
    except Invalid as exc:
        status, error = "Fehler", str(exc)
    except (TypeError, KeyError, AttributeError, ValueError):
        status, error = (
            "Fehler",
            "Datei ungültig, mehrdeutig oder nicht unterstützt. F06 prüfen.",
        )
    Source.objects.filter(pk=source.id, status="läuft").update(
        status=status, error=error
    )
