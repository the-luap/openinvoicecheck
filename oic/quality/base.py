from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings

from oic.models import Case
from oic.services import change


@override_settings(ISOLATED=False)
class Setup(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_oic")
        cls.clerk = User.objects.get(username="Accounts Payable")
        cls.second = User.objects.get(username="Reviewer")
        cls.shop = User.objects.get(username="Procurement")
        cls.ops = User.objects.get(username="Operations")
        cls.c = Case.objects.get(number="RE-1043")
        cls.payment = cls.c.data()["payment"]

    def update(self, action, data, user=None):
        self.c = change(user or self.clerk, self.c.pk, self.c.version, action, data)

    def review(self):
        fields = {k: v for k, v in self.payment.items() if k not in ("due", "currency")}
        self.update("review", dict(fields, result="same", source="Test"), self.second)
