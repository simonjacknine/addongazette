"""Public privacy surfaces, data exports and browser storage boundaries."""

import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import yaml

from tools import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


ROOT = build.ROOT
BASE = "https://simonjacknine.github.io/addongazette/"
MARKER = "Unpublished-privacy-test-9365"


class PrivacyNotice(unittest.TestCase):
    def test_notice_ships_with_pages_and_private_contact_is_discoverable(self):
        notice = (ROOT / "site/privacy.html").read_text()
        self.assertIn('id="contact"', notice)
        self.assertIn('href="https://github.com/simonjacknine"', notice)
        self.assertNotIn("<script", notice)
        for file in ("site/index.html", "site/addons/index.html", "README.md",
                     ".github/ISSUE_TEMPLATE/directory.yml", "docs/DIRECTORY.md"):
            self.assertIn("privacy.html", (ROOT / file).read_text(), file)
        workflow = (ROOT / ".github/workflows/providers.yml").read_text()
        self.assertIn("website/privacy.html", workflow)
        self.assertRegex(workflow, r"git add .+ privacy\.html")
        steps = yaml.safe_load(workflow)["jobs"]["verify"]["steps"]
        artifacts = {s["with"]["name"]: s["with"].get("retention-days")
                     for s in steps if s.get("uses", "").startswith("actions/upload-artifact@")}
        self.assertEqual(artifacts["verified-draft"], 1)
        self.assertEqual(artifacts["website"], 2)

    def test_game_package_does_not_send_player_records(self):
        sources = list((ROOT / "AddonGazette").rglob("*.lua"))
        self.assertTrue(sources)
        for source in sources:
            self.assertNotRegex(source.read_text(), r"\b(?:SendAddonMessage(?:Logged)?|SendChatMessage|"
                                r"BNSend\w+|C_ChatInfo|UnitFullName|GetAccountExpansionLevel)\b", source.name)


@unittest.skipUnless(sync_playwright, "Requires Chromium and Playwright")
class PrivateBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runner = sync_playwright().start()
        cls.addClassCleanup(runner.stop)
        cls.browser = runner.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
        cls.addClassCleanup(cls.browser.close)
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree(ROOT / "site", root / "site")
        with patch.object(build, "ROOT", root):
            build.build_site()
        cls.pages = root / "dist/pages"
        assert (cls.pages / "privacy.html").read_bytes() == (ROOT / "site/privacy.html").read_bytes()

    def setUp(self):
        context = self.browser.new_context(reduced_motion="reduce")
        self.addCleanup(context.close)
        context.set_default_timeout(5000)
        self.page = context.new_page()
        self.issues = []
        self.addCleanup(self.assertEqual, self.issues, [])
        self.page.on("pageerror", lambda error: self.issues.append(str(error)))

        def serve(route):
            request = route.request
            url = request.url
            local = url.removeprefix(BASE)
            if request.method == "GET" and url.startswith(BASE):
                if local in ("", "addons/", "privacy.html"):
                    return route.fulfill(path=self.pages / (local + "index.html" if local != "privacy.html" else local))
                if local.startswith("addons/images/") and (self.pages / local).is_file():
                    return route.fulfill(path=self.pages / local)
            self.issues.append("Unexpected request from " + request.resource_type)
            route.abort()

        context.route("**/*", serve)

    def test_theme_requires_a_choice_and_withdrawal_survives_other_tabs(self):
        page = self.page
        page.goto(BASE)
        page.evaluate("localStorage.setItem('addongazette.studio.theme','light')")
        page.reload()
        self.assertEqual(page.get_attribute("html", "data-theme"), "dark")
        page.click("#themeSwitch")
        self.assertEqual(page.evaluate("Object.keys(localStorage)"), ["addongazette.studio.theme"])
        page.click("#tools")
        page.check("#rememberTheme")
        self.assertEqual(page.evaluate("({...localStorage})"), {"addongazette.rememberedTheme": "light"})
        other = page.context.new_page()
        other.goto(BASE + "addons/")
        self.assertEqual(other.get_attribute("html", "data-theme"), "light")
        # Directory text inputs expand to fill a row. Keep this checkbox beside its label.
        checkbox = other.locator("#rememberTheme").bounding_box()
        self.assertLessEqual(max(checkbox["height"], checkbox["width"]), 24)
        other.click("#forgetTheme")
        page.wait_for_function("!document.getElementById('rememberTheme').checked")
        page.keyboard.press("Escape")
        page.click("#themeSwitch")
        other.reload()
        self.assertEqual(other.get_attribute("html", "data-theme"), "dark")
        other.check("#rememberTheme")
        other.uncheck("#rememberTheme")
        self.assertEqual(page.evaluate("localStorage.length"), 0)
        # No storage event is sent in the tab where data was cleared.
        other.check("#rememberTheme")
        other.evaluate("localStorage.clear()")
        other.click("#themeSwitch")
        self.assertEqual(other.evaluate("localStorage.length"), 0)
        self.assertFalse(other.is_checked("#rememberTheme"))

    def test_storage_blocked_and_mobile_contact(self):
        page = self.page
        page.add_init_script("""Object.defineProperty(window, 'localStorage', {
            get() { throw new Error('Storage disabled') }
        })""")
        page.set_viewport_size({"width": 320, "height": 640})
        page.goto(BASE)
        page.click("#themeSwitch")
        page.click("#tools")
        page.click("#rememberTheme")
        self.assertFalse(page.is_checked("#rememberTheme"))
        self.assertIn("browser settings", page.inner_text("#themeStatus"))
        self.assertEqual(page.get_attribute("html", "data-theme"), "light")
        page.goto(BASE + "privacy.html#contact")
        self.assertTrue(page.locator("#contact").is_visible())
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_import_export_zip_and_directory_search_stay_local(self):
        page = self.page
        page.goto(BASE + "#import")
        md = f"## [Unreleased]\n- {MARKER}\n\n## 1.2.3\n### Added\n- Published text\n"
        page.set_input_files("#markdownFile", dict(name="notes.md", mimeType="text/markdown", buffer=md.encode()))
        page.click("#importApply")
        page.locator("#draftWarning").wait_for()
        for button in ("save", "exportLog", "download"):
            with page.expect_download() as save:
                page.click("#" + button)
            text = save.value.path().read_text()
            self.assertIn("Published text", text)
            self.assertEqual(MARKER in text, button != "download")
            if button == "save":
                self.assertEqual(json.loads(text)["source"], md)
        self.assertTrue(page.locator("#projectWarning").is_visible())
        page.click('#install a[href="#check"]')
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "Test.zip"
            with ZipFile(package, "w") as archive:
                archive.writestr("Atlas/Atlas.toc", "## Version: 1.2.3\nGazetteProvider.lua\n")
                archive.writestr("Atlas/GazetteProvider.lua", MARKER)
            page.set_input_files("#checkFile", package)
            page.locator("#findings article").first.wait_for()
        self.assertEqual(page.evaluate("localStorage.length + sessionStorage.length"), 0)
        page.goto(BASE + "addons/")
        page.fill("#query", MARKER)
        page.click("[data-sort=name]")
        self.assertNotIn(MARKER, page.url)
        self.assertEqual(page.evaluate("localStorage.length + sessionStorage.length"), 0)
        self.assertEqual(page.context.cookies(), [])
        self.assertEqual(page.evaluate("indexedDB.databases()"), [])
