import io
import tempfile
import time
from datetime import timedelta
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone
from pypdf import PdfWriter

from oic.acceptance import XML
from oic.domain import Invalid, sha
from oic.intake import attach, enqueue, work
from oic.management.commands.worker import cleanup, collect, tick
from oic.models import Source
from oic.parser import hybrid_report, parse

from .base import Setup

REPORT = b"""<validation><pdf><report><jobs><job><validationReport jobEndStatus="normal" isCompliant="true" profileName="PDF/A-3u validation profile"/></job></jobs></report><summary status="valid"/></pdf><xml><info><profile>urn:cen.eu:en16931:2017</profile><rules><failed>0</failed></rules></info><summary status="valid"/></xml><summary status="valid"/></validation>"""


def pdf(password=False, names=()):
    doc = PdfWriter()
    doc.add_blank_page(width=100, height=100)
    for name in names:
        doc.add_attachment(name, b"<x/>")
    if password:
        doc.encrypt("test")
    output = io.BytesIO()
    doc.write(output)
    return output.getvalue()


def mail(*parts):
    message = EmailMessage()
    message.set_content("Test")
    for name, value in parts:
        message.add_attachment(
            value, maintype="application", subtype="octet-stream", filename=name
        )
    return message.as_bytes()


class Formats(SimpleTestCase):
    def test_components_valid(self):
        self.assertTrue(hybrid_report(REPORT))

    def test_positive_summary_failed_pdf(self):
        self.assertFalse(hybrid_report(REPORT.replace(b'valid"', b'invalid"', 1)))

    def test_false_pdfa(self):
        self.assertFalse(hybrid_report(REPORT.replace(b"true", b"false")))

    def test_pdfa_version(self):
        self.assertFalse(hybrid_report(REPORT.replace(b"A-3u", b"A-2u")))

    def test_xml_failure(self):
        self.assertFalse(hybrid_report(REPORT.replace(b">0<", b">1<")))

    def test_profile(self):
        self.assertFalse(hybrid_report(REPORT.replace(b"en16931", b"basic")))

    def test_invalid_metadata(self):
        self.assertFalse(
            hybrid_report(
                REPORT.replace(
                    b"</pdf>", b"<messages><error>XMP</error></messages></pdf>"
                )
            )
        )

    def test_ambiguous_report(self):
        self.assertFalse(
            hybrid_report(REPORT.replace(b"</xml>", b'<summary status="valid"/></xml>'))
        )

    def test_pdf_encryption(self):
        with self.assertRaises(ValueError):
            parse(pdf(password=True), ".pdf")

    def test_multiple_attachments(self):
        with self.assertRaises(ValueError):
            parse(pdf(names=("factur-x.xml", "extra.xml")), ".pdf")

    def test_eml_ambiguous(self):
        with self.assertRaises(ValueError):
            parse(mail(("a.xml", XML), ("b.xml", XML)), ".eml")

    def test_ambiguous_iban(self):
        with self.assertRaises(ValueError):
            parse(
                XML.replace(
                    b"<a:PayeeFinancialAccount>",
                    b"<a:PayeeFinancialAccount><c:ID>other</c:ID>",
                ),
                ".xml",
            )

    def test_currency_mismatch(self):
        with self.assertRaises(ValueError):
            parse(
                XML.replace(b'currencyID="EUR"', b'currencyID="USD"'),
                ".xml",
            )

    def test_unsupported_credit_note(self):
        with self.assertRaises(ValueError):
            parse(XML.replace(b"380", b"381"), ".xml")


class Intake(Setup):
    def test_visual_pdf_and_mail_same_hash(self):
        data = pdf()
        for raw, label in ((data, "a.pdf"), (mail(("a.pdf", data)), "b.eml")):
            s = enqueue(raw, label, "A")[0]
            work(s)
            s.refresh_from_db()
            self.assertEqual(s.status, "Visual check")
            self.assertEqual(s.document_digest, sha(data))
            c = attach(
                s.id,
                dict(
                    raw=parse(XML, ".xml")["raw"],
                    digest=s.document_digest,
                    kind="PDF · Manual",
                ),
            )
        self.assertEqual(c.sources.count(), 2)

    def test_tampered_original(self):
        source = enqueue(XML, "a.xml", "A")[0]
        source.digest = "0" * 64
        work(source)
        source.refresh_from_db()
        self.assertEqual(source.status, "Error")

    def test_worker_timeout(self):
        s = enqueue(XML, "a.xml", "A")[0]
        with patch("oic.intake.parse", side_effect=TimeoutError):
            work(s)
        s.refresh_from_db()
        self.assertIn("Time limit", s.error)

    def test_repeat_job(self):
        s = enqueue(XML, "a.xml", "A")[0]
        work(s)
        with patch("oic.intake.parse") as process:
            work(s)
            process.assert_not_called()

    def test_file_limits(self):
        for raw, name in ((b"", "a.xml"), (b"a" * 10_000_001, "b.pdf"), (XML, "c.exe")):
            with self.assertRaises(Invalid):
                enqueue(raw, name, "A")

    def test_spool_expiry(self):
        with tempfile.TemporaryDirectory() as root:
            files = [
                Path(root, name)
                for name in (
                    "a.xml.in",
                    "a.xml.tmp",
                    "a.xml.out",
                    "heartbeat",
                    "unknown",
                )
            ]
            for p in files:
                p.write_bytes(b"x")
            cleanup(Path(root), time.time())
            self.assertTrue(all(p.exists() for p in files))
            cleanup(Path(root), time.time() + 125)
            self.assertEqual(
                [p.exists() for p in files], [False, False, False, True, True]
            )

    def test_oversized_inbox_retained(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root, "large.xml")
            source.write_bytes(b"X" * 10_000_001)
            collect(source)
            self.assertEqual(len(list(Path(root).glob("*.rejected"))), 1)

    def test_replaced_path_not_removed(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root, "incoming.xml")
            p.write_bytes(XML)

            def capture(*args):
                p.write_bytes(b"next")
                return enqueue(*args)

            with patch("oic.management.commands.worker.enqueue", side_effect=capture):
                collect(p)
            self.assertEqual(p.read_bytes(), b"next")
            self.assertTrue(Source.objects.filter(digest=sha(XML)).exists())

    def test_symlink_skipped(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root, "link.xml")
            p.symlink_to(Path(__file__))
            collect(p)
            self.assertTrue(p.is_symlink())
            self.assertFalse(Source.objects.exists())

    def test_stalled_work(self):
        src = enqueue(XML, "invoice.xml", "A")[0]
        Source.objects.filter(pk=src.pk).update(
            status="Processing", attempts=3, touched=timezone.now() - timedelta(minutes=3)
        )
        with tempfile.TemporaryDirectory() as root, self.settings(INBOX=Path(root)):
            tick()
        src.refresh_from_db()
        self.assertEqual(src.status, "Error")

    def test_worker_end_to_end(self):
        from django.core.management import call_command

        with tempfile.TemporaryDirectory() as root, self.settings(INBOX=Path(root)):
            Path(root, "test.xml").write_bytes(XML)
            call_command("worker", once=True)
            self.assertEqual(Source.objects.get().status, "Imported")

    def test_isolated_roundtrip(self):
        import json

        from oic.intake import dispatch
        from oic.sandbox import publish

        with (
            tempfile.TemporaryDirectory() as root,
            self.settings(SPOOL=Path(root), ISOLATED=True),
        ):

            def reply(seconds):
                path = next(Path(root).glob("*.in"))
                publish(
                    path.with_suffix(".out"),
                    json.dumps(parse(path.read_bytes(), ".xml")).encode(),
                )

            with patch("oic.intake.time.sleep", side_effect=reply):
                self.assertEqual(dispatch(XML, ".xml")["digest"], sha(XML))
            self.assertFalse(list(Path(root).iterdir()))

    def test_isolated_timeout_cleanup(self):
        from oic.intake import dispatch

        with (
            tempfile.TemporaryDirectory() as root,
            self.settings(SPOOL=Path(root), ISOLATED=True),
        ):
            with patch("oic.intake.time.sleep"), self.assertRaises(TimeoutError):
                dispatch(XML, ".xml")
            self.assertFalse(list(Path(root).iterdir()))
