"""Financial invariants across case updates, reservations and the audit trail."""

import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.management import CommandError, call_command
from django.utils import timezone

from oic.acceptance import XML
from oic.domain import Conflict, Invalid, decision, tag
from oic.erp import journal, preview
from oic.intake import attach, enqueue, work
from oic.models import Booking, Case, Reservation, Source, seal
from oic.observation import segment
from oic.policy import Facts, Route, evaluate
from oic.services import refresh_locked, reserve

from .base import Setup


class Evidence(Setup):
    def setUp(self):
        self.data = self.c.data()
        self.now = timezone.now().timestamp()

    def test_revocation_overrides_callback_and_match(self):
        self.data["erp"]["status"] = "revoked"
        verdict = decision(self.data, self.now)
        self.assertEqual(verdict.route, Route.STOP)
        self.assertIn("ACCOUNT_REVOKED", verdict.reasons)

    def test_wrong_buyer_overrides_other_checks(self):
        self.data["buyer_conflict"] = True
        verdict = decision(self.data, self.now)
        self.assertEqual(verdict.route, Route.STOP)
        self.assertEqual(verdict.reasons[0], "BUYER_CONFLICT")

    def test_no_purchase_never_becomes_a_known_account(self):
        self.data.pop("erp")
        verdict = decision(self.data, self.now)
        self.assertEqual(segment(self.data), "Unbekannt")
        self.assertIn("ACCOUNT_HISTORY_UNKNOWN", verdict.reasons)
        self.assertIn("BUSINESS_OPEN", verdict.reasons)
        self.assertIn("SUPPLIER_OPEN", verdict.reasons)

    def test_contract_and_proven_booking_are_distinct(self):
        self.data.pop("callback")
        erp = self.data["erp"]
        erp.update(account=self.payment["iban"], status="contract")
        self.assertEqual(decision(self.data, self.now).route, Route.FIRST)
        self.assertEqual(segment(self.data), "Sonstige")
        erp["status"] = "paid"
        self.assertEqual(decision(self.data, self.now).route, Route.NORMAL)
        self.assertEqual(segment(self.data), "Bestandskonto")
        erp["proof"] = ""
        self.assertIn(
            "FIRST_ACCOUNT_UNCONFIRMED", decision(self.data, self.now).reasons
        )

    def test_exact_bank_expiry_boundary(self):
        expiry = self.data["bank"]["until"]
        self.assertEqual(decision(self.data, expiry - 1).route, Route.FIRST)
        self.assertIn("BANK_PENDING", decision(self.data, expiry).reasons)

    def test_attestation_without_envelope_is_inconsistent(self):
        verdict = evaluate(Facts(attested_account=True))
        self.assertEqual(verdict.route, Route.STOP)
        self.assertIn("INCONSISTENT_INPUT", verdict.reasons)

    def test_misbound_proof_cannot_be_reviewed(self):
        self.data["bank"]["scope"] = "another-draft"
        Case.objects.filter(pk=self.c.pk).update(payload=seal(self.data))
        with self.assertRaises(Conflict):
            self.review()
        self.c.refresh_from_db()
        self.assertNotIn("review", self.c.data())

    def test_updated_rule_removes_earlier_approvals(self):
        self.review()
        old_scope = self.c.scope
        with patch("oic.domain.RULE", "future"):
            refresh_locked(self.c)
        self.assertNotEqual(old_scope, self.c.scope)
        self.assertFalse({"review", "bank", "callback"} & self.c.data().keys())
        self.assertIn("BANK_PENDING", self.c.reasons)

    def test_stale_route_is_recomputed_before_display(self):
        self.c.route = "REGELPROZESS"
        self.c.reasons = ["APPROVED_ACCOUNT"]
        self.c.save()
        refresh_locked(self.c)
        self.assertEqual(self.c.route, "VIER_AUGEN")
        self.assertIn("CHANGED_ACCOUNT", self.c.reasons)

    def test_corrupt_text_encodings_are_handled(self):
        with self.assertRaisesMessage(Invalid, "UTF-8"):
            preview(b"\xff")
        with self.assertRaisesMessage(Invalid, "UTF-8"):
            journal(b"\xff", self.clerk)


class Ledger(Setup):
    def setUp(self):
        self.review()
        self.other = Case.objects.get(number="RE-1042")
        self.payment_key = tag(settings.SECRET_KEY, self.payment["payment_id"])

    def existing_booking(self):
        Booking.objects.create(
            case=self.other,
            scope=self.other.scope,
            reference="previous",
            actor=self.clerk.username,
            payment=self.payment_key,
        )

    def reserve_current(self):
        return reserve(self.clerk, self.c.pk, self.c.version, self.payment)

    def reconcile(self, status):
        fields = {k: v for k, v in self.payment.items() if k != "due"}
        self.update("reconcile", dict(fields, status=status, source="new-entry"))

    def test_booking_blocks_duplicate_reservation(self):
        self.existing_booking()
        with self.assertRaisesMessage(Conflict, "bereits gebucht"):
            self.reserve_current()
        self.assertFalse(Reservation.objects.exists())

    def test_booking_blocks_second_journal_reference(self):
        self.existing_booking()
        with self.assertRaisesMessage(Conflict, "bereits gebucht"):
            self.reconcile("booked")
        self.assertEqual(Booking.objects.count(), 1)
        self.c.refresh_from_db()
        self.assertFalse(self.c.closed)

    def test_different_claim_cannot_reuse_payment_id(self):
        Reservation.objects.create(
            case=self.other,
            identity=self.other.identity,
            scope=self.other.scope,
            payment=self.payment_key,
        )
        with self.assertRaisesMessage(Conflict, "bereits reserviert"):
            self.reserve_current()
        self.assertEqual(Reservation.objects.get().case_id, self.other.pk)

    def test_previous_scope_does_not_authorize_new_draft(self):
        Reservation.objects.create(
            case=self.c,
            identity=self.c.identity,
            scope="previous",
            payment=self.payment_key,
        )
        with self.assertRaisesMessage(Conflict, "Andere Reservierung"):
            self.reserve_current()
        self.assertNotIn("reservation", self.c.data())

    def test_cancelled_journal_releases_reservation_and_review(self):
        self.reserve_current()
        self.c.refresh_from_db()
        self.reconcile("cancelled")
        self.assertFalse(self.c.closed)
        self.assertNotIn("review", self.c.data())
        self.assertFalse(Reservation.objects.filter(active=True).exists())


class Audit(Setup):
    def test_repeated_attachment_returns_same_case(self):
        source = enqueue(XML, "invoice.xml", "A")[0]
        c = work(source)
        before = c.events.count()
        self.assertEqual(attach(source.pk, {}).pk, c.pk)
        self.assertEqual(c.events.count(), before)

    def test_replaced_encrypted_original_fails_integrity_check(self):
        source = enqueue(XML, "invoice.xml", "A")[0]
        Source.objects.filter(pk=source.pk).update(
            original=settings.CIPHER.encrypt(b"replacement")
        )
        with self.assertRaisesMessage(CommandError, "Datei beschädigt"):
            call_command("audit_oic")

    def test_valid_signature_different_backup_contents(self):
        with (
            TemporaryDirectory() as tmp,
            patch("oic.management.commands.audit_oic.secret", return_value="12" * 32),
        ):
            out = io.StringIO()
            call_command("audit_oic", stdout=out)
            file = Path(tmp, "checkpoint.json")
            file.write_text(out.getvalue())
            enqueue(XML, "invoice.xml", "A")
            with self.assertRaisesMessage(CommandError, "passt nicht"):
                call_command("audit_oic", compare=file)
