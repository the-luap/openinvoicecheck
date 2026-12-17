"""Application tests. Run with python manage.py test oic.acceptance tests."""

from datetime import timedelta
from email.message import EmailMessage
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .catalog import REASONS
from .domain import Conflict, Invalid
from .erp import apply_csv
from .intake import enqueue, work
from .models import Booking, Case, Purchase
from .services import chain, change, refresh
from .views import article

A = "DE89370400440532013000"
B = "DE12500105170648489890"
CSV = (settings.BASE / "examples/orders.csv").read_bytes()
XML = (settings.BASE / "examples/invoice.xml").read_bytes()


@override_settings(OIC_DATA="test", ISOLATED=False)
class Workflow(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_oic")
        cls.clerk = User.objects.get(username="Accounts Payable")
        cls.second = User.objects.get(username="Reviewer")
        cls.order = User.objects.get(username="Procurement")

    def setUp(self):
        self.c = Case.objects.get(number="RE-1042")
        self.reply = dict(
            number="RE-1042",
            iban=A,
            amount="3280,00",
            payee=self.c.supplier,
            source="EK-51",
            position="Accounts Payable",
        )

    def do(self, action, data, user=None):
        self.c = change(user or self.clerk, self.c.pk, self.c.version, action, data)
        return self.c

    def review(self):
        p = self.c.data()["payment"].copy()
        p.pop("currency")
        p.pop("due")
        return dict(p, source="Second review", result="same")

    def test_change_account_never_reuses_old_callback(self):
        c = self.do("callback", self.reply)
        self.assertEqual(c.route, "SECOND_REVIEW")
        original = c.data()["payment"]
        self.do("review", self.review(), self.second)
        self.do("payment", dict(original, iban=B))
        data = self.c.data()
        self.assertNotEqual(c.scope, self.c.scope)
        self.assertEqual(self.c.route, "BLOCKED")
        self.assertTrue({"callback", "review", "bank"}.isdisjoint(data))
        self.do("payment", original)
        self.assertIn("FIRST_ACCOUNT_UNCONFIRMED", self.c.reasons)
        self.assertEqual(self.c.draft, 3)

    def test_every_payment_field_invalidates(self):
        self.do("callback", self.reply)
        p = self.c.data()["payment"]
        for key, value in dict(
            amount="1.00",
            payee="Other",
            currency="USD",
            reference="new",
            due="2028-01-01",
            payment_id="new",
        ).items():
            with self.subTest(key=key):
                scope = self.c.scope
                self.do("payment", dict(p, **{key: value}))
                self.assertNotEqual(scope, self.c.scope)
                self.assertNotIn("bank", self.c.data())
                self.assertNotIn("callback", self.c.data())

    def test_conflict_stays_blocked(self):
        self.do("callback", dict(self.reply, iban=B))
        self.assertEqual(self.c.route, "BLOCKED")
        self.do("callback", self.reply)
        self.assertEqual(self.c.route, "BLOCKED")

    def test_not_my_contact(self):
        with self.assertRaises(Invalid):
            self.do("callback", dict(self.reply, source="Mail"))

    def test_pending_close_unavailable_no_match(self):
        for result in ("pending", "close", "unavailable", "no_match"):
            self.do(
                "bank",
                dict(result=result, source="Portal", payee=self.c.supplier, iban=A),
            )
            self.assertIn("BANK_" + result.upper(), self.c.reasons)
        self.do("callback", self.reply)
        self.assertEqual(self.c.route, "BLOCKED")
        with self.assertRaises(Invalid):
            self.do(
                "bank",
                dict(result="match", source="Test", payee=self.c.supplier, iban=A),
            )
        self.do("payment", dict(self.c.data()["payment"], payment_id="new"))
        self.assertEqual(self.c.route, "BLOCKED")

    def test_journal_idempotence_and_audit(self):
        self.do("callback", self.reply)
        self.do("review", self.review(), self.second)
        p = self.c.data()["payment"]
        p.pop("due")
        booking = dict(p, status="booked", source="777")
        with self.assertRaises(Invalid):
            self.do("reconcile", dict(booking, amount="3"))
        self.do("reconcile", booking)
        self.assertTrue(self.c.closed)
        with self.assertRaises(Invalid):
            self.do("reconcile", booking)
        self.assertEqual(Booking.objects.count(), 1)
        prev = ""
        for event in self.c.events.order_by("version"):
            prev = chain(prev, event)
            self.assertEqual(prev, event.digest)
            self.assertNotIn(A, event.snapshot)

    def test_identity_not_just_role(self):
        self.do("callback", self.reply)
        self.clerk.groups.add(Group.objects.get(name="Reviewer"))
        with self.assertRaises(Invalid):
            self.do("review", self.review())
        with self.assertRaises(PermissionDenied):
            self.do("callback", self.reply, self.second)

    def test_stale_tab(self):
        version = self.c.version
        self.do("callback", self.reply)
        with self.assertRaises(Conflict):
            change(self.clerk, self.c.pk, version, "callback", self.reply)

    def test_expired_review(self):
        self.do("callback", self.reply)
        self.do("review", self.review(), self.second)
        future = timezone.now() + timedelta(days=8)
        with patch("django.utils.timezone.now", return_value=future):
            refresh()
        self.c.refresh_from_db()
        self.assertNotIn("review", self.c.data())
        self.assertIn("BANK_PENDING", self.c.reasons)
        self.assertIn("FIRST_ACCOUNT_UNCONFIRMED", self.c.reasons)

    def test_csv_revision_and_atomicity(self):
        self.assertEqual(apply_csv(CSV, "ERP"), 0)
        for data in (
            CSV + b"bad\n",
            CSV.replace(b"3280", b"1234"),
            CSV.replace(b"EK-52", b"EK-53"),
        ):
            with self.assertRaises(Invalid):
                apply_csv(data, "ERP")
        self.do("callback", self.reply)
        self.assertEqual(apply_csv(CSV.replace(b"EK-51;no;1", b"EK-51;no;2"), "ERP"), 1)
        self.c.refresh_from_db()
        self.assertNotIn("callback", self.c.data())

    def test_ubl_and_mail_same_case(self):
        s, _ = enqueue(XML, "invoice.xml", "A")
        c = work(s)
        self.assertEqual(c.order, "8053")
        mail = EmailMessage()
        mail.set_content("Test")
        mail.add_attachment(
            XML, maintype="application", subtype="xml", filename="document.xml"
        )
        source, _ = enqueue(mail.as_bytes(), "inbox.eml", "B")
        self.assertEqual(work(source).pk, c.pk)
        self.assertEqual(c.sources.count(), 2)
        self.assertFalse(enqueue(XML, "copy.xml", "A")[1])
        self.assertNotIn(XML, bytes(s.original))
        edited, _ = enqueue(XML.replace(b"246.00", b"248.00"), "change.xml", "A")
        self.assertIn("UNIQUE_CONFLICT", work(edited).reasons)
        c.refresh_from_db()
        self.assertIn("UNIQUE_CONFLICT", c.reasons)

    def test_reject_invalid_attachments(self):
        for content, name in [
            (b"<!DOCTYPE x><x/>", "bad.xml"),
            (b"%PDF-1", "bad.pdf"),
            (b"{}", "proof.itp"),
            (b"broken", "broken.eml"),
        ]:
            s, _ = enqueue(content, name, "A")
            work(s)
            s.refresh_from_db()
            self.assertEqual(s.status, "Error")
            self.assertIsNone(s.case_id)

    def test_cii(self):
        xml = b"""<CrossIndustryInvoice xmlns="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100">
        <ExchangedDocument><ID>C1</ID><TypeCode>380</TypeCode></ExchangedDocument>
        <SupplyChainTradeTransaction><ApplicableHeaderTradeAgreement>
        <SellerTradeParty><Name>Example Works GmbH</Name></SellerTradeParty>
        <BuyerTradeParty><Name>Example Procurement GmbH</Name></BuyerTradeParty>
        <BuyerOrderReferencedDocument><IssuerAssignedID>8053</IssuerAssignedID></BuyerOrderReferencedDocument>
        </ApplicableHeaderTradeAgreement><ApplicableHeaderTradeSettlement>
        <InvoiceCurrencyCode>EUR</InvoiceCurrencyCode>
        <SpecifiedTradeSettlementPaymentMeans><PayeePartyCreditorFinancialAccount>
        <IBANID>DE89370400440532013000</IBANID>
        </PayeePartyCreditorFinancialAccount></SpecifiedTradeSettlementPaymentMeans>
        <SpecifiedTradePaymentTerms><DueDateDateTime><DateTimeString>20270131</DateTimeString></DueDateDateTime></SpecifiedTradePaymentTerms>
        <SpecifiedTradeSettlementHeaderMonetarySummation><DuePayableAmount>246.00</DuePayableAmount></SpecifiedTradeSettlementHeaderMonetarySummation>
        </ApplicableHeaderTradeSettlement></SupplyChainTradeTransaction></CrossIndustryInvoice>"""
        case = work(enqueue(xml, "cii.xml", "A")[0])
        self.assertEqual(case.data()["invoice"]["due"], "2027-01-31")

    def test_api_receipt_and_forged_flags(self):
        self.client.force_login(self.clerk)
        url = f"/v1/cases/{self.c.pk}/callbacks"

        def send(**extra):
            return self.client.post(
                url,
                dict(self.reply, version=self.c.version, **extra),
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY="sample",
            )

        self.assertEqual(send(verified=True).status_code, 400)
        first = send()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), send().json())
        self.assertEqual(send(iban=B).status_code, 409)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_permissions_and_html(self):
        self.client.force_login(self.clerk)
        for path in (
            "/",
            "/inbox/",
            "/help/",
            "/help/?doc=plan",
            "/help/?q=F04",
            "/suppliers/",
            reverse("case", args=[self.c.pk]),
        ):
            self.assertEqual(self.client.get(path).status_code, 200)
        form = self.client.get(reverse("action", args=[self.c.pk, "callback"]))
        self.assertNotContains(form, A)
        self.assertEqual(self.client.get("/operations/").status_code, 403)
        self.client.force_login(User.objects.get(username="Operations"))
        self.assertEqual(self.client.get("/operations/").status_code, 200)
        self.assertEqual(
            self.client.get(reverse("case", args=[self.c.pk])).status_code, 403
        )

    def test_help_catalog(self):
        for id in {f"{p}{i:02}" for i in range(1, 11) for p in "FB"} | {
            i for _, i in REASONS.values()
        }:
            self.assertTrue(article(id), id)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.clerk)
        self.assertEqual(
            client.post(
                reverse("action", args=[self.c.pk, "assign"]),
                {"version": self.c.version},
            ).status_code,
            403,
        )

    def test_api_reservation_stale_and_replay(self):
        self.do("callback", self.reply)
        self.do("review", self.review(), self.second)
        data = self.c.data()["payment"]
        self.client.force_login(self.clerk)
        endpoint = f"/v1/cases/{self.c.pk}/reserve"
        fields = dict(data, version=self.c.version)

        def send(key, payload):
            return self.client.post(
                endpoint,
                payload,
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY=key,
            )

        self.assertEqual(send("one", dict(fields, iban=B)).status_code, 400)
        first = send("one", fields)
        self.assertEqual(first.status_code, 200)
        self.assertFalse(first.json()["payment_authorized"])
        self.assertEqual(send("one", fields).json(), first.json())
        self.assertEqual(send("two", fields).status_code, 409)
        self.c.refresh_from_db()
        self.do("payment", dict(data, iban=B))
        self.assertFalse(self.c.reservation_set.filter(active=True).exists())

    def test_operational_checks(self):
        self.client.force_login(self.clerk)
        payload = dict(source="TEST-1", days="3", result="documented")
        self.assertEqual(self.client.post("/operations/B01/", payload).status_code, 403)
        self.client.force_login(User.objects.get(username="Operations"))
        self.assertContains(
            self.client.post("/operations/B01/", payload, follow=True), "TEST-1"
        )

    def test_old_erp_after_preview(self):
        self.client.force_login(self.order)
        from django.core.files.uploadedfile import SimpleUploadedFile

        content = CSV.replace(b"EK-51;no;1", b"EK-51;no;2")
        preview_response = self.client.post(
            "/inbox/", dict(mode="csv", file=SimpleUploadedFile("test.csv", content))
        )
        self.assertContains(preview_response, "Preview")
        self.assertEqual(Purchase.objects.get(pk="8051").revision, 1)
        self.client.post(
            "/inbox/", dict(mode="apply", batch=preview_response.context["batch"])
        )
        self.assertEqual(Purchase.objects.get(pk="8051").revision, 2)

    def test_online_help_all_views(self):
        self.client.force_login(self.order)
        for doc in ("plan", "ux", "ops"):
            self.assertEqual(self.client.get("/help/?doc=" + doc).status_code, 200)

    def test_journal_batch_rolls_back(self):
        from .erp import JOURNAL, journal

        self.do("callback", self.reply)
        self.do("review", self.review(), self.second)
        p = self.c.data()["payment"]
        row = f"{self.c.pk};{self.c.version};{p['payment_id']};RE-1042;{self.c.supplier};{A};3280.00;EUR;J42;booked\n"
        batch = (JOURNAL + "\n" + row).encode()
        self.assertEqual(len(journal(batch, self.clerk)), 1)
        with self.assertRaises(Invalid):
            journal(batch + row.encode(), self.clerk, apply=True)
        self.assertFalse(Booking.objects.exists())
        journal(batch, self.clerk, apply=True)
        self.assertEqual(Booking.objects.count(), 1)

    def test_missing_formal_keeps_case_open(self):
        from .domain import decision

        self.do("callback", self.reply)
        data = dict(self.c.data(), kind="UBL", formal="rejected")
        self.assertEqual(
            decision(data, timezone.now().timestamp()).reasons, ("FORMAL_OPEN",)
        )


from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import connections
from django.test import TransactionTestCase, skipUnlessDBFeature

from .models import Reservation
from .services import reserve


class Parallel(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_double_export(self):
        call_command("setup_oic")
        c = Case.objects.get(number="RE-1043")
        p = c.data()["payment"]
        second = User.objects.get(username="Reviewer")
        clerk = User.objects.get(username="Accounts Payable")
        fields = {
            k: p[k] for k in ("iban", "payee", "reference", "payment_id", "amount")
        }
        c = change(
            second,
            c.pk,
            c.version,
            "review",
            dict(fields, source="Journal", result="same"),
        )
        barrier = Barrier(2)

        def run_one(_):
            try:
                barrier.wait(timeout=10)
                reserve(clerk, c.pk, c.version, p)
                return "reserved"
            except Conflict:
                return "conflict"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(
                sorted(pool.map(run_one, range(2))), ["conflict", "reserved"]
            )
        self.assertEqual(Reservation.objects.filter(active=True).count(), 1)
