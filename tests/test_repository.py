"""Repository checks that run outside the application image."""

import re
import secrets
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]


class Documentation(TestCase):
    def test_repository_links_and_readme(self):
        root = ROOT
        readme = (root / "README.md").read_text()
        self.assertNotRegex(readme, r"localhost|127[.]0[.]0[.]1|:8845")
        self.assertIn("```mermaid", readme)
        self.assertIn("built with AI assistance", readme)
        for screenshot in ("cases", "review", "callback"):
            self.assertIn(f"docs/screenshots/{screenshot}.png", readme)
        for folder in ("docs", "oic/locale/de/docs", "assets/brand"):
            for path in (root / folder).rglob("*.md"):
                self.check_links(path)
        self.check_links(root / "README.md")

    def check_links(self, path):
        for link in re.findall(
            r'(?:\]\(|(?:href|src|srcset)=")([^")]+)', path.read_text()
        ):
            if not link.startswith(("#", "https:", "http:")):
                self.assertTrue(
                    (path.parent / link.split("#")[0]).exists(), (path, link)
                )


class DatabaseSecret(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "private").mkdir()
        self.env = self.root / "private/demo.env"
        self.secret = self.root / "private/demo-db/password"

    def prepare(self):
        return subprocess.run(
            [ROOT / "ops/database-secret", "demo"],
            cwd=self.root,
            capture_output=True,
        )

    def test_missing_legacy_secret_stops_upgrade(self):
        self.env.write_text("OIC_LEGACY_DEMO=1\n")
        self.assertNotEqual(self.prepare().returncode, 0)
        self.assertFalse(self.secret.exists())

    def test_create_once(self):
        self.assertNotEqual(self.prepare().returncode, 0)
        self.env.touch()
        self.assertEqual(self.prepare().returncode, 0)
        password = self.secret.read_bytes()
        self.assertGreater(len(password), 32)
        self.assertEqual(self.secret.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.prepare().returncode, 0)
        self.assertEqual(password, self.secret.read_bytes())

    def test_legacy_upgrade_and_conflict(self):
        password = secrets.token_hex(32)
        self.env.write_text(f"OIC_PORT=8888\nOIC_DB_PASSWORD={password}\n")
        self.assertEqual(self.prepare().returncode, 0)
        self.assertEqual(self.env.read_text(), "OIC_PORT=8888\nOIC_LEGACY_DEMO=1\n")
        self.assertEqual(self.secret.read_text().strip(), password)
        for value in (secrets.token_hex(32), "custom-value"):
            config = f"OIC_DB_PASSWORD={value}\n"
            self.env.write_text(config)
            result = self.prepare()
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(value.encode(), result.stderr + result.stdout)
            self.assertEqual(self.env.read_text(), config)
            self.assertEqual(self.secret.read_text().strip(), password)
