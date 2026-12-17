import json
from datetime import timedelta
from unittest.mock import MagicMock, patch

import requests
from django.core.exceptions import PermissionDenied
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from oic.acceptance import CSV, A, B
from oic.configuration import validate
from oic.connections import fetch, queue_bank, sync, verify_account
from oic.domain import Conflict, Invalid
from oic.models import BankJob, ConnectionState, Purchase, Source

from .base import Setup

CONFIG = {
    "bank": {"key": "test"},
    "mail": {"host": "mail.example", "user": "box", "password": "test"},
    "erp": {"url": "https://erp.example/orders", "token": "test"},
}


class Contracts(SimpleTestCase):
    def test_strict_config(self):
        self.assertEqual(validate(CONFIG), CONFIG)
        self.assertEqual(validate({}), {})
        for item in (
            {"new": {}},
            {"bank": {"key": ""}},
            {"erp": {"url": "http://erp", "token": "ok"}},
            {"mail": {}},
            {"erp": {"url": "https://u:p@erp.example", "token": "t"}},
        ):
            with self.subTest(item=item), self.assertRaises(Invalid):
                validate(item)

    def bank(self, match="yes", valid=True, error="", **values):
        payload = dict(
            query=dict({"IBAN": A, "name": "GmbH", "success": True}, **values),
            result=dict(valid=valid, name_match=match),
            error=error,
        )
        with patch(
            "oic.connections.fetch", return_value=json.dumps(payload).encode()
        ) as send:
            result = verify_account("key", A, "GmbH")
            self.assertEqual(send.call_args.kwargs["json"], {"IBAN": A, "name": "GmbH"})
            self.assertEqual(send.call_args.kwargs["headers"], {"X-API-Key": "key"})
            return result[0]

    def test_match(self):
        self.assertEqual(self.bank(), "match")

    def test_close(self):
        self.assertEqual(self.bank("partial", False, "NAME_PARTIAL_MATCH"), "close")

    def test_negative(self):
        self.assertEqual(self.bank("no", False, "NAME_NOT_MATCH"), "no_match")

    def test_wrong_query(self):
        for args in (dict(IBAN=B), dict(name="gmbh"), dict(success=1)):
            with self.subTest(args=args), self.assertRaises(Invalid):
                self.bank(**args)

    def test_unknown_result(self):
        for args in (
            dict(valid=False),
            dict(valid="true"),
            dict(error="TIMEOUT"),
            dict(match="unknown"),
        ):
            with self.subTest(args=args), self.assertRaises(Invalid):
                self.bank(**args)

    @patch("oic.connections.requests.Session")
    def test_no_redirect_or_proxy(self, session):
        client = session.return_value.__enter__.return_value
        response = client.request.return_value.__enter__.return_value
        for code in (301, 302, 307, 401, 403, 429, 500):
            response.status_code = code
            with self.assertRaises(Invalid):
                fetch("GET", "https://erp.example", 3)
            self.assertFalse(client.trust_env)
            self.assertFalse(client.request.call_args.kwargs["allow_redirects"])

    @patch("oic.connections.requests.Session")
    def test_read_limit(self, session):
        response = session.return_value.__enter__.return_value.request.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [b"12", b"34"]
        with self.assertRaises(Invalid):
            fetch("GET", "https://erp.example", 3)
        self.assertEqual(fetch("GET", "https://erp.example", 4), b"1234")


@override_settings(CONNECTIONS=CONFIG)
class Jobs(Setup):
    def setUp(self):
        ConnectionState.objects.create(name="erp", healthy=True)

    def queue(self):
        queue_bank(self.clerk, self.c.pk, self.c.version, "yes")
        self.c.refresh_from_db()

    def test_consent(self):
        with self.assertRaises(Invalid):
            queue_bank(self.clerk, self.c.pk, self.c.version, "no")
        self.assertFalse(BankJob.objects.exists())

    def test_no_access(self):
        with self.assertRaises(PermissionDenied):
            queue_bank(self.shop, self.c.pk, self.c.version, "yes")

    @override_settings(CONNECTIONS={})
    def test_disabled(self):
        with self.assertRaises(Invalid):
            self.queue()

    def test_duplicate_click(self):
        version = self.c.version
        self.queue()
        with self.assertRaises(Conflict):
            queue_bank(self.clerk, self.c.pk, version, "yes")
        with self.assertRaises(Invalid):
            self.queue()
        self.assertEqual(BankJob.objects.count(), 1)

    def test_bank_form(self):
        self.client.force_login(self.clerk)
        self.assertContains(self.client.get(f"/cases/{self.c.pk}/"), "IBAN.com")
        self.assertEqual(
            self.client.post(
                f"/checks/{self.c.pk}/bank/",
                dict(version=self.c.version, consent="yes"),
            ).status_code,
            302,
        )
        self.assertTrue(BankJob.objects.exists())

    def test_old_proofs_invalidated(self):
        self.review()
        self.queue()
        self.assertFalse(set(self.c.data()) & {"review", "bank"})
        self.assertIn("BANK_PENDING", self.c.reasons)

    def test_unavailable_timeout(self):
        self.queue()
        with patch("oic.connections.fetch", side_effect=requests.Timeout):
            self.assertFalse(sync("bank"))
        self.c.refresh_from_db()
        self.assertIn("BANK_UNAVAILABLE", self.c.reasons)
        self.assertFalse(BankJob.objects.exists())

    def test_late_answer_after_payment_change(self):
        self.queue()

        def late(*args):
            self.update("payment", dict(self.payment, iban=A))
            return "match", "x"

        with patch("oic.connections.verify_account", side_effect=late):
            self.assertTrue(sync("bank"))
        self.c.refresh_from_db()
        self.assertNotIn("bank", self.c.data())
        self.assertNotIn("bank_job", self.c.data())

    def test_expired_job_not_retried(self):
        self.queue()
        BankJob.objects.update(started=timezone.now() - timedelta(minutes=10))
        with patch("oic.connections.verify_account") as send:
            self.assertFalse(sync("bank"))
            send.assert_not_called()

    def test_negative_persists(self):
        self.queue()
        with patch("oic.connections.verify_account", return_value=("no_match", "x")):
            self.assertTrue(sync("bank"))
        self.c.refresh_from_db()
        self.assertIn("BANK_NO_MATCH", self.c.reasons)
        with self.assertRaises(Invalid):
            self.queue()

    def test_success_and_provenance(self):
        self.queue()
        with patch(
            "oic.connections.verify_account", return_value=("match", "x")
        ) as send:
            self.assertTrue(sync("bank"))
            send.assert_called_once_with("test", B, self.c.supplier)
        self.c.refresh_from_db()
        self.assertEqual(self.c.data()["bank"]["provider"], "BAV v4")
        self.assertEqual(self.c.route, "SECOND_REVIEW")

    def test_erp_repeated(self):
        with patch(
            "oic.connections.fetch",
            return_value=CSV.replace(b"EK-51;no;1", b"EK-51;no;2"),
        ):
            self.assertTrue(sync("erp"))
            self.assertTrue(sync("erp"))
        self.assertEqual(Purchase.objects.get(pk="8051").revision, 2)

    def test_erp_corrupt_batch(self):
        with patch("oic.connections.fetch", return_value=CSV + b"invalid\n"):
            self.assertFalse(sync("erp"))
        self.assertFalse(ConnectionState.objects.get(name="erp").healthy)

    def imap(self, validity=b"1", size=4, body=b"mail", uid=3):
        box = MagicMock()
        box.login.return_value = box.select.return_value = ("OK", [])
        box.response.return_value = ("UIDVALIDITY", [validity])
        box.uid.side_effect = [
            ("OK", [b"3"]),
            ("OK", [f"1 (UID 3 RFC822.SIZE {size})".encode()]),
            ("OK", [(f"1 (UID {uid} BODY[]".encode(), body)]),
        ]
        with patch("oic.connections.imaplib.IMAP4_SSL") as connect:
            connect.return_value.__enter__.return_value = box
            result = sync("mail")
            box.select.assert_called_once_with("INBOX", readonly=True)
            return result, box

    def test_readonly_and_cursor(self):
        good, box = self.imap()
        self.assertTrue(good)
        self.assertIn("BODY.PEEK[]", box.uid.call_args.args[-1])
        self.assertEqual(self.imap()[1].uid.call_count, 1)
        self.assertEqual(Source.objects.count(), 1)

    def test_uidvalidity_change(self):
        self.imap()
        self.assertTrue(self.imap(b"2", body=b"next")[0])
        self.assertEqual(Source.objects.count(), 2)

    def test_mail_too_large(self):
        ok, box = self.imap(size=10_000_001)
        self.assertFalse(ok)
        self.assertEqual(box.uid.call_count, 2)
        self.assertFalse(Source.objects.exists())

    def test_mail_uid_changed(self):
        self.assertFalse(self.imap(uid=4)[0])
        self.assertEqual(ConnectionState.objects.get(name="mail").cursor, {})

    def test_mail_partial(self):
        self.assertFalse(self.imap(body=b"x")[0])
        self.assertFalse(Source.objects.exists())

    def test_scheduled_connections(self):
        from django.core.management import call_command

        with patch("oic.management.commands.connectors.sync", return_value=True) as run:
            call_command("connectors", once=True)
            self.assertEqual(
                [x.args[0] for x in run.call_args_list], ["bank", "erp", "mail"]
            )

    def test_failed_connection_does_not_skip_rest(self):
        from io import StringIO

        from django.core.management import CommandError, call_command

        errors = StringIO()
        with patch(
            "oic.management.commands.connectors.sync", side_effect=[False, True, True]
        ) as run:
            with self.assertRaises(CommandError):
                call_command("connectors", once=True, stderr=errors)
            self.assertEqual(run.call_count, 3)
            self.assertIn("bank", errors.getvalue())

    def test_failed_erp_prevents_review(self):
        ConnectionState.objects.filter(pk="erp").update(healthy=False)
        with self.assertRaises(Conflict):
            self.review()

    def test_old_erp_prevents_request(self):
        ConnectionState.objects.filter(pk="erp").update(
            updated=timezone.now() - timedelta(minutes=11)
        )
        with self.assertRaises(Conflict):
            self.queue()

    def test_erp_failure_before_send(self):
        self.queue()
        ConnectionState.objects.filter(pk="erp").update(healthy=False)
        with patch("oic.connections.verify_account") as send:
            self.assertFalse(sync("bank"))
            send.assert_not_called()

    def test_role_revoked_before_dispatch(self):
        self.queue()
        self.clerk.groups.clear()
        with patch("oic.connections.verify_account") as send:
            self.assertFalse(sync("bank"))
            send.assert_not_called()

    def test_report_prevents_queued_dispatch(self):
        self.queue()
        self.update("report", dict(source="Discrepancy"))
        with patch("oic.connections.verify_account") as send:
            self.assertFalse(sync("bank"))
            send.assert_not_called()

    def test_disabling_provider_cancels_job(self):
        from oic.services import refresh_locked

        self.queue()
        with self.settings(CONNECTIONS={}):
            refresh_locked(self.c)
        self.assertNotIn("bank_job", self.c.data())
        self.assertFalse(BankJob.objects.exists())
