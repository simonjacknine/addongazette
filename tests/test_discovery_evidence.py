"""Offline evidence checks for discovery. No Lua or network calls are required."""

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

from tools import audit_directory as audit
from tools import github_discovery as github


PROVIDER = """error("never execute")
local api = _G.AddonGazette
if api then return api.Register(addonName, provider) end
local queue = _G.AddonGazettePendingV1
queue[#queue + 1] = {addonName, provider}
"""
MANIFEST = "## Interface: 16001\n## Version: 1.0\nGazetteProvider.lua\n"


def package(lua=PROVIDER, toc=MANIFEST, extra=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Sample/Sample.toc", toc)
        archive.writestr("Sample/GazetteProvider.lua", lua)
        for path, content in (extra or {}).items():
            archive.writestr(path, content)
    return buffer.getvalue()


@patch.dict("os.environ", GITHUB_ACTIONS="", GITHUB_OUTPUT="", DIRECTORY_EXCLUSIONS="")
class DiscoveryEvidence(unittest.TestCase):
    def test_public_scan_retains_only_aggregate_report_and_review_references(self):
        for positive in (True, False):
            payload = package(lua=PROVIDER if positive else "", toc=MANIFEST + "## Author: Protected User\n")
            asset = dict(id=45, name="ProtectedBuild.zip", state="uploaded", size=len(payload), updated_at="first")
            release = dict(prerelease=False, draft=False, tag_name="v1", assets=[asset])
            with (
                self.subTest(positive=positive), tempfile.TemporaryDirectory() as output,
                patch.object(audit, "OUTPUT", Path(output)),
                patch.object(github, "watchlist", return_value={"user/protected"}),
                patch.object(github, "search", return_value={}),
                patch.object(github, "latest_releases", return_value=[release]),
                patch.object(github, "download", return_value=payload),
                patch.dict("os.environ", DIRECTORY_EXCLUSIONS="", CURSEFORGE_API_KEY="", GITHUB_OUTPUT=""),
                patch("sys.stdout", new_callable=io.StringIO) as log,
            ):
                audit.main(["--discover", "--curseforge-discover", "--public"])
                files = list(Path(output).iterdir())
                self.assertEqual({p.name for p in files}, {"report.md", "notifications.json"})
                data = log.getvalue() + "".join(p.read_text() for p in files)
                for private in ["Protected", "user/protected", "Sample", "asset 45", "GazetteProvider.lua"]:
                    self.assertNotIn(private, data)
                self.assertIn("1 GitHub ZIPs covered", data)
                self.assertEqual(len(json.loads((Path(output) / "notifications.json").read_text())), int(positive))

    def test_public_failure_hides_project_and_opt_out_stops_download(self):
        with (
            tempfile.TemporaryDirectory() as output, patch.object(audit, "OUTPUT", Path(output)),
            patch.dict("os.environ", DIRECTORY_EXCLUSIONS="repo:private/example\nslug:private-example", GITHUB_OUTPUT=""),
            patch.object(github, "WATCH", Path(output) / "watch.json"),
            patch.object(github, "github", return_value={"id": 34, "private": False, "fork": False,
                                                        "full_name": "private/example"}),
            patch.object(github, "search", return_value={"public/example": {"README"}}),
            patch.object(github, "latest_releases", side_effect=github.GitHubError("SENSITIVE")) as fetch,
            patch("sys.stdout", new_callable=io.StringIO) as log,
        ):
            github.WATCH.write_text('[{"id":34,"until":"3000-01-01"}]')
            with self.assertRaises(SystemExit):
                audit.main(["--discover", "--public"])
            fetch.assert_called_once_with("public/example")
            data = log.getvalue() + (Path(output) / "report.md").read_text()
            for private in ["SENSITIVE", "public/example", "private/example"]:
                self.assertNotIn(private, data)
            self.assertIn("Incomplete discovery", data)
            self.assertFalse((Path(output) / "notifications.json").exists())
            with patch.object(audit, "curseforge_recent", return_value=[{"id": 10, "slug": "private-example"}]):
                _, stats, _ = audit.discover_curseforge([], "key", set(), excluded=audit.discovery_drafts.exclusions())
                self.assertEqual(stats["seen"], 1)

    def test_actions_mode_discards_stale_reports_even_on_early_failure(self):
        with (
            tempfile.TemporaryDirectory() as output, patch.object(audit, "OUTPUT", Path(output)),
            patch.dict("os.environ", GITHUB_ACTIONS="true", DIRECTORY_EXCLUSIONS="sensitive"),
            patch("sys.stdout", new_callable=io.StringIO) as log,
        ):
            for name in ("notifications.json", "report.md"):
                (Path(output) / name).write_text("stale sensitive data")
            with self.assertRaises(SystemExit) as failure:
                audit.main(["--discover"])
            self.assertFalse(list(Path(output).iterdir()))
            self.assertNotIn("sensitive", log.getvalue() + str(failure.exception))

    def test_cache_window_has_a_fixed_end(self):
        with tempfile.TemporaryDirectory() as output, patch.object(audit, "OUTPUT", Path(output)):
            audit.expire_local_cache(date(2027, 1, 1))
            for name in ("github-seen.json", "curseforge-seen.json"):
                (Path(output) / name).write_text("cached")
            audit.expire_local_cache(date(2027, 1, 14))
            self.assertEqual(len(list(Path(output).glob("*.json"))), 2)
            audit.expire_local_cache(date(2027, 1, 15))
            self.assertFalse(list(Path(output).glob("*.json")))

    def test_code_limit_preserves_verified_candidates_but_defers_notifications(self):
        payload = package()
        asset = dict(id=45, name="Sample.zip", state="uploaded", size=len(payload), updated_at="first")
        release = dict(prerelease=False, draft=False, tag_name="v1", assets=[asset])
        success = github.subprocess.CompletedProcess([], 0, b'{"items":[]}', b"")
        long_wait = github.subprocess.CompletedProcess([], 1, b"HTTP/2 429\r\nRetry-After: 350\r\n\r\n", b"")
        limited = github.subprocess.CompletedProcess([], 1, b"HTTP/2 429\r\nRetry-After: 1\r\n\r\n", b"")

        with (
            tempfile.TemporaryDirectory() as output,
            patch.object(audit, "OUTPUT", Path(output)),
            patch.object(github, "watchlist", return_value={"user/sample"}),
            patch.object(github, "latest_releases", return_value=[release]),
            patch.object(github, "download", return_value=payload),
            patch.object(github.time, "sleep"),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            out = Path(output)
            for failures in ([limited] * 3, [long_wait], []):
                with self.subTest(retries=len(failures)):
                    step = out / f"step-{len(failures)}"
                    # The other ten metadata queries succeed, as does the first code query.
                    responses = [success] * 11 + failures + [success] * 3
                    with (
                        patch.object(github.subprocess, "run", side_effect=responses),
                        patch.dict("os.environ", GITHUB_OUTPUT=str(step)),
                    ):
                        audit.main(["--discover"])
                    candidate, = json.loads((out / "candidates.json").read_text())
                    self.assertEqual(candidate["folder"], "Sample")
                    self.assertTrue(json.loads((out / "github-seen.json").read_text()))
                    report = (out / "report.md").read_text(encoding="utf-8")
                    if failures:
                        self.assertIn("GitHub Code · 1/4", report)
                        self.assertIn("Preview only", report)
                        self.assertIn("scan_complete=false", step.read_text())
                    else:
                        self.assertIn("GitHub Code · 4/4", report)
                        self.assertIn("scan_complete=true", step.read_text())

    def test_group_clients_by_loaded_path_and_version_across_all_folders(self):
        toc = ("## Interface: 16001, 120107, 50504\n## Title: My Sample\n## Notes: My notes\n"
               "## Author: Maintainer\n## X-Category: Quests\n## X-Curse-Project-ID: 123\n"
               "## Version: v3\nGazetteProvider.lua\nGazetteProvider.lua\n")
        payload = package(toc=toc, extra={
            "Sample/Sample_Mists.toc": "## Interface: 50504\nMain.lua",
            "Sample/Sample_Vanilla.toc": "## Interface: 11509\n## Version: v2\nGazetteProvider.lua",
            "Second/Second_BCC.toc": "## Interface: 20506\n## X-Curse-Project-ID: 0\nCore\\Notes.lua",
            "Second/Core/Notes.lua": PROVIDER.replace("api.Register(", "pcall(api.Register, "),
        })
        signal, records = audit.scan_zip(payload, audit.CLIENTS)
        self.assertEqual(signal, "provider found")
        self.assertEqual(len(records), 3)
        for record in records:
            self.assertEqual(record["digest"], "sha256:" + hashlib.sha256(payload).hexdigest())
            date.fromisoformat(record["checkedOn"])
        versions = {r["version"]: r for r in records}
        self.assertCountEqual(versions["v3"]["clients"], ["wow", "wowf"])
        self.assertEqual(versions["v2"]["clients"], ["wow_classic_era"])
        self.assertEqual(versions[""]["clients"], ["wow_anniversary"])
        self.assertEqual(versions[""]["provider"], "Core/Notes.lua")
        self.assertEqual(versions[""]["folder"], "Second")
        self.assertNotIn("projectId", versions[""])
        self.assertEqual(
            [versions["v3"][k] for k in ("name", "description", "author", "category", "projectId")],
            ["My Sample", "My notes", "Maintainer", "Quests", 123],
        )

    def test_global_queue_index_preserves_only_live_lua_access(self):
        registration = "api.Register(name, provider)\n"
        for key in ('_G["AddonGazettePendingV1"]', "_G [ 'AddonGazettePendingV1' ]"):
            with self.subTest(key=key):
                signal, records = audit.scan_zip(package(registration + "local q = " + key), audit.CLIENTS)
                self.assertEqual(signal, "provider found")
                self.assertEqual(len(records), 1)
        for example in (
            'local key = "AddonGazettePendingV1"',
            'local q = other["AddonGazettePendingV1"]',
            """local s = '_G["AddonGazettePendingV1"]'""",
            '-- _G["AddonGazettePendingV1"]',
            '--[=[ _G["AddonGazettePendingV1"] ]=]',
            'local s = [[_G["AddonGazettePendingV1"] ]]',
        ):
            with self.subTest(example=example):
                self.assertFalse(audit.has_provider(registration + example))

    def test_comments_examples_and_partial_scans_cannot_trigger_issues(self):
        for lua in (
            "local queue = AddonGazettePendingV1 -- api.Register(name, provider)",
            "api.Register(name, provider) --[=[ AddonGazettePendingV1 ]=]",
            'local example = "api.Register(name, provider)"\nlocal q = AddonGazettePendingV1',
            "local sample = [==[" + PROVIDER + "]==]",
            "function api.Register() end\nlocal queue = AddonGazettePendingV1",
            "api.Register(name, provider)\nlocal queue = AddonGazettePendingV11",
        ):
            with self.subTest(lua=lua):
                self.assertEqual(audit.scan_zip(package(lua), audit.CLIENTS), (None, []))
        marker = package(toc="## Interface: 16001\n## X-AddonGazette: 1\n# GazetteProvider.lua")
        self.assertEqual(audit.scan_zip(marker, audit.CLIENTS), ("marker only", []))
        partial = package(toc=MANIFEST + "Big.lua", extra={"Sample/Big.lua": " " * 2048})
        with patch.object(audit, "MAX_TEXT", 512):
            self.assertEqual(audit.scan_zip(partial, audit.CLIENTS), ("provider found", []))

    def test_github_rechecks_legacy_hits_and_replays_only_public_stable_evidence(self):
        payload = package()
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()
        asset = dict(id=45, name="Sample.zip", state="uploaded", size=len(payload), updated_at="first", digest=digest)
        release = dict(prerelease=True, draft=False, tag_name="v1", assets=[asset])
        with (
            tempfile.TemporaryDirectory() as output,
            patch.object(audit, "OUTPUT", Path(output)),
            patch.object(github, "watchlist", return_value={"user/sample"}),
            patch.object(github, "search", return_value={}),
            patch.object(github, "latest_releases", return_value=[release]),
            patch.object(github, "download", return_value=payload) as fetch,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            key = github.asset_key("user/sample", asset)
            cache = Path(output) / "github-seen.json"
            cache.write_text(json.dumps({key: "provider found"}))
            candidates = Path(output) / "candidates.json"
            for preview, draft in [(True, False), (False, True), (False, False), (False, False)]:
                release.update(prerelease=preview, draft=draft)
                audit.run_discovery([], True, False)
                records = json.loads(candidates.read_text())
                if preview or draft:
                    self.assertEqual(records, [])
                else:
                    record, = records
                    self.assertEqual(record["github"], dict(
                        repository="user/sample", asset="Sample.zip", tag="v1", digest=digest,
                    ))
                    self.assertEqual(record["digest"], digest)
                    self.assertNotIn("slug", record)
                    self.assertNotIn("fileId", record)
            fetch.assert_called_once()
            for change in ({"fileId": 20}, {"digest": "sha256:" + "0" * 64}):
                previous = json.loads(cache.read_text())
                previous[key][0].update(change)
                cache.write_text(json.dumps(previous))
                audit.run_discovery([], True, False)
                self.assertEqual(json.loads(candidates.read_text()), [record])
            self.assertEqual(fetch.call_count, 3)
            release["assets"].append(dict(asset, name="Unsupported&Name.zip", id=46))
            audit.run_discovery([], True, False)
            self.assertEqual(json.loads(candidates.read_text()), [record])
            self.assertIn("Manual review only", (Path(output) / "report.md").read_text())

    def test_curseforge_positive_can_be_retried_without_rechecking_negatives(self):
        release = dict(id=20, modId=10, isAvailable=True, releaseType=1, gameVersions=["1.60.1"],
                       fileDate="2026-10-10", downloadUrl="https://mediafilez.forgecdn.net/files/0/20/Sample.zip")
        projects = [
            dict(id=10, slug="sample", latestFiles=[release]),
            dict(id=11, slug="other", latestFiles=[dict(release, id=21, modId=11)]),
        ]
        with (
            tempfile.TemporaryDirectory() as output,
            patch.object(audit, "OUTPUT", Path(output)),
            patch.dict("os.environ", CURSEFORGE_API_KEY="test-key"),
            patch.object(audit, "curseforge_recent", return_value=projects),
            patch.object(audit, "fetch_curseforge_zip", side_effect=[package(), package(""), package()]) as fetch,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            for _ in range(2):
                audit.run_discovery([], False, True)
                record, = json.loads((Path(output) / "candidates.json").read_text())
                self.assertEqual((record["projectId"], record["slug"], record["fileId"]), (10, "sample", 20))
                self.assertNotIn("github", record)
                self.assertEqual(json.loads((Path(output) / "curseforge-seen.json").read_text()), [21])
            self.assertEqual(fetch.call_count, 3)
