"""Load settings with temporary keys and an isolated environment, leaving Django intact."""

import json
import os
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase, override_settings

from oic.models import Case, System


def load_config(name):
    spec = spec_from_file_location(
        "oic._test_" + name, settings.BASE / "oic" / (name + ".py")
    )
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Profiles(SimpleTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {
            "OIC_DATA": tmp.name,
            "OIC_PROFILE": "pilot",
            "OIC_HOST": "oic.example",
            "OIC_BUYER": "Test",
            "OIDC_ISSUER": "https://id.example/",
            "OIDC_ID": "test",
            "PGHOST": "db",
            "PGPASSWORD": "test",
            "OIC_ISOLATED": "1",
        }
        for k, value in {
            "OIC_SECRET": "s" * 64,
            "OIC_KEY": Fernet.generate_key().decode(),
            "OIDC_SECRET": "client-test",
        }.items():
            file = self.root / (k + ".secret")
            file.write_text(value + "\n")
            self.env[k + "_FILE"] = str(file)

    def profile(self, env):
        with patch.dict(os.environ, env, clear=True):
            return load_config("settings")

    def test_demo_generates_and_reuses_private_files(self):
        env = {"OIC_DATA": str(self.root)}
        demo = self.profile(env)
        self.assertTrue(demo.DEMO)
        self.assertEqual(demo.DATABASES["default"]["NAME"], self.root / "demo.sqlite3")
        again = self.profile(env)
        self.assertEqual(demo.SECRET_KEY, again.SECRET_KEY)
        self.assertEqual(again.CIPHER.decrypt(demo.CIPHER.encrypt(b"test")), b"test")
        for name in ("OIC_KEY", "OIC_SECRET"):
            self.assertEqual((self.root / name).stat().st_mode & 0o777, 0o600)

    def test_existing_demo_buyer_and_password_file(self):
        from oic.legacy import ORIGINAL

        file = self.root / "database"
        file.write_text("sample-value\n")
        config = self.profile(
            {
                "OIC_DATA": str(self.root),
                "OIC_LEGACY_DEMO": "1",
                "PGHOST": "db",
                "OIC_DB_PASSWORD_FILE": str(file),
            }
        )
        self.assertEqual(config.BUYER, ORIGINAL["Example Procurement GmbH"])
        self.assertEqual(config.DATABASES["default"]["PASSWORD"], "sample-value")

    def test_demo_never_enables_pilot_connections(self):
        config = self.root / "connections.json"
        config.write_text('{"bank":{"key":"dummy"}}')
        self.assertEqual(
            self.profile(
                {"OIC_DATA": str(self.root), "OIC_CONNECTIONS_FILE": str(config)}
            ).CONNECTIONS,
            {},
        )

    def test_unknown_profile(self):
        with self.assertRaises(ImproperlyConfigured):
            self.profile(dict(self.env, OIC_PROFILE="other"))

    def test_pilot_rejects_missing_secrets(self):
        for name in ("OIC_SECRET_FILE", "OIC_KEY_FILE", "OIDC_SECRET_FILE"):
            with (
                self.subTest(secret=name),
                self.assertRaisesMessage(ImproperlyConfigured, name),
            ):
                self.profile({k: v for k, v in self.env.items() if k != name})

    def test_pilot_requires_parser_https_database_and_buyer(self):
        for name, value in (
            ("OIDC_ISSUER", "http://id.example"),
            ("OIC_ISOLATED", "0"),
            ("PGHOST", ""),
            ("OIC_BUYER", " "),
            ("OIDC_ID", ""),
        ):
            with self.subTest(name=name), self.assertRaises(ImproperlyConfigured):
                self.profile(dict(self.env, **{name: value}))

    def test_pilot_tls_cookie_and_identity_settings(self):
        pilot = self.profile(self.env)
        self.assertFalse(pilot.DEMO)
        self.assertTrue(pilot.SECURE_SSL_REDIRECT)
        self.assertTrue(pilot.SESSION_COOKIE_SECURE)
        self.assertTrue(pilot.CSRF_COOKIE_SECURE)
        self.assertEqual(pilot.OIDC_ISSUER, "https://id.example")
        self.assertEqual(pilot.OIDC_SECRET, "client-test")
        self.assertEqual(pilot.DATABASES["default"]["HOST"], "db")
        self.assertNotIn("*", pilot.ALLOWED_HOSTS)

    @override_settings(DEMO=False)
    def test_pilot_routes_do_not_include_demo_login(self):
        from oic import access, views

        routes = {
            str(url.pattern): url.callback for url in load_config("urls").urlpatterns
        }
        self.assertIs(routes["login/"], access.oidc)
        self.assertIs(routes["oidc/callback/"], access.oidc)
        self.assertNotIn(views.demo_login, routes.values())

    def test_itp_configuration_and_bad_key(self):
        file = self.root / "connections.json"
        env = dict(self.env, OIC_CONNECTIONS_FILE=str(file))
        config = {
            "itp": {
                "key": "ab" * 32,
                "buyer": "buyer",
                "verifier": "https://node.example/itp",
                "sellers": {"pid": {"name": "Test", "key": "cd" * 32}},
            }
        }
        file.write_text(json.dumps(config))
        self.assertEqual(self.profile(env).CONNECTIONS, config)
        for obj in (config["itp"], config["itp"]["sellers"]["pid"]):
            with patch.dict(obj, key="bad"):
                file.write_text(json.dumps(config))
                with self.assertRaisesMessage(
                    ImproperlyConfigured, "connection configuration"
                ):
                    self.profile(env)

    def test_invalid_connection_file_redacts_contents(self):
        file = self.root / "broken.json"
        file.write_text('{"bank":{"key":"secret-marker"}')
        with self.assertRaises(ImproperlyConfigured) as error:
            self.profile(dict(self.env, OIC_CONNECTIONS_FILE=str(file)))
        self.assertNotIn("secret-marker", str(error.exception))


class Installation(TestCase):
    @override_settings(DEMO=False, PROFILE="pilot", BUYER="Test")
    def test_repeated_pilot_setup_never_creates_demo_accounts(self):
        call_command("setup_oic")
        call_command("setup_oic")
        self.assertEqual(System.objects.get().profile, "pilot")
        self.assertFalse(Case.objects.exists())
        self.assertFalse(User.objects.exists())

    def test_refuse_to_reassign_existing_installation(self):
        System.objects.create(pk=1, profile=settings.PROFILE, buyer="Other")
        with self.assertRaises(CommandError):
            call_command("setup_oic")
        self.assertEqual(System.objects.get().buyer, "Other")
