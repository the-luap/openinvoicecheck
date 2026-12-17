from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from oic.domain import sha
from oic.erp import apply_csv, preview
from oic.models import System
from oic.services import change, register


class Command(BaseCommand):
    help = "Käufer und Betriebsprofil festlegen. Testdaten nur in einer neuen Demo."

    @transaction.atomic
    def handle(self, **kwargs):
        state, created = System.objects.get_or_create(
            pk=1, defaults=dict(profile=settings.PROFILE, buyer=settings.BUYER)
        )
        if (state.profile, state.buyer) != (settings.PROFILE, settings.BUYER):
            raise CommandError(
                "Bestehende Installation gehört zu anderem Käufer oder Profil."
            )
        if not created or not settings.DEMO:
            return
        for role in ("Einkauf", "Buchhaltung", "Zweitprüfung", "Betrieb"):
            user = User.objects.create_user(username=role, password=None)
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        clerk = User.objects.get(username="Buchhaltung")
        content = (settings.BASE / "examples/bestellungen.csv").read_bytes()
        apply_csv(content, "Demo")
        for i, row in enumerate(list(preview(content).values())[:3]):
            account = "DE89370400440532013000" if i < 2 else "DE12500105170648489890"
            raw = dict(
                number=f"RE-{1041 + i}",
                buyer=settings.BUYER,
                supplier=row["supplier"],
                amount=row["amount"],
                iban=account,
                currency="EUR",
                order=row["order"],
                due=(timezone.localdate() + timedelta(days=i * 3)).isoformat(),
            )
            c = register(raw, sha(raw["number"].encode()), "Demo", kind="Testdaten")
            basic = dict(payee=c.supplier, iban=account)
            c = change(
                clerk,
                c.pk,
                c.version,
                "sight",
                dict(basic, amount=row["amount"], source="Demo-Beleg", result="same"),
            )
            c = change(
                User.objects.get(username="Einkauf"),
                c.pk,
                c.version,
                "channel",
                dict(source="Vertrag", result="same"),
            )
            c = change(
                clerk,
                c.pk,
                c.version,
                "bank",
                dict(basic, source="Testportal", result="match" if i else "no_match"),
            )
            if i == 2:
                change(
                    clerk,
                    c.pk,
                    c.version,
                    "callback",
                    dict(
                        basic,
                        amount=row["amount"],
                        number=c.number,
                        source=row["contact"],
                        position="Testbuchhaltung",
                    ),
                )
        self.stdout.write("Demo eingerichtet. Nur synthetische Daten verwenden.")
