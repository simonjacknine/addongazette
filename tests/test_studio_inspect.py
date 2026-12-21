"""Exercise the browser's local checks with real ZIP bytes and offline inputs."""

import io
import shutil
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


SOURCE = b"\xef\xbb\xbf## Interface: 120107\r\n## Version: 1.2.3\r\nCore.lua"
TOC = SOURCE + b"\r\nGazetteProvider.lua\r\n"
PROVIDER = ("Atlas/GazetteProvider.lua", b"error('An archive must stay opaque')")


def package(*members, compression=zipfile.ZIP_DEFLATED):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=compression) as archive:
        for name, data in members:
            archive.writestr(name, data)
    return out.getvalue()


@unittest.skipUnless(sync_playwright, "Install Playwright and Chromium for the local inspector tests")
class StudioInspector(unittest.TestCase):
    url = "http://localhost/addongazette/"

    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
        cls.addClassCleanup(cls.browser.close)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(build.ROOT / "site", root / "site")
            with patch.object(build, "ROOT", root):
                build.build_site()
            cls.html = (root / "dist/pages/index.html").read_bytes()

    def setUp(self):
        errors = []
        self.addCleanup(self.assertEqual, errors, [])
        self.page = self.browser.new_page(reduced_motion="reduce")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.page.on("pageerror", lambda e: errors.append(str(e)))
        self.page.route(self.url, lambda route: route.fulfill(content_type="text/html", body=self.html))
        self.page.goto(self.url + "#check")
        self.page.on("request", lambda r: errors.append(r.url))

    def select(self, data, name="release.zip"):
        self.page.set_input_files("#checkFile", {"name": name, "buffer": data, "mimeType": "application/octet-stream"})
        self.page.wait_for_function("""() => document.querySelector('#findings article') ||
            !document.querySelector('#checkProblem').hidden || !document.querySelector('#chooseFolder').hidden""")
        return self.page.inner_text("#findings")

    def test_multiple_clients_and_manual_results(self):
        for method in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            data = package(("Atlas/Atlas.toc", TOC), ("Atlas/Atlas_Camelot.toc", TOC),
                           ("Atlas/Atlas-Mainline.toc", TOC), PROVIDER, compression=method)
            findings = self.select(data)
            self.assertEqual(findings.count("Provider present"), 3)
            self.assertIn("Package layout matches", findings)
            self.assertEqual(self.page.inner_text("#cmd"), "/gazette check Atlas")
            task = self.page.locator("#tasks input").first
            self.assertFalse(task.is_checked())
            task.check()
            self.page.fill("#testFolder", "Other")
            self.assertFalse(task.is_checked())
            self.assertTrue(self.page.is_visible("#otherFolder"))
            self.page.fill("#testFolder", "Not a folder")
            self.assertTrue(self.page.is_disabled("#copyCmd"))

    def test_drop_from_home_and_return_from_editor(self):
        page = self.page
        page.set_viewport_size(dict(width=320, height=700))
        page.click("#home")
        page.wait_for_selector("#start")
        page.evaluate("""text => {
            const files = new DataTransfer();
            files.items.add(new File([text], "Atlas.toc"));
            window.dispatchEvent(new DragEvent("drop", {dataTransfer:files}));
        }""", SOURCE.decode("utf-8-sig"))
        page.wait_for_selector("#findings article")
        self.assertTrue(page.url.endswith("#check"))
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        page.click("#useMeta")
        page.wait_for_selector("#write")
        self.assertEqual(page.input_value('input[name="version"]'), "1.2.3")
        self.assertEqual(page.input_value("#workflowAddon"), "Atlas")
        page.fill("#note0", "Restore map filters.")
        page.click('#trail a[href="#check"]')
        page.wait_for_selector("#findings article")
        self.assertIn("Restore map filters", page.inner_text("#phrase"))
        page.click('#check a[href="#publish"]')
        page.wait_for_selector("#publish")
        self.assertEqual(page.input_value("#display"), "Atlas")

    def test_new_project_clears_previous_package_and_manual_checks(self):
        page = self.page
        self.select(package(("Atlas/Atlas.toc", TOC), PROVIDER))
        task = page.locator("#tasks input").first
        task.check()
        page.click("#home")
        page.click("#example")
        page.click('#trail a[href="#check"]')
        page.wait_for_selector("#inspectionStart")
        self.assertTrue(page.is_hidden("#inspection"))
        self.assertFalse(task.is_checked())
        self.assertEqual(page.inner_text("#cmd"), "/gazette check QuestAtlas")
        page.click('#check a[href="#publish"]')
        page.wait_for_selector("#publish")
        self.assertEqual(page.input_value("#display"), "QuestAtlas")

    def test_bigwigs_prefix_retains_exact_toc_version_and_search_phrase(self):
        page = self.page
        page.goto(self.url + "#write")
        for draft, shipped in (("1.2.3", "v1.2.3"), ("v1.2.3", "1.2.3")):
            with self.subTest(draft=draft):
                page.fill('input[name="version"]', draft)
                page.fill("#note0", "Restore map filters.")
                page.click('#trail a[href="#check"]')
                page.wait_for_selector("#check")
                content = TOC.replace(b"1.2.3", shipped.encode())
                findings = self.select(package(("Atlas/Atlas.toc", content), PROVIDER))
                self.assertIn("BigWigs keeps the tag prefix", findings)
                self.assertEqual(page.inner_text("#reported"), "· " + shipped)
                self.assertIn("Restore map filters", page.inner_text("#phrase"))
                page.click('#trail a[href="#write"]')
                page.wait_for_selector("#write")

    def test_multiple_addons_must_be_disambiguated(self):
        self.select(package(("Atlas/Atlas.toc", TOC), PROVIDER, ("Atlas_Options/Atlas_Options.toc", TOC)))
        self.assertTrue(self.page.is_visible("#chooseFolder"))
        self.assertEqual(self.page.locator("#findings article").count(), 0)
        self.page.select_option("#packageFolder", "Atlas_Options")
        self.page.wait_for_selector("#findings article")
        self.assertIn("Provider file missing", self.page.inner_text("#findings"))
        self.assertEqual(self.page.inner_text("#cmd"), "/gazette check Atlas_Options")

    def test_download_only_offered_for_a_simple_unambiguous_toc(self):
        findings = self.select(SOURCE, "Atlas-Camelot.toc")
        self.assertIn("No active", findings)
        self.assertEqual(self.page.input_value("#testFolder"), "Atlas")
        with self.page.expect_download() as downloaded:
            self.page.click("#tocSave")
        self.assertEqual(downloaded.value.suggested_filename, "Atlas-Camelot.toc")
        self.assertEqual(downloaded.value.path().read_bytes(), TOC)
        lf = SOURCE.replace(b"\r\n", b"\n") + b"\n"
        self.select(lf, "Atlas.toc")
        with self.page.expect_download() as downloaded:
            self.page.click("#tocSave")
        self.assertEqual(downloaded.value.path().read_bytes(), lf + b"GazetteProvider.lua\n")
        for extra in (b"GazetteProvider.lua", b"## Version: 2", b"#@non-debug@",
                      b"# GazetteProvider.lua", b"GazetteProvider.lua [AllowLoadGameType]"):
            with self.subTest(extra=extra):
                self.select(lf + extra, "Atlas.toc")
                self.assertTrue(self.page.is_hidden("#tocSave"))

    def test_incomplete_or_inconsistent_packages(self):
        for content, message in (
            (TOC + b"GazetteProvider.lua", "Duplicate provider lines"),
            (TOC.replace(b"1.2.3", b"@project-version@"), "Unexpanded version"),
            (TOC.replace(b"GazetteProvider", b"gazetteprovider"), "path and case"),
            (TOC.replace(b"120107", b"abc"), "Interface"),
            (TOC.replace(b"GazetteProvider", b"# GazetteProvider"), "No active"),
            (TOC.replace(b".lua\r\n", b".lua [AllowLoadGameType]\r\n"), "Conditional"),
        ):
            with self.subTest(message=message):
                findings = self.select(package(("Atlas/Atlas.toc", content), PROVIDER))
                self.assertIn(message, findings)
                self.assertNotIn("Package layout matches", findings)
                self.assertTrue(self.page.is_hidden("#tocSave"))
        findings = self.select(package(("Atlas/Atlas.toc", TOC), ("Atlas/Atlas-Mists.toc",
                                       TOC.replace(b"1.2.3", b"1.2.4")), PROVIDER))
        self.assertIn("TOC versions differ", findings)

    def test_malformed_packages_clear_previous_results(self):
        entry = ("Atlas/Atlas.toc", TOC)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            duplicate = package(entry, entry)
        self.select(package(entry, PROVIDER))
        for data, message in (
            (duplicate, "Duplicate path"),
            (package(entry, ("atlas/Other.lua", b"...")), "Conflicting paths"),
            (package(("Atlas/../Atlas.toc", TOC)), "Unsupported path"),
            (package(("Atlas/Atlas.toc", TOC + b"x"*262144)), "TOC exceeds"),
            (package(("Atlas/Atlas.toc", b"\xff")), "UTF-8"),
            (package(entry, PROVIDER, compression=zipfile.ZIP_STORED).replace(b"Core.lua", b"Core.luX"), "checksum"),
            (package(("Atlas/Atlas_BCC.toc", TOC), ("Atlas/Atlas-BCC.toc", TOC)), "Duplicate TOCs"),
            (b"not a zip", "unsupported ZIP"),
        ):
            with self.subTest(message=message):
                self.assertEqual(self.select(data), "")
                self.assertIn(message, self.page.inner_text("#checkProblem"))
                self.assertTrue(self.page.is_hidden("#packageActions"))
