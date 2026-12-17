import logging
import os
import secrets
import stat
import time
from datetime import datetime, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from oic.domain import Invalid
from oic.intake import enqueue, work
from oic.models import Source, System
from oic.services import refresh


def collect(path):
    if path.is_symlink() or not path.is_file():
        return
    if not path.name.startswith(".oic-"):
        dest = path.with_name(".oic-" + secrets.token_hex(12) + "-" + path.name[-160:])
        try:
            path.rename(dest)
        except FileNotFoundError:
            return
        path = dest
    try:
        with os.fdopen(
            os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
        ) as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return
            enqueue(f.read(10_000_001), path.name.split("-", 2)[-1], "Importordner")
        path.unlink(missing_ok=True)
    except Invalid:
        path.rename(path.with_suffix(path.suffix + ".rejected"))


def cleanup(spool, now):
    for path in spool.iterdir():
        if (
            path.suffix in (".in", ".out", ".tmp")
            and path.is_file()
            and not path.is_symlink()
        ):
            try:
                if now - path.stat().st_mtime > 120:
                    path.unlink(missing_ok=True)
            except FileNotFoundError:
                continue


def tick():
    now = timezone.now()
    parser = now
    if settings.ISOLATED:
        cleanup(settings.SPOOL, now.timestamp())
        pulse = settings.SPOOL / "heartbeat"
        parser = (
            datetime.fromtimestamp(pulse.stat().st_mtime, now.tzinfo)
            if pulse.exists()
            else None
        )
    System.objects.filter(pk=1).update(heartbeat=now, parser=parser)
    refresh()
    stale = Source.objects.filter(
        status="läuft", touched__lt=now - timedelta(minutes=2)
    )
    stale.filter(attempts__lt=3).update(status="wartet")
    stale.filter(attempts__gte=3).update(
        status="Fehler", error="Verarbeitung abgebrochen. B01 prüfen."
    )
    settings.INBOX.mkdir(parents=True, exist_ok=True)
    for path in settings.INBOX.iterdir():
        if (
            path.is_symlink()
            or not path.is_file()
            or path.suffix.lower() not in (".pdf", ".xml", ".eml", ".itp", ".json")
        ):
            continue
        try:
            collect(path)
        except OSError:
            logging.warning("Dateizugriff fehlgeschlagen. B04 prüfen.")
    for source in Source.objects.filter(status="wartet").order_by("created")[:3]:
        work(source)


class Command(BaseCommand):
    help = "Importordner prüfen, Aufträge bearbeiten und abgelaufene Befunde entwerten"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, once, **options):
        while True:
            if not once:
                close_old_connections()
            try:
                tick()
            except Exception:
                if once:
                    raise
                logging.error(
                    "Auftragsverarbeitung fehlgeschlagen. B01 und B04 prüfen."
                )
            if once:
                return
            time.sleep(3)
