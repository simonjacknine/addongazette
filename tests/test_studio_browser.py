"""Exercise the published Studio HTML with no access to the network or system clipboard."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from tools import build, directory

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Install Playwright and Chromium for the Studio browser tests")
class StudioBrowser(unittest.TestCase):
    url = "http://localhost/addongazette/"
    png_base = "https://raw.githubusercontent.com/simonjacknine/addongazette/main/site/badges/"

    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        executable = shutil.which("google-chrome") or shutil.which("chromium")
        cls.browser = pw.chromium.launch(executable_path=executable)
        cls.addClassCleanup(cls.browser.close)
        base = dict(category="Quests", flavor="Retail", version="1.2.0", fileId=123,
                    checkedOn="2026-12-10", description="Find quests.")
        projects = [
            dict(base, status="verified", name="Quest Atlas", projectId=11, slug="atlas", folder="QuestAtlas",
                 additionalChecks=[dict(flavors=["WoW Forever"], version="1.1.3", checkedOn="2026-12-11", fileId=456)]),
            dict(base, status="archived", name="Old", projectId=12, slug="old", folder="Old"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(build.ROOT / "site", root / "site")
            with patch.object(build, "ROOT", root), patch.object(directory, "load", return_value=projects):
                build.build_site()
            cls.html = (root / "dist/pages/index.html").read_bytes()

    def setUp(self):
        issues = []
        self.addCleanup(self.assertEqual, issues, [])
        self.page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.page.on("pageerror", lambda error: issues.append(str(error)))
        self.page.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true})")

        def serve(route):
            if route.request.is_navigation_request() and route.request.url.split("?")[0] == self.url:
                route.fulfill(content_type="text/html", body=self.html)
            else:
                issues.append(route.request.url)
                route.abort()

        self.page.route("**/*", serve)

    def test_only_the_workspace_scrolls_and_each_step_starts_at_the_top(self):
        page = self.page
        page.goto(self.url)
        page.evaluate("document.fonts.ready")
        main = page.locator("main")
        for width, height in ((1280, 480), (360, 568)):
            page.set_viewport_size(dict(width=width, height=height))
            for path in ("start", "write", "workflow", "check", "publish"):
                with self.subTest(width=width, path=path):
                    if path == "start":
                        page.click("#home")
                    else:
                        page.click(f'#trail a[href="#{path}"]')
                    page.locator("#" + path).wait_for()
                    self.assertEqual(main.evaluate("m => m.scrollTop"), 0)
                    header = page.locator("header").bounding_box()
                    workspace = main.bounding_box()
                    steps = page.locator("#trail").bounding_box()
                    self.assertIsNotNone(steps)
                    self.assertEqual(header["y"], 0)
                    self.assertEqual(header["height"], workspace["y"])
                    self.assertAlmostEqual(workspace["y"] + workspace["height"], steps["y"], delta=1)
                    self.assertAlmostEqual(steps["y"] + steps["height"], height, delta=1)
                    self.assertEqual(page.evaluate("document.scrollingElement.scrollHeight"), height)
                    main.evaluate("m => m.scrollTop = m.scrollHeight")
                    self.assertGreater(main.evaluate("m => m.scrollTop"), 0)
                    self.assertEqual(page.locator("header").bounding_box(), header)
                    self.assertEqual(page.locator("#trail").bounding_box(), steps)
                    view = page.locator("#" + path).bounding_box()
                    self.assertLessEqual(view["y"] + view["height"], steps["y"] + 1)

    def test_enter_sample_then_resume_draft_after_switching_tools(self):
        page = self.page
        page.set_viewport_size({"width": 360, "height": 780})
        page.goto(self.url + "#start")
        for path in ("existing", "bigwigs", "workflow", "import", "write"):
            self.assertTrue(page.locator(f'#start a[href="#{path}"]').is_visible())
        page.click("#example")
        page.fill("#note0", "Show the nearest flight path.")
        page.click("#home")
        page.click('#start a[href="#import"]')
        page.locator("#import").wait_for()
        for path in ("workflow", "check", "publish", "write"):
            with self.subTest(path=path):
                page.click(f'#trail a[href="#{path}"]')
                page.locator("#" + path).wait_for()
                self.assertEqual(page.locator(".view:visible").count(), 1)
                self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.assertEqual(page.input_value("#note0"), "Show the nearest flight path.")

    def download_workflow(self, filename):
        with self.page.expect_download() as download:
            self.page.click("#workflowSave")
        file = download.value
        self.assertEqual(file.suggested_filename, filename)
        text = file.path().read_text()
        self.assertEqual(text, self.page.text_content("#yaml"))
        workflow = yaml.load(text, Loader=yaml.BaseLoader)
        self.assertEqual(workflow["permissions"]["contents"], "read")
        steps = workflow["jobs"]["package"]["steps"]
        actions = [step for step in steps if step.get("uses", "").startswith("simonjacknine/addongazette@")]
        self.assertEqual([step["with"]["mode"] for step in actions], ["generate", "verify-zip", "release-notes"])
        for step in actions:
            self.assertEqual(step["uses"], "simonjacknine/addongazette@stable")
        return [step["with"] for step in actions[:2]]

    def test_default_downloads_and_packager_switch(self):
        page = self.page
        page.goto(self.url + "#bigwigs")
        page.fill("#workflowAddon", "QuestAtlas")
        generate, verify = self.download_workflow("provider-bigwigs.yml")
        for inputs in (generate, verify):
            self.assertEqual(inputs["optional-dependency"], "true")
            self.assertEqual(inputs["packager"], "bigwigs")
        self.assertEqual(verify["archive"], ".release/*.zip")
        page.click('#trail a[href="#check"]')
        page.locator("#check").wait_for()
        page.click("#buildStep")
        page.locator("#workflow").wait_for()
        self.assertEqual(page.url, self.url + "#bigwigs")
        self.assertEqual(page.get_attribute("#workflowPackager [aria-current]", "href"), "#bigwigs")
        page.click("#workflowAdvanced > summary")
        page.uncheck("#workflowDependency")
        for inputs in self.download_workflow("provider-bigwigs.yml"):
            self.assertEqual(inputs["optional-dependency"], "false")

        page.click('#workflowPackager [href="#workflow"]')
        self.assertEqual(page.url, self.url + "#workflow")
        self.assertEqual(page.input_value("#workflowAddon"), "QuestAtlas")
        generate, verify = self.download_workflow("provider-generate.yml")
        self.assertEqual(generate["changelog"], "CHANGELOG.md")
        self.assertNotIn("format-check", generate)
        self.assertTrue(verify["archive"].endswith("/QuestAtlas.zip"))

    def job_steps(self):
        steps = []
        for step in ("Before", "After"):
            self.assertTrue(self.page.is_visible("#inlineSteps #workflow" + step))
            block, = yaml.load(self.page.text_content("#workflow" + step), Loader=yaml.BaseLoader)
            self.assertEqual(block["uses"], "simonjacknine/addongazette@stable")
            steps.append(block)
        self.assertEqual(steps[1]["id"], "gazette_check")
        self.assertEqual(steps[1]["with"]["mode"], "verify-zip")
        return [step["with"] for step in steps]

    def test_existing_job_edits_and_copies_two_steps_without_a_workflow_download(self):
        page = self.page
        page.set_viewport_size({"width": 360, "height": 780})
        page.goto(self.url)
        self.assertEqual(page.eval_on_selector_all("#lead .actions a", "links=>links.map(a=>a.hash)"),
                         ["#existing", "#bigwigs", "#workflow"])
        page.click("#lead .primary")
        page.locator("#inlineSteps #workflowBefore").wait_for()
        self.assertTrue(page.is_disabled("#copyWorkflowBefore"))
        self.assertTrue(page.is_hidden("#workflowSave"))
        page.fill("#workflowAddon", "QuestAtlas")
        generate, verify = self.job_steps()
        self.assertEqual(generate["mode"], "generate")
        self.assertEqual(generate["toc"], "dist/QuestAtlas/QuestAtlas.toc")
        self.assertEqual(verify["archive"], "dist/QuestAtlas.zip")
        page.fill("#workflowLog", "docs/NEWS.md")
        page.click("#workflowPaths summary")
        page.fill("#workflowStagedToc", "build/QuestAtlas/QuestAtlas.toc")
        page.fill("#workflowZip", "archives/Atlas-1.0.zip")
        generate, verify = self.job_steps()
        self.assertEqual(generate["changelog"], "docs/NEWS.md")
        self.assertEqual(generate["toc"], "build/QuestAtlas/QuestAtlas.toc")
        self.assertEqual(verify["toc"], generate["toc"])
        self.assertEqual(verify["archive"], "archives/Atlas-1.0.zip")
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        page.click("#jumpToSteps")
        self.assertTrue(page.locator("#copyWorkflowBefore").evaluate("e=>e===document.activeElement"))
        for step in ("Before", "After"):
            page.click("#copyWorkflow" + step)
            self.assertEqual(page.input_value("#clipboard"), page.text_content("#workflow" + step))
            page.click("#selection .close")
        page.click('#trail a[href="#check"]')
        page.locator("#check").wait_for()
        page.click("#buildStep")
        page.locator("#workflow").wait_for()
        self.assertEqual(page.url, self.url + "#existing")
        self.assertEqual(self.job_steps(), [generate, verify])
        page.fill("#workflowZip", "../private.zip")
        self.assertTrue(page.is_visible("#workflowStatus"))
        self.assertTrue(page.is_hidden("#workflowSnippets"))
        self.assertEqual(page.text_content("#workflowAfter"), "")
        page.fill("#workflowZip", "")
        self.assertTrue(page.is_enabled("#copyWorkflowAfter"))
        page.fill("#workflowAddon", "")
        self.assertTrue(page.is_disabled("#copyWorkflowBefore"))
        self.assertTrue(page.is_disabled("#copyWorkflowAfter"))

    def test_existing_job_copies_only_the_selected_yaml_and_keeps_full_workflow_settings(self):
        page = self.page
        page.goto(self.url + "#workflow")
        page.evaluate("""Object.defineProperty(navigator, 'clipboard',
            {value: {writeText: async text => {window.copied = text}}})""")
        page.fill("#workflowAddon", "QuestAtlas")
        page.select_option("#workflowSource", "tag")
        page.click("#workflowAdvanced > summary")
        page.click("#workflowLanguages > summary")
        page.fill("#workflowSuffix", "-hotfix")
        original = page.text_content("#yaml")
        self.assertIn("tag-suffix: '-hotfix'", original)
        page.click('#workflowPackager [href="#existing"]')
        page.locator("#inlineSteps #workflowBefore").wait_for()
        generate, _ = self.job_steps()
        self.assertEqual(generate["source"], "changelog")
        self.assertNotIn("tag-suffix", generate)
        for step in ("Before", "After"):
            page.click("#copyWorkflow" + step)
            self.assertEqual(page.evaluate("window.copied"), page.text_content("#workflow" + step))
            self.assertTrue(page.is_hidden("#selection"))
        page.click('#workflowPackager [href="#workflow"]')
        page.locator("#workflowSave").wait_for()
        self.assertEqual(page.text_content("#yaml"), original)

    def test_bigwigs_job_paths_do_not_leak_into_downloads_or_other_routes(self):
        page = self.page
        page.goto(self.url + "#bigwigs")
        page.fill("#workflowAddon", "QuestAtlas")
        page.click("#workflowPaths summary")
        page.fill("#workflowBigWigsZip", "release/Atlas*.zip")
        generate, verify = self.job_steps()
        for step in (generate, verify):
            self.assertEqual(step["packager"], "bigwigs")
            self.assertEqual(step["optional-dependency"], "true")
        self.assertIn("-d", page.text_content("#workflowPackage"))
        self.assertEqual(verify["archive"], "release/Atlas*.zip")
        self.assertEqual(self.download_workflow("provider-bigwigs.yml")[1]["archive"], ".release/*.zip")
        page.select_option("#workflowSource", "bigwigs")
        self.assertTrue(page.is_hidden("#workflowSnippets"))
        self.assertTrue(page.is_hidden("#workflowPaths"))
        self.assertTrue(page.is_enabled("#workflowSave"))
        self.assertTrue(page.is_visible("#workflowPlan"))
        page.click('#workflowPackager [href="#existing"]')
        page.locator("#workflowSnippets").wait_for()
        self.assertTrue(page.is_hidden("#workflowSource"))
        generate, verify = self.job_steps()
        self.assertEqual(generate["source"], "changelog")
        self.assertEqual(verify["archive"], "dist/QuestAtlas.zip")
        page.go_back()
        page.locator("#workflowPlan").wait_for()
        self.assertEqual(page.input_value("#workflowSource"), "bigwigs")
        page.select_option("#workflowSource", "provider")
        generate, verify = self.job_steps()
        self.assertEqual(generate["mode"], "validate")
        self.assertEqual(verify["archive"], "release/Atlas*.zip")

    def test_copy_fallback_returns_to_the_existing_release_job(self):
        page = self.page
        page.goto(self.url + "#workflow")
        page.fill("#workflowAddon", "QuestAtlas")
        page.click('[data-dialog="workflowJob"]')
        for step in ("Before", "After"):
            button = "#copyWorkflow" + step
            page.click(button)
            selected = page.eval_on_selector("#clipboard", "e=>e.value.slice(e.selectionStart,e.selectionEnd)")
            self.assertEqual(selected, page.text_content("#workflow" + step))
            if step == "Before":
                page.click("#selection .close")
            else:
                page.mouse.click(1, 1)  # Dismiss via the backdrop.
            self.assertTrue(page.is_hidden("#selection"))
            self.assertTrue(page.is_visible("#workflowJob"))
            self.assertTrue(page.locator(button).evaluate("e=>e===document.activeElement"))

    def test_navigation_dismisses_the_copy_fallback_and_its_parent(self):
        page = self.page
        page.goto(self.url + "#workflow")
        page.fill("#workflowAddon", "QuestAtlas")
        page.click('[data-dialog="workflowJob"]')
        page.click("#copyWorkflowBefore")
        page.locator("#selection").wait_for()
        page.evaluate("location.hash = 'check'")
        page.locator("#check").wait_for()
        self.assertEqual(page.locator("dialog[open]").count(), 0)

    def test_advanced_options_cannot_leave_a_stale_download(self):
        page = self.page
        page.goto(self.url + "#workflow")
        page.fill("#workflowAddon", "QuestAtlas")
        page.click("#workflowAdvanced > summary")
        page.click("#workflowLanguages > summary")
        page.fill("#workflowAliases", "esMX=esES")
        self.assertTrue(page.is_disabled("#workflowSave"))
        self.assertEqual(page.text_content("#yaml"), "")
        page.fill("#workflowTranslations", "esES=docs/es.md")
        page.fill("#workflowSuffix", "-hotfix")
        page.select_option("#workflowCheck", "strict")
        generate, _ = self.download_workflow("provider-generate.yml")
        self.assertEqual(generate["locale-aliases"].strip(), "esMX=esES")
        self.assertEqual(generate["format-check"], "strict")
        self.assertEqual(generate["tag-suffix"], "-hotfix")

    def test_opening_another_project_clears_the_previous_package_and_badge(self):
        page = self.page
        page.goto(self.url + "#workflow")
        page.fill("#workflowAddon", "QuestAtlas")
        page.click('#trail a[href="#check"]')
        page.locator("#check").wait_for()
        self.assertEqual(page.input_value("#testFolder"), "QuestAtlas")
        project = {"profile": {"title": "New addon"}, "releases": [{"id": "1", "version": "1.0.0", "lines": "New"}]}
        page.set_input_files("#upload", {"name": "GazetteProject.json", "mimeType": "application/json",
                                         "buffer": json.dumps(project).encode()})
        page.locator("#write").wait_for()
        page.click('#trail a[href="#publish"]')
        page.locator("#publish").wait_for()
        self.assertEqual(page.input_value("#display"), "New addon")
        page.click("#openVerified")
        self.assertEqual(page.input_value("#project"), "")
        self.assertTrue(page.is_hidden("#record"))

    def test_project_link_scopes_verification_to_checked_versions(self):
        page = self.page
        page.goto(self.url + "?project=11#publish")
        self.assertEqual(page.input_value("#display"), "Quest Atlas")
        page.click("#openVerified")
        self.assertEqual(page.input_value("#project"), "11")
        self.assertEqual(page.locator('#project option[value="12"]').count(), 0)
        self.assertTrue(page.get_attribute("#proofLink", "href").endswith("/addons/#addon-11"))
        for part in ("Retail", "1.2.0", "WoW Forever", "1.1.3"):
            self.assertIn(part, page.inner_text("#scope"))
        png = self.png_base + "provider-verified.png"
        record = directory.PUBLIC + "#addon-11"
        self.assertEqual(self.copy_selection("#copyVerifiedImage"), png)
        self.assertEqual(self.copy_selection("#copyRecord"), record)
        copied = self.copy_selection("#copyVerified")
        self.assertIn(f"]({png})]({record})", copied)
        self.assertIn("WoW Forever · 1.1.3", copied)
        page.goto(self.url + "?project=12#publish")
        page.click("#openVerified")
        self.assertTrue(page.is_hidden("#record"))
        self.assertTrue(page.is_hidden("#copyVerifiedImage"))

    def copy_selection(self, button):
        self.page.click(button)
        text = self.page.input_value("#publishClipboard")
        self.page.click("#publishCopy .close")
        return text

    def test_hosted_artwork_and_markdown_follow_the_selection(self):
        page = self.page
        page.goto(self.url + "#publish")
        page.fill("#display", "<b>Quest Atlas</b>")
        self.assertEqual(page.locator("#message b").count(), 0)
        self.assertIn("<b>Quest Atlas</b>", page.inner_text("#message"))
        self.assertEqual(page.get_attribute("#previewLink", "href"), directory.READER)
        self.assertEqual(page.locator("#publish [download], #verified [download]").count(), 0)
        self.assertEqual(self.copy_selection("#copyReaderLink"), directory.READER)
        self.assertEqual(self.copy_selection("#copyMessage").splitlines()[1:],
                         [directory.READER, self.png_base + "read-in-wow.png"])
        for art, name in (("short", "read-in-wow"), ("long", "feature"), ("short", "read-in-wow")):
            page.click(f"[data-art={art}]")
            png = self.png_base + name + ".png"
            self.assertEqual(self.copy_selection("#copyImageUrl"), png)
            page.click("[data-channel=gh]")
            copied = self.copy_selection("#copyMessage")
            self.assertIn(f"]({png})]({directory.READER})", copied)
            self.assertNotIn("<b>", copied)
            self.assertNotIn("data:", copied)
        page.click("[data-art=none]")
        self.assertTrue(page.is_hidden("#copyImageUrl"))
        self.assertTrue(page.is_hidden("#previewLink"))
        self.assertNotIn(".png", self.copy_selection("#copyMessage"))

    def test_curseforge_clipboard_contains_linked_public_png_and_plain_text(self):
        page = self.page
        page.goto(self.url + "#publish")
        page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {value: {
            async write([item]) {
                window.copied = {
                    html: await (await item.getType('text/html')).text(),
                    text: await (await item.getType('text/plain')).text()
                };
            }
        }})""")
        page.fill("#display", "<b>Quest</b>")
        for art, name, width in (("short", "read-in-wow", 268), ("long", "feature", 540), ("none", None, None)):
            with self.subTest(art=art):
                page.click(f"[data-art={art}]")
                position = page.locator("#copyReaderLink").bounding_box()
                page.click("#copyMessage")
                page.wait_for_function("document.getElementById('publishStatus').textContent.includes('Copied')")
                self.assertEqual(position, page.locator("#copyReaderLink").bounding_box())
                copied = page.evaluate("window.copied")
                self.assertIn("&lt;b&gt;Quest&lt;/b&gt;", copied["html"])
                self.assertIn(f'href="{directory.READER}">Addon Gazette</a>', copied["html"])
                self.assertNotIn("data:", copied["html"])
                urls = [directory.READER]
                if name:
                    urls.append(self.png_base + name + ".png")
                    self.assertIn(f'<a href="{directory.READER}"><img src="{urls[-1]}"', copied["html"])
                    self.assertIn(f'width="{width}"></a>', copied["html"])
                else:
                    self.assertNotIn("<img", copied["html"])
                self.assertEqual(copied["text"].splitlines()[1:], urls)

    def test_publish_preview_links_and_copy_controls_align_on_mobile_and_desktop(self):
        page = self.page
        page.goto(self.url + "#publish")
        for width in (320, 1440):
            page.set_viewport_size({"width": width, "height": 940})
            for art in ("short", "long"):
                with self.subTest(width=width, art=art):
                    page.click(f"[data-art={art}]")
                    self.assertEqual(page.locator("#previewLink").bounding_box(),
                                     page.locator("#picture").bounding_box())
                    self.assertEqual(page.locator("#copyImageUrl").bounding_box()["y"],
                                     page.locator("#copyReaderLink").bounding_box()["y"])
                    self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_import_maps_formatted_changes_to_source_and_retains_history(self):
        page = self.page
        page.goto(self.url + "#import")
        md = ("## [Unreleased]\n- Future\n\n## 1.2.1\nheadline: Notes from the trail\n"
              "### Added\n- Show a pin\n### Map tools\n- Zoom **again**\n"
              "### Added\n- Show a pin\n\n## 1.2.0\n- Previous release\n")
        page.set_input_files("#markdownFile", {"name": "CHANGELOG.md", "mimeType": "text/markdown",
                                               "buffer": md.encode()})
        page.locator("#printBody button").nth(1).click()
        selection = page.eval_on_selector("#markdown", "e=>e.value.slice(e.selectionStart,e.selectionEnd)")
        self.assertEqual(selection, "Zoom **again**")
        page.locator("#printBody button").nth(2).click()
        self.assertEqual(page.eval_on_selector("#markdown", "e=>e.selectionStart"), md.rindex("Show a pin"))
        page.click("#older")
        self.assertIn("Previous release", page.inner_text("#printBody"))
        page.click("#newer")
        page.click("#importApply")
        page.locator("#write").wait_for()
        self.assertEqual(page.inner_text("#printLead"), "Notes from the trail")
        self.assertIn("ID 1002001", page.inner_text("#folioCount"))
        page.click("#showLua")
        lua = page.text_content("#code")
        self.assertIn("Map tools · Zoom again", lua)
        self.assertNotIn("Future", lua)
        with page.expect_download() as save:
            page.click("#save")
        saved = save.value.path().read_bytes()
        self.assertEqual(json.loads(saved)["source"], md)
        page.click("#fresh")
        page.set_input_files("#upload", {"name": "GazetteProject.json", "mimeType": "application/json",
                                         "buffer": saved})
        page.locator("#printBody button").first.wait_for()
        with page.expect_download() as dl:
            page.click("#exportLog")
        self.assertEqual(dl.value.path().read_text(), md)
        with page.expect_download() as provider:
            page.click("#download")
        self.assertEqual(provider.value.path().read_text(), lua)
        page.click('#install a[href="#check"]')
        page.locator("#check").wait_for()
        self.assertIn("1.2.1", page.inner_text("#reported"))

    def test_import_error_and_strict_mode_disable_stale_exports(self):
        page = self.page
        page.goto(self.url + "#import")
        page.fill("#markdown", "## 1.0.0\n### My custom section\n- Patch notes")
        self.assertTrue(page.is_enabled("#importApply"))
        page.click("#importSettings summary")
        page.check("#importStrict")
        self.assertTrue(page.is_disabled("#importApply"))
        self.assertTrue(page.is_visible("#importError"))
        page.uncheck("#importStrict")
        page.fill("#markdown", "## 1.0.0\n- First\n## 1.0.0\n- Second")
        self.assertTrue(page.is_disabled("#importApply"))
        self.assertEqual(page.locator("#printBody button").count(), 0)
        page.click("#goError")
        self.assertEqual(page.eval_on_selector("#markdown", "e=>e.selectionStart"), len("## 1.0.0\n- First\n"))

    def test_old_profile_and_categories_round_trip_without_reassigning_ids(self):
        page = self.page
        page.goto(self.url)
        project = {"profile": {"title": "Atlas", "locale": "deDE"},
                   "releases": [{"id": "42", "version": "v1", "new": "Pins", "improved": "Labels"}]}
        page.set_input_files("#upload", {"name": "GazetteProject.json", "mimeType": "application/json",
                                         "buffer": json.dumps(project).encode()})
        page.locator("#write").wait_for()
        page.locator("#printBody button").nth(1).click()
        self.assertEqual(page.evaluate("document.activeElement.value"), "Labels")
        page.fill("#note1", "Städte anzeigen")
        page.click("#add")
        page.fill('[name="version"]', "v2")
        page.fill("#note0", "<b>Quest</b>")
        self.assertEqual(page.locator("#printBody b").count(), 0)
        with page.expect_download() as save:
            page.click("#save")
        result = json.loads(save.value.path().read_bytes())
        self.assertEqual(result["profile"], project["profile"])
        self.assertEqual([row["id"] for row in result["releases"]], ["42", "43"])
        self.assertEqual(result["releases"][0]["changed"], "Städte anzeigen")
        self.assertEqual(result["releases"][0]["added"], "Pins")
