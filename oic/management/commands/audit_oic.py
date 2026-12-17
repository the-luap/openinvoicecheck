import json
import secrets
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from oic.domain import canonical, sha
from oic.models import Case, Source, read
from oic.services import chain, system
from oic.settings import secret


class Command(BaseCommand):
    help = "Ketten und Originale prüfen und einen signierten Prüfpunkt ausgeben"

    def add_arguments(self, parser):
        parser.add_argument("--compare", type=Path)

    @transaction.atomic
    def handle(self, **kwargs):
        system()
        tips = {}
        for case in Case.objects.select_for_update().order_by("pk"):
            prev = ""
            number = 0
            for event in case.events.order_by("version"):
                number += 1
                if event.version != number or chain(prev, event) != event.digest:
                    raise CommandError("Ereigniskette ungültig: " + str(case.pk))
                prev = event.digest
                snap = read(event.snapshot)
            if (
                not number
                or number != case.version
                or snap["data"] != case.data()
                or snap["route"] != case.route
                or snap["draft"] != case.draft
                or snap["owner"] != case.owner
                or snap["data"]["invoice"]["number"] != case.number
                or snap["data"]["invoice"]["supplier"] != case.supplier
                or snap["data"]["invoice"]["order"] != case.order
                or snap["data"]["invoice"]["due"] != case.due.isoformat()
                or snap["scope"] != case.scope
                or snap["closed"] != case.closed
                or snap["reasons"] != case.reasons
            ):
                raise CommandError("Aktueller Stand weicht ab: " + str(case.pk))
            tips[str(case.pk)] = prev
        files = 0
        for source in Source.objects.all().iterator(chunk_size=4):
            if sha(settings.CIPHER.decrypt(bytes(source.original))) != source.digest:
                raise CommandError("Datei beschädigt: " + str(source.pk))
            files += 1
        checkpoint = dict(tips=tips, files=files, at=timezone.now().isoformat())
        private = secret("OIC_AUDIT", lambda: secrets.token_hex(32))
        key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(private))
        if path := kwargs.get("compare"):
            try:
                exported = json.loads(path.read_bytes())
                previous = exported["checkpoint"]
                key.public_key().verify(
                    bytes.fromhex(exported["signature"]), canonical(previous)
                )
                if (
                    previous["tips"] != tips
                    or previous["files"] != files
                    or exported["public"] != key.public_key().public_bytes_raw().hex()
                ):
                    raise CommandError("Prüfpunkt passt nicht zur Sicherung.")
            except (OSError, ValueError, TypeError, KeyError, InvalidSignature):
                raise CommandError("Prüfpunkt oder Signatur ungültig.") from None
        self.stdout.write(
            json.dumps(
                dict(
                    checkpoint=checkpoint,
                    signature=key.sign(canonical(checkpoint)).hex(),
                    public=key.public_key().public_bytes_raw().hex(),
                )
            )
        )
