"""Exercise browser negotiation, translated guidance and stable internal values."""

import json
import re
from gettext import GNUTranslations

from django.conf import settings
from django.test import Client, SimpleTestCase
from django.utils.translation import gettext, override

from oic.catalog import ACTIONS, BANK, COMPARE, JOURNAL, LABELS, REASONS, ROUTES
from oic.legacy import ORIGINAL
from oic.templatetags.labels import ui
from oic.views import article

from .base import Setup


class Language(Setup):
    def test_browser_and_cookie(self):
        page = self.client.get("/login/", HTTP_ACCEPT_LANGUAGE="de-DE,de;q=0.9")
        self.assertContains(page, 'lang="de"')
        self.assertContains(page, ORIGINAL["Accounts Payable"])
        self.assertContains(page, 'value="Accounts Payable"')
        self.client.post("/login/", {"role": "Accounts Payable"})
        response = self.client.post(
            "/language/", {"language": "de", "next": "/help/?q=F04"}
        )
        self.assertRedirects(response, "/help/?q=F04")
        self.assertContains(
            self.client.get("/help/?q=F04"), article_in("de", "F04"), html=True
        )
        self.assertContains(self.client.get("/"), ORIGINAL["Accounts Payable"])
        self.client.post("/language/", {"language": "en", "next": "/"})
        self.assertContains(
            self.client.get("/help/?q=F04", HTTP_ACCEPT_LANGUAGE="de"), "Callback"
        )
        self.assertContains(self.client.get("/"), "Accounts Payable")

    def test_fallback_and_redirect_safety(self):
        self.assertContains(
            self.client.get("/login/", HTTP_ACCEPT_LANGUAGE="es"), '<html lang="en">'
        )
        self.assertEqual(
            Client(enforce_csrf_checks=True)
            .post("/language/", {"language": "de"})
            .status_code,
            403,
        )
        response = self.client.post(
            "/language/", {"language": "de", "next": "https://example.invalid/"}
        )
        self.assertEqual(response.url, "/")

    def test_legacy_demo_identity(self):
        self.clerk.username = ORIGINAL["Accounts Payable"]
        self.clerk.save()
        self.assertRedirects(
            self.client.post("/login/", {"role": "Accounts Payable"}), "/"
        )
        self.assertEqual(self.client.session["_auth_user_id"], str(self.clerk.pk))

    def test_all_guides_and_errors(self):
        for letter in "FB":
            for number in range(1, 11):
                code = f"{letter}{number:02}"
                en, de = (article_in(lang, code) for lang in ("en", "de"))
                self.assertTrue(en and de, code)
                self.assertNotEqual(en, de)
        with override("de"):
            for message in (
                "Row 2 · Field order is missing or invalid.",
                "3 orders updated.",
                "5 journal entries reconciled.",
                "B01 recorded. This note does not replace a technical test.",
            ):
                self.assertNotEqual(message, ui(message))
            self.assertEqual(ui(""), "")
            self.assertEqual(ui("first"), gettext("First account"))


def article_in(language, code):
    with override(language):
        return article(code)


class Catalog(SimpleTestCase):
    def test_compiled_messages(self):
        source = settings.BASE / "oic/locale/de/LC_MESSAGES/django.po"
        with source.with_suffix(".mo").open("rb") as stream:
            compiled = GNUTranslations(stream)
        entries = {
            json.loads(k): json.loads(v)
            for k, v in re.findall(
                r"^msgid (.+)\nmsgstr (.+)", source.read_text(), re.M
            )
            if k != '""'
        }
        for key, translation in entries.items():
            self.assertTrue(translation, key)
            self.assertEqual(compiled.gettext(key), translation)
        labels = [
            *BANK.values(),
            *COMPARE.values(),
            *JOURNAL.values(),
            *LABELS.values(),
            *ROUTES.values(),
        ]
        labels.extend(label for label, _ in REASONS.values())
        for title, _, description in ACTIONS.values():
            labels.extend((title, description))
        for path in (settings.BASE / "oic/templates").glob("*.html"):
            labels.extend(
                re.findall(r"""{% translate ["'](.+?)["'] %}""", path.read_text())
            )
        self.assertFalse(
            set(labels) - entries.keys(), sorted(set(labels) - entries.keys())
        )
