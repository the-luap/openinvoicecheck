"""Worker recovery and file exchanges with the isolated parser."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase
from django.utils import timezone

from oic.acceptance import XML
from oic.connections import sync
from oic.domain import sha
from oic.intake import dispatch
from oic.management.commands.worker import collect, tick
from oic.models import BankJob, Source, System
from oic.sandbox import process_pending, publish

from .base import Setup


class Spool(SimpleTestCase):
    def test_bad_file_and_good_file_processed_independently(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            publish(root / "bad.xml.in", b"not an invoice")
            publish(root / "ok.xml.in", XML)
            process_pending(root)
            self.assertTrue((root / "heartbeat").exists())
            self.assertEqual(
                json.loads((root / "bad.xml.out").read_bytes()), {"failed": True}
            )
            result = json.loads((root / "ok.xml.out").read_bytes())
            self.assertEqual(result["digest"], sha(XML))
            self.assertEqual(result["raw"]["number"], "TEST-8053")
            self.assertFalse(list(root.glob("*.tmp")))

    def test_timed_out_request_has_no_late_output(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "late.xml.in"
            publish(path, XML)

            def complete(raw, ext):
                path.unlink()
                return {"digest": sha(raw)}

            with patch("oic.sandbox.run", side_effect=complete):
                process_pending(root)
            self.assertFalse(path.with_suffix(".out").exists())

    def test_worker_and_parser_round_trip(self):
        with TemporaryDirectory() as tmp, self.settings(ISOLATED=True, SPOOL=Path(tmp)):
            with patch(
                "oic.intake.time.sleep",
                side_effect=lambda _: process_pending(Path(tmp)),
            ):
                result = dispatch(XML, ".xml")
            self.assertEqual(result["kind"], "UBL")
            self.assertEqual(result["digest"], sha(XML))
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["heartbeat"])


class Worker(Setup):
    def test_worker_records_parser_heartbeat_only_if_present(self):
        with (
            TemporaryDirectory() as tmp,
            self.settings(ISOLATED=True, SPOOL=Path(tmp), INBOX=Path(tmp, "inbox")),
        ):
            tick()
            self.assertIsNone(System.objects.get().parser)
            process_pending(Path(tmp))
            tick()
            state = System.objects.get()
            self.assertIsNotNone(state.parser)
            self.assertLess(abs((state.heartbeat - state.parser).total_seconds()), 2)

    def test_inbox_read_error_keeps_other_files_and_worker_alive(self):
        with TemporaryDirectory() as tmp, self.settings(INBOX=Path(tmp)):
            doc = Path(tmp, "invoice.xml")
            ignored = Path(tmp, "unfinished.part")
            doc.write_bytes(XML)
            ignored.write_bytes(b"partial")
            with (
                patch(
                    "oic.management.commands.worker.collect",
                    side_effect=PermissionError,
                ),
                self.assertLogs(level="WARNING") as logs,
            ):
                tick()
            self.assertIn("B04", logs.output[0])
            self.assertTrue(doc.exists())
            tick()
            self.assertTrue(ignored.exists())
            self.assertEqual(Source.objects.get().status, "übernommen")

    def test_already_claimed_file_is_skipped(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "invoice.xml")
            path.write_bytes(XML)
            with patch.object(Path, "rename", side_effect=FileNotFoundError):
                collect(path)
            self.assertFalse(Source.objects.exists())

    def test_once_propagates_processing_failure(self):
        with (
            patch("oic.management.commands.worker.tick", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            call_command("worker", once=True)

    def test_daemon_retries_after_transient_failure_without_logging_payload(self):
        with (
            patch(
                "oic.management.commands.worker.tick",
                side_effect=[OSError("private"), None],
            ) as run,
            patch("oic.management.commands.worker.close_old_connections"),
            patch(
                "oic.management.commands.worker.time.sleep",
                side_effect=[None, KeyboardInterrupt],
            ),
            self.assertLogs(level="ERROR") as logs,
            self.assertRaises(KeyboardInterrupt),
        ):
            call_command("worker")
        self.assertEqual(run.call_count, 2)
        self.assertNotIn("private", logs.output[0])

    def test_idle_or_running_job_does_not_send_another_request(self):
        with (
            self.settings(CONNECTIONS={"bank": {"key": "dummy"}}),
            patch("oic.connections.verify_account") as send,
        ):
            self.assertTrue(sync("bank"))
            job = BankJob.objects.create(
                case=self.c,
                scope=self.c.scope,
                actor=self.clerk.username,
                started=timezone.now(),
            )
            self.assertTrue(sync("bank"))
            send.assert_not_called()
            self.assertTrue(BankJob.objects.filter(pk=job.pk).exists())
