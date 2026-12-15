"""Offline checks for directory publishing, auditing and manual review boundaries."""

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from tools import audit_directory as audit
from tools import directory


def project(**values):
    return dict(
        {
            "name": "Sample",
            "projectId": 10,
            "slug": "sample",
            "folder": "Sample",
            "fileId": 20,
            "description": "Search the map.",
            "category": "Quests",
            "flavor": "WoW Forever",
            "status": "verified",
            "checkedOn": "2026-10-10",
            "version": "1.0.0",
        },
        **values,
    )


def package(
    version="1.0.0",
    interface="16001",
    entry="GazetteProvider.lua",
    code="error('do not run')\nAddonGazette.Register()\nlocal q = AddonGazettePendingV1",
):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(
            "Sample/Sample.toc", f"## Interface: {interface}\n## Version: {version}\n{entry}\n"
        )
        archive.writestr("Sample/GazetteProvider.lua", code)
    return data.getvalue()


class DirectoryBuild(unittest.TestCase):
    def test_source_has_unique_stable_ids_and_verified_assets(self):
        projects = directory.load()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            html = directory.render(out)
            self.assertEqual(projects, json.loads((out / "addons.json").read_text())["projects"])
            for p in projects:
                self.assertIn(f'id="addon-{p["projectId"]}"', html)
                if "fileId" in p:
                    self.assertIn(f"/files/{p['fileId']}", html)
                elif p["status"] == "verified":
                    self.assertIn(directory.github_download(p["github"]), html)
                if "image" in p:
                    path = directory.image_path(p)
                    self.assertIn(f'src="{path}"', html)
                    self.assertEqual(
                        (out / path).read_bytes(), (directory.SOURCE / path).read_bytes()
                    )
                    notice = Path(path).with_suffix(".LICENSE.txt")
                    if (directory.SOURCE / notice).exists():
                        self.assertEqual(
                            (out / notice).read_bytes(), (directory.SOURCE / notice).read_bytes()
                        )

    def test_pinned_github_zip_until_a_curseforge_file_is_verified(self):
        item = project()
        del item["fileId"]
        with self.assertRaises(ValueError):
            directory.validate([item])
        item["github"] = {
            "repository": "author/Sample",
            "tag": "v1.0.0",
            "asset": "Sample+Forever.zip",
            "digest": "sha256:" + "a" * 64,
        }
        with self.assertRaises(ValueError):
            directory.validate([dict(item, fileId=None)])
        release = "https://github.com/author/Sample/releases"
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(directory, "load", return_value=directory.validate([item])),
        ):
            out = Path(tmp)
            html = directory.render(out)
            self.assertIn(f'href="{release}/download/v1.0.0/Sample%2BForever.zip"', html)
            self.assertIn("Download Sample 1.0.0 on GitHub", html)
            self.assertIn(f'href="{release}/tag/v1.0.0"', html)
            self.assertIn(f"({release}/tag/v1.0.0)", (out / "CurseForge.md").read_text())
            self.assertIn('href="https://www.curseforge.com/wow/addons/sample"', html)
            self.assertNotIn("/files/", html)
            item["status"] = "review"
            self.assertNotIn("/download/", directory.render(out))
            item.update(status="verified", fileId=20)
            html = directory.render(out)
            self.assertIn('href="https://www.curseforge.com/wow/addons/sample/download/20"', html)
            self.assertIn("Download Sample 1.0.0 on CurseForge", html)
            self.assertNotIn(f"{release}/download/", html)

    def test_invalid_records_never_reach_the_page(self):
        for field in ("projectId", "slug", "folder"):
            second = project(projectId=11, slug="another", folder="Another")
            second[field] = project()[field]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                directory.validate([project(), second])
        for overrides in (
            {"projectId": True},
            {"fileId": -4},
            {"slug": "bad/path"},
            {"flavor": "Retail"},
            {"status": "whatever"},
            {"checkedOn": "2026-02-29"},
            {"folder": "AddonGazette"},
            {"folder": "GazetteExampleBasic"},
            {"image": {"source": "https://example.com/a.png", "sha256": "0" * 64}},
            {"image": {"source": "https://media.forgecdn.net/avatars/1.svg", "sha256": "0" * 64}},
            {"name": "text\n## heading"},
            {"folder": "../Folder"},
        ):
            with self.subTest(**overrides), self.assertRaises(ValueError):
                directory.validate([project(**overrides)])

    def test_only_verified_projects_have_downloads_and_badges(self):
        active = project(name="A & B <script>", description="Map [one](bad) & </script>")
        old = project(projectId=11, slug="old", folder="Old", status="archived")
        review = project(projectId=12, slug="review", folder="Review", status="review")
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(directory, "load", return_value=[active, old, review]),
        ):
            out = Path(tmp)
            html = directory.render(out)
            self.assertEqual(html.count("/download/"), 1)
            self.assertEqual(html.count('data-copy="[!['), 1)
            self.assertNotIn("<img", html)
            self.assertIn("A &amp; B &lt;script&gt;", html)
            self.assertNotIn("A & B <script>", html)
            self.assertIn("1 addon", (out / "count.svg").read_text())
            markdown = (out / "CurseForge.md").read_text()
            self.assertNotIn("addons/old", markdown)
            self.assertNotIn("addons/review", markdown)
            self.assertNotIn("[one](bad)", markdown)

    def test_mismatched_original_image_is_rejected(self):
        image = {"source": "https://media.forgecdn.net/avatars/123.png", "sha256": "0" * 64}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(directory, "load", return_value=[project(image=image)]),
            patch.object(Path, "read_bytes", return_value=b"different artwork"),
            self.assertRaisesRegex(ValueError, "image digest"),
        ):
            directory.render(Path(tmp))


class DirectoryAudit(unittest.TestCase):
    def setUp(self):
        self.payload = package("1.1.0", "120107, 16001")
        digest = "sha256:" + hashlib.sha256(self.payload).hexdigest()
        self.item = project(
            github={
                "repository": "author/Sample",
                "tag": "v1.0.0",
                "digest": "sha256:" + "a" * 64,
                "asset": "Sample.zip",
            }
        )
        self.release = {
            "tag_name": "v1.1.0",
            "draft": False,
            "prerelease": False,
            "assets": [{"name": "Sample.zip", "digest": digest, "size": len(self.payload)}],
        }
        self.cf = {
            "modId": 10,
            "id": 21,
            "fileName": "Sample.zip",
            "releaseType": 1,
            "gameVersions": ["1.60.1"],
            "fileDate": "2026-12-11",
            "isAvailable": True,
            "hashes": [{"algo": 1, "value": hashlib.sha1(self.payload).hexdigest()}],
            "dependencies": [{"modId": 29, "relationType": 2}],
        }

    def test_read_only_inspection(self):
        self.assertEqual(audit.inspect_zip(self.payload, "Sample"), "1.1.0")
        for payload in (
            package(interface="120107"),
            package(version="@project-version@"),
            package(entry="Other.lua"),
            package(entry="GazetteProvider.lua\nGazetteProvider.lua"),
            package(code="AddonGazette.Register()"),
        ):
            with self.assertRaises(audit.Review):
                audit.inspect_zip(payload, "Sample")

    def test_curseforge_discovery_needs_no_repository_or_relation_and_deduplicates(self):
        release = dict(self.cf, downloadUrl="https://mediafilez.forgecdn.net/files/0/21/Sample.zip")
        mod = {"id": 10, "slug": "quiet-addon", "latestFiles": [release]}
        with (
            patch.object(audit, "curseforge_recent", return_value=[mod]),
            patch.object(audit, "fetch_curseforge_zip", return_value=self.payload) as fetch,
        ):
            results, stats, seen = audit.discover_curseforge([], "key", set())
            self.assertEqual(len(results), 1)
            self.assertIn("quiet-addon/files/21", results[0])
            self.assertIn("provider found", results[0])
            self.assertEqual(seen, {21})
            self.assertEqual(stats["checked"], 1)
            del self.item["fileId"]
            results, stats, seen = audit.discover_curseforge([self.item], "key", seen)
            self.assertEqual(results, [])
            self.assertEqual(stats["seen"], 1)
            fetch.assert_called_once()

    def test_curseforge_does_not_download_withheld_archive(self):
        mod = {"id": 10, "slug": "quiet-addon", "latestFiles": [dict(self.cf, downloadUrl=None)]}
        with (
            patch.object(audit, "curseforge_recent", return_value=[mod]),
            patch.object(audit, "fetch_curseforge_zip") as fetch,
        ):
            results, stats, seen = audit.discover_curseforge([], "key", set())
        fetch.assert_not_called()
        self.assertEqual((results, stats["unavailable"], seen), ([], 1, set()))

    def test_curseforge_static_check_distinguishes_marker_and_registration(self):
        self.assertEqual(audit.curseforge_zip_signal(
            package(entry="## X-AddonGazette: 1", code="AddonGazette.Register()")
        ), "marker only")
        self.assertEqual(audit.curseforge_zip_signal(
            package(code="pcall(receiver.Register, name, data)\nlocal q = AddonGazettePendingV1")
        ), "provider found")
        self.assertIsNone(audit.curseforge_zip_signal(package(interface="120107")))

    def test_latest_available_forever_release_must_match(self):
        for change in (
            {"fileName": "other.zip"},
            {"gameVersions": ["12.1.7"]},
            {"isAvailable": False},
            {"modId": 100},
            {"releaseType": 2},
            {"hashes": []},
        ):
            with self.assertRaises(audit.Review):
                audit.file_match(
                    [{**self.cf, **change}], 10, "Sample.zip", self.cf["hashes"][0]["value"]
                )
        newer = dict(self.cf, fileDate="2026-12-12", fileName="new.zip")
        with self.assertRaises(audit.Review):
            audit.file_match([self.cf, newer], 10, "Sample.zip", self.cf["hashes"][0]["value"])

    def run_check(self, key=None):
        with (
            patch.object(audit, "github", return_value=self.release),
            patch.object(audit, "fetch", return_value=self.payload),
            patch.object(audit, "curseforge_files", return_value=[self.cf]),
            patch.dict("os.environ", GAZETTE_CURSEFORGE_ID="29"),
        ):
            items, text = audit.run([self.item], "2026-12-12", key, False)
            return items[0], text

    def test_new_release_remains_for_review_until_file_and_hash_match(self):
        result, text = self.run_check()
        self.assertEqual(result, dict(self.item, status="review"))
        self.assertIn("Confirm", text)
        result, text = self.run_check("test-key")
        self.assertEqual(
            (result["version"], result["fileId"], result["checkedOn"]), ("1.1.0", 21, "2026-12-12")
        )
        self.assertIn("optional dependency listed", text)
        self.assertEqual(self.item["fileId"], 20)
        self.item = result
        self.assertEqual(self.run_check()[0], result)

    def test_pinned_github_zip_waits_for_a_matching_curseforge_file(self):
        self.item, _ = self.run_check("key")
        del self.item["fileId"]
        with patch.object(audit, "link_check") as link:
            result, text = self.run_check()
            self.assertEqual(result, self.item)
            self.assertIn("awaiting CurseForge", text)
            with patch.object(audit, "github", side_effect=OSError()):
                result, text = audit.audit(self.item, "2026-12-13", None)
                self.assertEqual(result, self.item)
                self.assertIn("GitHub check unavailable", text)
            link.assert_not_called()
        with patch.dict(self.cf, hashes=[]):
            result, text = self.run_check("key")
            self.assertEqual(result, self.item)
            self.assertIn("SHA-1", text)
        result, text = self.run_check("key")
        self.assertEqual(result, dict(self.item, fileId=21))
        self.assertIn("Proposed update", text)

    def test_github_only_does_not_skip_release_review(self):
        del self.item["fileId"]
        self.assertEqual(self.run_check()[0], dict(self.item, status="review"))
        self.release["tag_name"] = self.item["github"]["tag"]
        self.assertEqual(self.run_check("key")[0], dict(self.item, status="review"))

    def test_changed_tags_digests_drafts_and_multiple_assets_need_review(self):
        original = self.release
        for changes in (
            {"tag_name": "v1.0.0"},
            {"draft": True},
            {"prerelease": True},
            {"assets": original["assets"] * 2},
            {"tag_name": "../../invalid"},
            {"assets": [dict(original["assets"][0], digest="sha256:" + "0" * 64)]},
        ):
            self.release = dict(original, **changes)
            self.assertEqual(self.run_check("key")[0], dict(self.item, status="review"))

    def test_a_blocked_curseforge_page_does_not_skip_the_release_check(self):
        item, _ = self.run_check("test-key")

        def fetch(url, _limit):
            if "github.com" in url:
                return self.payload
            raise HTTPError(url, 403, "Restricted", {}, None)

        with (
            patch.object(audit, "github", return_value=self.release),
            patch.object(audit, "fetch", side_effect=fetch),
        ):
            result, text = audit.audit(item, "2026-12-13", None)
            self.assertEqual(item, result)
            self.assertIn("GitHub ZIP v1.1.0 checked", text)
            self.assertIn("HTTP 403", text)
            with patch.object(audit, "curseforge_files", return_value=[self.cf]):
                result, text = audit.audit(item, "2026-12-13", "key")
                self.assertEqual(result["checkedOn"], "2026-12-13")
                self.assertIn("SHA-1", text)

    def test_outages_preserve_the_last_review_and_manual_entries(self):
        with (
            patch.object(audit, "github", side_effect=OSError("test-key")),
            patch.object(audit, "fetch", side_effect=OSError("test-key")) as fetch,
        ):
            items, report = audit.run(
                [self.item, project(projectId=2, folder="Old", slug="old", status="archived")],
                "2026-12-12",
                "test-key",
                False,
            )
            self.assertIn(self.item, items)
            self.assertEqual(fetch.call_count, 1)
            self.assertNotIn("test-key", report)
        with patch.object(audit, "fetch", return_value=b""):
            self.assertEqual(audit.audit(project(), "2026-12-12", None)[0], project())

    def test_search_only_suggests_unknown_public_projects(self):
        def hit(repo, path="Provider.lua", **attrs):
            return {
                "repository": {"full_name": repo, "private": False, "fork": False, **attrs},
                "path": path,
            }

        results = [
            hit("user/real"),
            hit("u/example", "Tests/Provider.lua"),
            hit("u/fork", fork=True),
            hit("simonjacknine/addongazette"),
            hit("u/private", private=True),
            hit("author/sample"),
        ]
        with patch.object(audit, "github", return_value={"items": results}):
            self.assertEqual(audit.discover([self.item]), ["user/real"])
