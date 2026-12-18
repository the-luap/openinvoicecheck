"""Run against an ephemeral Django test database, with a locally installed axe-core."""

import os
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright


class Browser(LiveServerTestCase):
    maxDiff = None

    def setUp(self):
        call_command("setup_oic")
        api = sync_playwright().start()
        self.addCleanup(api.stop)
        chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        browser = api.chromium.launch(
            executable_path=str(chrome) if chrome.exists() else None
        )
        self.addCleanup(browser.close)
        self.page = browser.new_page(locale="en-GB", base_url=self.live_server_url)
        self.page.set_default_timeout(6000)
        self.page.add_init_script(
            path=os.getenv(
                "OIC_AXE", settings.BASE / "data/qa/node_modules/axe-core/axe.min.js"
            )
        )
        self.issues = []

    def audit(self):
        page = self.page
        page.wait_for_load_state("load")
        self.assertTrue(
            page.evaluate(
                "Boolean(document.querySelector('link[rel=stylesheet]').sheet)"
            )
        )
        for label, width, height in page.locator("header nav a").evaluate_all(
            """links => links.map(link => {
                const {width, height} = link.getBoundingClientRect();
                return [link.textContent, width, height];
            })"""
        ):
            self.assertGreaterEqual(
                min(width, height), 44, f"{label}: {width} x {height}"
            )
        self.assertEqual(page.locator("main h1").first.is_visible(), True)
        path = page.url.split(self.live_server_url)[1]
        issues = page.evaluate(
            """async () => (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})).violations.map(v=>[v.id,v.nodes.slice(0,3).map(n=>n.target)])"""
        )
        if issues:
            self.issues.append((path, issues))
        if page.evaluate("document.documentElement.scrollWidth>window.innerWidth"):
            self.issues.append((path, "overflow"))

    def role(self, role):
        p = self.page
        if p.locator(".exit").count():
            p.locator(".exit").click()
        p.get_by_role("button", name=role).click()
        self.audit()

    def capture(self, name):
        if os.getenv("OIC_SCREENSHOTS") == "1":
            self.page.mouse.move(0, 0)
            self.page.screenshot(
                path=settings.BASE / f"docs/screenshots/{name}.png", full_page=True
            )

    def test_language_switch(self):
        p = self.page
        p.goto("/login/")
        for language in ("de", "en"):
            p.locator(f"button[name=language][value={language}]").click()
            self.assertEqual(p.locator("html").get_attribute("lang"), language)
            self.audit()
            if language == "de":
                p.locator('[name=role][value="Accounts Payable"]').click()
                self.audit()
                p.locator("a", has_text="RE-1042").click()
                self.audit()
                p.goto("/help/?q=F04")
                self.audit()
            else:
                self.assertTrue(p.url.endswith("/help/?q=F04"))
                self.assertIn("Callback", p.locator("main").inner_text())
        self.assertEqual(self.issues, [])

    def test_workflow_and_keyboard(self):
        p = self.page
        p.set_viewport_size(dict(width=1360, height=800))
        p.goto("/")
        self.audit()
        p.keyboard.press("Tab")
        self.assertTrue(p.locator(".skip").evaluate("el=>el===document.activeElement"))
        p.keyboard.press("Enter")
        self.assertTrue(p.url.endswith("#main"))
        self.role("Accounts Payable")
        self.capture("cases")
        p.locator("a", has_text="RE-1042").click()
        self.audit()
        self.capture("review")
        url = p.url.split("?")[0]
        p.goto(url + "callback/")
        self.capture("callback")
        self.audit()
        for key, v in dict(
            source="EK-51",
            position="Accounts Payable",
            iban="DE89370400440532013000",
            amount="3280,00",
            number="RE-1042",
            payee="North Mill Paper KG",
        ).items():
            p.locator(f'input[name="{key}"]').fill(v)
        p.get_by_role("button", name="Compare details").click()
        self.assertIn("Second review", p.locator("main").inner_text())
        self.role("Reviewer")
        p.goto(url + "review/")
        self.audit()
        payment_id = "OIC-" + url.split("/")[-2]
        for key, v in dict(
            source="Test-Portal",
            iban="DE89370400440532013000",
            amount="3280,00",
            reference="RE-1042",
            payment_id=payment_id,
            payee="North Mill Paper KG",
        ).items():
            p.locator(f'input[name="{key}"]').fill(v)
        p.locator("select").select_option("same")
        p.get_by_role("button", name="Record second review").click()
        self.assertIn("Second review recorded", p.locator("main").inner_text())
        self.audit()
        self.assertEqual(self.issues, [])

    def test_case_filters_and_return(self):
        p = self.page
        p.goto("/")
        self.role("Accounts Payable")
        p.locator('.cases a[href*="sort=name"]').click()
        p.locator('.cases a[href*="sort=-name"]').click()
        self.assertIn("RE-1043", p.locator(".cases tbody tr").first.inner_text())
        p.locator(".filters .CLARIFY").click()
        self.assertEqual(p.locator(".cases tbody tr").count(), 1)
        self.assertEqual(
            p.locator("th[aria-sort]").get_attribute("aria-sort"), "descending"
        )
        original = p.url
        p.locator(".cases tbody a").click()
        self.assertEqual(p.locator('a[href$="/callback/"]').count(), 1)
        p.locator(".back").click()
        self.assertEqual(p.url, original)
        p.locator(".search input[type=search]").fill("no-such-order")
        p.locator(".search button").first.click()
        p.locator(".empty button").click()
        self.assertEqual(p.locator(".cases tbody tr").count(), 3)
        self.assertEqual(p.locator(".search input[type=search]").input_value(), "")

    def test_german_compact_layout(self):
        p = self.page
        p.set_viewport_size(dict(width=320, height=760))
        p.goto("/login/")
        p.locator("[name=language][value=de]").click()
        self.audit()
        p.locator('[name=role][value="Accounts Payable"]').click()
        self.audit()
        p.locator("a", has_text="RE-1042").click()
        self.audit()
        p.locator('a[href$="/callback/"]').click()
        self.assertNotIn("DE89370400440532013000", p.content())
        self.audit()
        for path in ("/help/", "/help/?q=F04", "/inbox/", "/pilot/", "/suppliers/"):
            p.goto(path)
            self.audit()
        p.locator(".exit").click()
        p.locator('[name=role][value="Operations"]').click()
        self.audit()
        self.assertEqual(self.issues, [])

    def test_mobile(self):
        p = self.page
        p.set_viewport_size(dict(width=360, height=800))
        p.goto("/")
        self.audit()
        self.role("Accounts Payable")
        p.locator("a", has_text="RE-1042").click()
        self.audit()
        for path in (
            "/inbox/",
            "/help/",
            "/help/?doc=connections",
            "/suppliers/",
            "/pilot/",
        ):
            response = p.goto(path)
            self.assertTrue(response.ok, path)
            self.audit()
        self.role("Operations")
        self.assertEqual(self.issues, [])
