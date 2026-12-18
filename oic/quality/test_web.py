"""Exercise browser-facing workflows with the same HTTP forms as the templates."""

from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from oic.acceptance import CSV, XML
from oic.erp import JOURNAL
from oic.intake import enqueue, work
from oic.models import Booking, Case, ConnectionState, Control, Source
from oic.parser import parse

from .base import Setup
from .test_intake import pdf


class Navigation(Setup):
    def test_demo_switch_and_ops_landing(self):
        self.assertContains(self.client.get("/login/"), "demo role")
        self.assertRedirects(
            self.client.post("/login/", {"role": "Operations"}),
            "/",
            target_status_code=302,
        )
        self.assertRedirects(self.client.get("/"), "/operations/")
        self.client.post("/logout/")
        self.assertRedirects(self.client.get("/"), "/login/?next=/")

    def test_unknown_demo_role_does_not_log_in(self):
        self.assertEqual(
            self.client.post("/login/", {"role": "Administrator"}).status_code, 200
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_readiness_binds_profile_and_buyer(self):
        self.assertEqual(self.client.get("/health/").json(), {"ready": True})
        with self.settings(BUYER="Other"):
            response = self.client.get("/health/")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"ready": False})

    def test_asset_allowlist(self):
        for name in ("style.css", "mark.svg", "favicon.svg"):
            with self.subTest(name=name):
                response = self.client.get("/assets/" + name)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(b"".join(response.streaming_content))
        self.assertEqual(self.client.get("/assets/settings.py").status_code, 404)

    def test_search_persists_across_filter_and_clear(self):
        self.client.force_login(self.clerk)
        response = self.client.post("/", {"q": " north MILL "})
        self.assertContains(response, "RE-1042")
        self.assertNotContains(response, "RE-1043")
        self.assertEqual(
            self.client.get("/?route=BLOCKED").context["page"].paginator.count, 0
        )
        self.client.post("/", {"q": ""})
        self.assertContains(self.client.get("/?route=BLOCKED"), "RE-1041")
        self.assertEqual(self.client.get("/?route=unknown").context["total"], 3)

    def test_queue_and_route_are_independent(self):
        self.client.force_login(self.clerk)
        Case.objects.filter(pk=self.c.pk).update(owner=self.clerk.username)
        response = self.client.get("/?queue=mine&route=SECOND_REVIEW&sort=-date")
        self.assertContains(response, self.c.number)
        self.assertContains(response, 'aria-sort="descending"')
        self.assertEqual(response.context["total"], 1)
        empty = self.client.get("/?queue=mine&route=BLOCKED")
        self.assertNotContains(empty, self.c.number)
        self.assertEqual(empty.context["total"], 1)
        self.assertEqual(empty.context["page"].paginator.count, 0)
        self.assertContains(self.client.get("/?route=mine"), self.c.number)

    def test_sort_by_due_date_and_default_priority(self):
        self.client.force_login(self.clerk)
        for sort, first in (
            ("date", "RE-1041"),
            ("-date", "RE-1043"),
            ("unknown", "RE-1041"),
        ):
            response = self.client.get("/", {"sort": sort})
            self.assertEqual(response.context["page"][0].number, first)

    def test_help_index_and_article_text(self):
        self.client.force_login(self.clerk)
        index = self.client.get("/help/")
        self.assertContains(index, 'class="topic"', count=20)
        self.assertContains(index, "/help/?q=F04")
        self.assertContains(self.client.get("/help/?q=switchboard"), "Callback")
        self.assertContains(self.client.get("/help/?q=f04"), "Callback")
        self.assertNotContains(
            self.client.get("/help/?q=F09"), "Callback to confirm an account"
        )

    def test_help_article_and_empty_search(self):
        self.client.force_login(self.shop)
        self.assertContains(self.client.get("/help/?q=F04"), "Callback")
        self.assertContains(self.client.get("/help/?q=unknown999"), "No results")
        self.assertContains(
            self.client.get("/help/?doc=connections"), "Set up connections"
        )

    def test_csv_template_only_for_procurement(self):
        self.client.force_login(self.clerk)
        self.assertEqual(self.client.get("/sample/").status_code, 403)
        self.client.force_login(self.shop)
        response = self.client.get("/sample/")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), CSV)

    @override_settings(CONNECTIONS={"mail": {}, "erp": {}})
    def test_operations_separates_missing_and_healthy_connectors(self):
        self.client.force_login(self.ops)
        ConnectionState.objects.create(name="mail", healthy=True)
        checks = {
            label: bool(ok)
            for label, _, ok, _ in self.client.get("/operations/").context["checks"]
        }
        self.assertTrue(checks["IMAP"])
        self.assertFalse(checks["ERP over HTTPS"])

    def test_control_rejects_external_url_and_invalid_duration(self):
        self.client.force_login(self.ops)
        for ref, days in (("https://example.invalid", 1), ("Ref", 0), ("Ref", 366)):
            response = self.client.post(
                "/operations/B01/",
                dict(source=ref, result="documented", days=days),
                follow=True,
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(Control.objects.exists())
        self.assertEqual(self.client.post("/operations/B99/").status_code, 404)


class CaseForms(Setup):
    def setUp(self):
        self.client.force_login(self.clerk)
        self.url = f"/cases/{self.c.pk}/"

    def test_assign_remind_and_clear(self):
        self.assertNotContains(self.client.get("/?route=mine"), self.c.number)
        response = self.client.post(
            self.url + "assign/", dict(version=self.c.version, reminder="2028-02-29")
        )
        self.assertRedirects(response, self.url)
        self.assertContains(self.client.get("/?route=mine"), "2028-02-29")
        self.c.refresh_from_db()
        self.assertEqual(self.c.owner, self.clerk.username)
        self.client.post(
            self.url + "assign/", dict(version=self.c.version, reminder="")
        )
        self.c.refresh_from_db()
        self.assertNotIn("reminder", self.c.data())

    def test_invalid_calendar_date_preserves_fields_without_writing(self):
        response = self.client.post(
            self.url + "assign/", dict(version=self.c.version, reminder="2027-02-29")
        )
        self.assertContains(response, "Invalid date", status_code=400)
        self.assertContains(response, 'value="2027-02-29"', status_code=400)
        self.c.refresh_from_db()
        self.assertEqual(self.c.owner, "")

    def test_stale_form_shows_conflict_and_no_submit(self):
        self.update("assign", {})
        response = self.client.post(
            self.url + "assign/", dict(version=self.c.version - 1)
        )
        self.assertContains(response, "Check current draft", status_code=409)
        self.assertNotContains(response, 'name="version"', status_code=409)

    def test_missing_case_and_action(self):
        missing = uuid4()
        self.assertEqual(self.client.get(self.url + "bogus/").status_code, 404)
        self.assertEqual(
            self.client.post(f"/cases/{missing}/assign/", dict(version=1)).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/checks/{missing}/sample/").status_code, 403
        )
        self.client.force_login(self.second)
        self.assertEqual(
            self.client.post(f"/checks/{missing}/sample/").status_code, 404
        )
        self.assertEqual(
            self.client.post(f"/checks/{self.c.pk}/bogus/").status_code, 404
        )

    def test_missing_api_case(self):
        response = self.client.post(
            f"/v1/cases/{uuid4()}/sight",
            dict(version=1),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY="missing",
        )
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json())

    def test_conflicting_sight_limits_actions(self):
        self.update("sight", dict(result="different", source="PDF"))
        response = self.client.get(self.url)
        self.assertEqual(response.context["c"].route, "BLOCKED")
        self.assertEqual(
            {key for key, _ in response.context["actions"]},
            {"report", "assign", "payment"},
        )

    @override_settings(CONNECTIONS={"bank": {"key": "dummy"}})
    def test_queued_bank_hides_manual_entry(self):
        self.client.post(
            f"/checks/{self.c.pk}/bank/", dict(version=self.c.version, consent="yes")
        )
        response = self.client.get(self.url)
        self.assertContains(response, "Request queued")
        self.assertNotIn("bank", dict(response.context["actions"]))

    def test_review_disagreement_is_recorded(self):
        self.client.force_login(self.second)
        response = self.client.post(
            self.url + "review/",
            dict(version=self.c.version, result="different", source="Bank"),
        )
        self.assertRedirects(response, self.url)
        self.c.refresh_from_db()
        self.assertIn("CONSISTENCY_CONFLICT", self.c.reasons)
        self.assertNotIn("review", self.c.data())


class ImportForms(Setup):
    def setUp(self):
        self.client.force_login(self.clerk)

    def upload(self, mode, name, content):
        return self.client.post(
            "/inbox/", {"mode": mode, "file": SimpleUploadedFile(name, content)}
        )

    def preview_booking(self):
        self.review()
        self.assertEqual(
            self.client.get(f"/cases/{self.c.pk}/").context["priority"], "reconcile"
        )
        fields = dict(
            self.payment,
            case_id=str(self.c.pk),
            version=str(self.c.version),
            source="journal-123",
            status="booked",
        )
        row = ";".join(fields[key] for key in JOURNAL.split(";"))
        response = self.upload(
            "journal", "bookings.csv", f"{JOURNAL}\n{row}\n".encode()
        )
        self.assertContains(response, "Journal preview")
        self.assertFalse(Booking.objects.exists())
        return response.context["batch"]

    def test_journal_preview_commit_and_replay(self):
        batch = self.preview_booking()
        data = dict(mode="match", batch=batch)
        self.assertRedirects(self.client.post("/inbox/", data), "/inbox/")
        response = self.client.get(f"/cases/{self.c.pk}/")
        self.assertTrue(response.context["c"].closed)
        self.assertEqual(response.context["actions"], [])
        self.assertContains(self.client.post("/inbox/", data), "Preview expired")
        self.assertEqual(Booking.objects.get().reference, "journal-123")

    def test_journal_wrong_preview_token(self):
        self.preview_booking()
        self.assertContains(
            self.client.post("/inbox/", dict(mode="match", batch="wrong")),
            "Another preview",
        )
        self.assertFalse(Booking.objects.exists())

    def test_journal_draft_changed_after_preview(self):
        batch = self.preview_booking()
        self.update("payment", dict(self.payment, amount="2.00"))
        response = self.client.post("/inbox/", dict(mode="match", batch=batch))
        self.assertContains(response, "out of date")
        self.assertFalse(Booking.objects.exists())

    def test_invoice_upload_dedup_and_download(self):
        for name in ("original.xml", "copy.xml"):
            self.assertRedirects(self.upload("invoice", name, XML), "/inbox/")
        src = Source.objects.get()
        url = f"/document/{src.pk}/"
        response = self.client.get(url)
        self.assertEqual(response["Content-Type"], "application/octet-stream")
        self.assertIn(f"Document-{src.pk}.xml", response["Content-Disposition"])
        self.assertEqual(response.content, XML)
        self.client.force_login(self.ops)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_retry_resets_failed_import(self):
        src = enqueue(b"bad", "bad.xml", "A")[0]
        work(src)
        src.refresh_from_db()
        self.assertEqual(src.status, "Error")
        self.assertRedirects(
            self.client.post("/inbox/", dict(mode="retry", id=src.pk)), "/inbox/"
        )
        src.refresh_from_db()
        self.assertEqual((src.status, src.attempts, src.error), ("Queued", 0, ""))
        self.assertContains(
            self.client.post("/inbox/", dict(mode="retry", id="bad")),
            "Invalid import ID",
        )

    def test_visual_pdf_invalid_then_valid_manual_capture(self):
        source = enqueue(pdf(), "manual.pdf", "A")[0]
        work(source)
        url = f"/inbox/{source.pk}/"
        self.assertContains(self.client.get(url), "Enter PDF details")
        fields = parse(XML, ".xml")["raw"]
        self.assertContains(
            self.client.post(url, dict(fields, due="2027-02-29")), "Due date"
        )
        self.assertFalse(Case.objects.filter(digest=source.digest).exists())
        response = self.client.post(url, fields)
        c = Case.objects.get(digest=source.digest)
        self.assertRedirects(response, f"/cases/{c.pk}/")
        self.assertEqual(c.data()["formal"], "manual")
        self.assertEqual(self.client.get(url).status_code, 404)
