import io
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.utils import timezone

from oic.acceptance import A
from oic.domain import Conflict, Invalid
from oic.models import Assessment, Case, Event, Reservation
from oic.observation import assess, report
from oic.services import ROLES, change, refresh

from .base import Setup


class Controls(Setup):
    def test_all_action_roles(self):
        for user in (self.ops, self.clerk, self.second, self.shop):
            for action, allowed in ROLES.items():
                if user.username not in allowed:
                    with (
                        self.subTest(role=user.username, action=action),
                        self.assertRaises(PermissionDenied),
                    ):
                        change(user, self.c.pk, self.c.version, action, {})

    def test_sample(self):
        self.client.force_login(self.second)
        url = f"/checks/{self.c.pk}/sample/"
        fields = dict(version=self.c.version, result="missed", source="Testref")
        self.assertEqual(self.client.post(url, fields).status_code, 302)
        self.assertEqual(self.client.post(url, fields).status_code, 409)
        self.assertContains(self.client.get("/pilot/"), "Pause the pilot")
        self.assertContains(self.client.get("/pilot/"), "Testref")
        self.client.force_login(self.ops)
        self.assertNotContains(self.client.get("/pilot/"), "Testref")
        self.assertNotIn("Testref", Assessment.objects.get().reference)
        self.c.refresh_from_db()
        self.assertEqual(self.c.version, fields["version"])

    def test_invalid_sample(self):
        with self.assertRaises(Invalid):
            assess(
                self.second,
                self.c.pk,
                self.c.version,
                dict(result="free", source="ref"),
            )

    def test_sample_version(self):
        with self.assertRaises(Conflict):
            assess(self.second, self.c.pk, 0, dict(result="missed", source="ref"))

    def test_sample_role(self):
        with self.assertRaises(PermissionDenied):
            assess(
                self.ops,
                self.c.pk,
                self.c.version,
                dict(result="correct", source="ref"),
            )

    def test_report_counts(self):
        self.review()
        groups = {r["name"]: r for r in report()["groups"]}
        self.assertEqual(groups["Account change"]["calls"], 100)
        self.assertEqual(groups["First account"]["n"], 2)
        self.assertEqual(groups["Account change"]["missing"], 0)
        self.assertNotEqual(groups["Account change"]["minutes"], "–")

    def test_anonymous(self):
        for path in (
            "/pilot/",
            "/inbox/",
            "/operations/",
            "/help/",
            "/suppliers/",
            f"/cases/{self.c.pk}/",
        ):
            self.assertEqual(self.client.get(path).status_code, 302)

    def test_ops_has_no_finance_access(self):
        self.client.force_login(self.ops)
        for path in (
            "/inbox/",
            "/suppliers/",
            f"/cases/{self.c.pk}/",
            f"/v1/cases/{self.c.pk}",
        ):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertNotContains(self.client.get("/pilot/"), self.c.supplier)

    def test_audit_signature(self):
        with (
            TemporaryDirectory() as td,
            patch("oic.management.commands.audit_oic.secret", return_value="12" * 32),
        ):
            out = io.StringIO()
            call_command("audit_oic", stdout=out)
            file = Path(td, "snapshot.json")
            file.write_text(out.getvalue())
            call_command("audit_oic", compare=file, stdout=io.StringIO())
            value = json.loads(file.read_bytes())
            value["checkpoint"]["files"] += 1
            file.write_text(json.dumps(value))
            with self.assertRaises(CommandError):
                call_command("audit_oic", compare=file)

    def test_audit_detects_index_change(self):
        Case.objects.filter(pk=self.c.pk).update(supplier="someone else")
        with self.assertRaises(CommandError):
            call_command("audit_oic")

    def test_audit_detects_event_edit(self):
        Event.objects.filter(case=self.c, version=1).update(actor="other")
        with self.assertRaises(CommandError):
            call_command("audit_oic")

    def reserve(self):
        self.review()
        self.client.force_login(self.clerk)

        def submit():
            return self.client.post(
                f"/v1/cases/{self.c.pk}/reserve",
                dict(self.payment, version=version),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY="test",
            )

        version = self.c.version
        self.assertEqual(submit().status_code, 200)
        self.c.refresh_from_db()
        return submit

    def test_expired_reservation(self):
        submit = self.reserve()
        with patch(
            "django.utils.timezone.now", return_value=timezone.now() + timedelta(days=2)
        ):
            refresh()
        self.assertEqual(submit().status_code, 409)
        self.assertFalse(Reservation.objects.filter(active=True).exists())

    def test_replay_after_change(self):
        submit = self.reserve()
        self.update("payment", dict(self.payment, iban=A))
        self.assertEqual(submit().status_code, 409)

    def test_replay_after_role_loss(self):
        submit = self.reserve()
        self.clerk.groups.set(self.shop.groups.all())
        self.assertEqual(submit().status_code, 403)

    def test_security_headers(self):
        self.client.force_login(self.clerk)
        response = self.client.get("/")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_failed_erp_prevents_replay(self):
        submit = self.reserve()
        with self.settings(CONNECTIONS={"erp": {}}):
            self.assertEqual(submit().status_code, 409)

    def test_api_import_and_retrieve(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from oic.acceptance import XML

        self.client.force_login(self.clerk)
        response = self.client.post(
            "/v1/imports",
            dict(file=SimpleUploadedFile("test.xml", XML)),
            HTTP_IDEMPOTENCY_KEY="invoice",
        )
        self.assertEqual(response.status_code, 202)
        received = self.client.get("/v1/imports/" + response.json()["import_id"])
        self.assertEqual(received.json()["status"], "Queued")
        self.assertIsNone(received.json()["case_id"])

    def test_api_summary(self):
        self.client.force_login(self.clerk)
        response = self.client.get(f"/v1/cases/{self.c.pk}")
        self.assertEqual(response.json()["payment"], self.payment)
        self.assertFalse(response.json()["payment_authorized"])

    def test_api_no_key(self):
        self.client.force_login(self.clerk)
        self.assertEqual(self.client.post("/v1/imports", {}).status_code, 400)

    def test_api_method(self):
        self.client.force_login(self.clerk)
        self.assertEqual(self.client.get("/v1/imports").status_code, 405)
