"""Exercise the built directory offline when Playwright and Chromium are available."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build, directory, directory_downloads

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Install Playwright and Chromium for the directory browser tests")
class DirectoryBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        executable = shutil.which("google-chrome") or shutil.which("chromium")
        cls.browser = pw.chromium.launch(executable_path=executable)
        cls.addClassCleanup(cls.browser.close)
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree(build.ROOT / "site", root / "site")
        base = dict(category="Quests", status="verified", flavor="WoW Forever", version="1.0",
                    fileId=123, checkedOn="2026-12-10", description="Find quests.")
        projects = [
            dict(base, name="Map " + "A" * 74, projectId=10, slug="map", folder="Map"),
            dict(base, name="Notes", projectId=11, slug="notes", folder="Notes", category="Interface",
                 additionalChecks=[dict(flavors=["Retail"], version="2.0", checkedOn="2026-12-11", fileId=456)]),
            dict(base, name="Old", projectId=12, slug="old", folder="Old", status="archived"),
        ]
        snapshot = {"checkedOn": "2026-12-12", "projects": {"10": 999, "11": 12345}}
        with (
            patch.object(build, "ROOT", root),
            patch.object(directory, "load", return_value=projects),
            patch.object(directory_downloads, "read_snapshot", return_value=snapshot),
        ):
            build.build_site()
        cls.url = "http://localhost/addons/"
        cls.html = (root / "dist/pages/addons/index.html").read_bytes()

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.route(self.url, lambda route: route.fulfill(content_type="text/html", body=self.html))
        self.page.goto(self.url)

    def test_sort_switch_preserves_filters_and_reset_keeps_selected_order(self):
        page = self.page
        downloads = page.locator("[data-sort=downloads]")
        name = page.locator("[data-sort=name]")

        def visible_ids():
            return page.locator("article:visible").evaluate_all("cards => cards.map(card => card.id)")

        self.assertEqual(downloads.get_attribute("aria-pressed"), "true")
        self.assertEqual(visible_ids(), ["addon-11", "addon-10"])
        page.fill("#query", "notes")
        page.select_option("#client", label="Retail")
        name.click()
        self.assertEqual(name.get_attribute("aria-pressed"), "true")
        self.assertEqual(downloads.get_attribute("aria-pressed"), "false")
        self.assertEqual(visible_ids(), ["addon-11"])
        self.assertEqual(page.input_value("#query"), "notes")
        self.assertIn("Verified since 2.0", page.inner_text("#addon-11 .status"))
        self.assertIn("12,345", page.inner_text("#addon-11 .download-count"))
        page.click("#reset")
        self.assertEqual(visible_ids(), ["addon-10", "addon-11"])
        downloads.click()
        self.assertEqual(visible_ids(), ["addon-11", "addon-10"])
        page.click("#addon-11 summary")
        self.assertEqual(page.inner_text("#integration h3"), "Notes")

    def test_clients_combine_with_search_category_status_and_reset(self):
        page = self.page
        client = page.get_by_label("WoW client", exact=True)
        self.assertEqual(client.count(), 1)
        visible = page.locator("article:visible")
        self.assertEqual(visible.count(), 2)
        client.select_option(label="Retail")
        self.assertEqual(visible.get_attribute("id"), "addon-11")
        self.assertEqual(page.locator("#count").inner_text(), "1 result")
        page.locator("#query").fill("map")
        self.assertTrue(page.locator("#empty").is_visible())
        page.locator("#query").fill("")
        page.locator("#category").select_option(label="Quests")
        self.assertEqual(visible.count(), 0)
        page.locator("#category").select_option("")
        client.select_option(label="Mists of Pandaria Classic")
        self.assertEqual(page.locator("#count").inner_text(), "0 results")
        page.locator("#reset").click()
        self.assertEqual(client.input_value(), "")
        self.assertEqual(visible.count(), 2)
        page.locator("#state").select_option("archived")
        client.select_option(label="WoW Forever")
        self.assertEqual(visible.get_attribute("id"), "addon-12")
        self.assertEqual(visible.locator(".download").count(), 0)

    def test_selected_client_shows_its_own_first_verified_version(self):
        page = self.page
        card = page.locator("#addon-11 .status")
        self.assertIn("Verified since 1.0", card.inner_text())
        page.select_option("#client", label="Retail")
        self.assertIn("Verified since 2.0", card.inner_text())
        page.locator("#reset").click()
        self.assertIn("Verified since 1.0", card.inner_text())
        page.select_option("#state", "archived")
        page.select_option("#client", label="WoW Forever")
        self.assertIn("Archived", page.locator("#addon-12 .status").inner_text())

    def test_reopening_the_same_badge_after_filtering_it_out(self):
        page = self.page
        page.goto(self.url + "#addon-10")
        page.select_option("#client", label="Retail")
        self.assertTrue(page.locator("#addon-10").is_hidden())
        page.goto(self.url + "#addon-10")
        self.assertTrue(page.locator("#addon-10 .reader").is_visible())

    def test_old_badge_still_opens_archived_card_after_reset_without_downloads(self):
        page = self.page
        url = self.url + "#addon-12"
        card = page.locator("#addon-12")
        page.goto(url)
        self.assertTrue(card.is_visible())
        page.locator("#reset").click()
        self.assertTrue(card.is_hidden())
        page.goto(url)
        self.assertTrue(card.is_visible())
        self.assertEqual(card.locator(".reader, .download").count(), 0)

    def test_badge_works_without_javascript(self):
        page = self.browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 568})
        self.addCleanup(page.close)
        page.route("http://localhost/**", lambda route: route.fulfill(content_type="text/html", body=self.html))
        page.goto(self.url + "#addon-11")
        self.assertEqual(page.locator("article").first.get_attribute("id"), "addon-11")
        self.assertIn("12,345", page.inner_text("#addon-11 .download-count"))
        self.assertTrue(page.locator("#addon-11 .install").is_visible())
        self.assertTrue(page.locator("#addon-11 .download").is_visible())
        self.assertFalse(page.locator("#addon-10 .install").is_visible())

    def test_badges_reveal_the_install_action_even_after_conflicting_filters(self):
        for width, height in ((1280, 800), (320, 568)):
            with self.subTest(width=width):
                page = self.page
                page.set_viewport_size(dict(width=width, height=height))
                page.goto(self.url + "#addon-11")
                page.click("[data-sort=name]")
                install = page.get_by_role("link", name="Install Addon Gazette", exact=True)
                self.assertEqual(page.locator("article").get_by_role(
                    "link", name="Install Addon Gazette", exact=True).count(), 1)
                page.get_by_label("WoW client", exact=True).select_option(label="Retail")
                page.locator("#query").fill("notes")
                page.evaluate("location.hash = 'addon-10'")
                target = page.locator("#addon-10")
                target.wait_for(state="visible", timeout=2000)
                action = target.locator(install)
                self.assertEqual(action.get_attribute("href"), "https://www.curseforge.com/wow/addons/addon-gazette")
                box = action.bounding_box()
                self.assertGreaterEqual(box["y"], 0)
                self.assertLessEqual(box["y"] + box["height"], height)
                action.focus()
                page.keyboard.press("Tab")
                download = target.get_by_role("link", name="Download Map " + "A" * 74 + " on CurseForge")
                self.assertEqual(page.locator(":focus").get_attribute("href"),
                                 "https://www.curseforge.com/wow/addons/map/download/")
                self.assertEqual(download.inner_text(), "")
                self.assertTrue(download.locator("svg").is_visible())
                self.assertEqual(download.get_attribute("title"), download.get_attribute("aria-label"))
                self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
