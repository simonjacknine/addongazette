"""Offline checks for directory publishing, auditing and manual review boundaries."""

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from tools import audit_directory as audit
from tools import directory
from tools import directory_downloads, github_discovery as discovery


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
    toc_name="Sample.toc",
    extra_tocs=(),
):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(
            f"Sample/{toc_name}", f"## Interface: {interface}\n## Version: {version}\n{entry}\n"
        )
        for name, manifest in extra_tocs:
            archive.writestr(f"Sample/{name}", manifest)
        archive.writestr("Sample/GazetteProvider.lua", code)
    return data.getvalue()


class DirectoryBuild(unittest.TestCase):
    def test_bundled_downloads_cover_every_verified_project(self):
        projects = directory.load()
        snapshot = directory_downloads.read_snapshot(directory.SOURCE / "downloads.json")
        ids = {p["projectId"] for p in projects if p["status"] == "verified"}
        counts, total = directory_downloads.summarize(snapshot, ids)
        self.assertEqual(ids, set(counts), "Refresh site/addons/downloads.json with tools/directory_downloads.py")
        self.assertIsNotNone(total)

    def test_static_order_by_project_downloads_preserves_the_alphabetical_export(self):
        projects = [
            project(projectId=10, name="Alpha"),
            project(projectId=11, name="Beta"),
            project(projectId=12, name="Gamma"),
            project(projectId=13, name="Legacy", status="archived"),
            project(projectId=14, name="New"),
            project(projectId=15, name="Zero"),
        ]
        snapshot = {"checkedOn": "2026-12-16", "projects": {
            "10": 1, "11": 12000, "12": 12000, "13": 99999, "14": False, "15": 0,
        }}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(directory, "load", return_value=projects),
            patch.object(directory_downloads, "read_snapshot", return_value=snapshot),
        ):
            out = Path(tmp)
            html = directory.render(out)
            cards = html.split('<article id="addon-')[1:]
            self.assertEqual([card.split('"')[0] for card in cards], ["11", "12", "10", "15", "13", "14"])
            self.assertIn("12,000", cards[0])
            self.assertIn("1</data> CurseForge download</p>", cards[2])
            self.assertIn("0</data> CurseForge downloads", cards[3])
            self.assertNotIn("99,999", html)
            self.assertIn("Downloads unavailable", html)
            self.assertEqual(json.loads((out / "addons.json").read_text())["projects"], projects)
            snapshot["checkedOn"] = "invalid"
            html = directory.render(out)
            self.assertNotIn("12,000", html)
            self.assertIn('id="addon-10"', html.split("<article ")[1])

    def test_lifetime_downloads_explained_below_results_even_without_js(self):
        projects = [
            project(),
            project(projectId=11, status="review"),
            project(projectId=12, status="archived"),
            project(projectId=13),
        ]
        snapshot = {"checkedOn": "2026-12-16", "projects": {"10": 999, "11": 11, "12": 12, "13": 2500}}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(directory, "load", return_value=projects),
            patch.object(directory_downloads, "read_snapshot", return_value=snapshot),
        ):
            out = Path(tmp)
            html = directory.render(out)
            header = html.split('<div class="filters"')[0]
            self.assertIn("<strong>2</strong> supported addons", header)
            self.assertNotIn("3,499", header)
            below = html.split("</article>")[-1]
            self.assertIn("<strong>3,499</strong> lifetime CurseForge downloads", below)
            self.assertIn("before Gazette support", below)
            self.assertIn("16 Dec 2026", below)
            self.assertEqual(json.loads((out / "downloads.json").read_text()), snapshot)
            del snapshot["projects"]["13"]
            html = directory.render(out)
            self.assertIn("<strong>2</strong> supported addons", html)
            self.assertNotIn("<strong>999</strong>", html)
            self.assertIn("Downloads unavailable", html)
            self.assertFalse((out / "downloads.json").exists(), "Stale totals survived a rebuild")

    def test_reader_install_and_named_partner_download_icon_have_distinct_destinations(self):
        projects = [project(name="Map & Guide"), project(projectId=11, status="review"),
                    project(projectId=12, status="archived")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(directory, "load", return_value=projects):
            html = directory.render(Path(tmp))
            intro, active, review, archived = html.split("<article ")
            install = 'href="https://www.curseforge.com/wow/addons/addon-gazette"'
            for block in (intro, active):
                self.assertIn(install, block)
                self.assertIn("Install Addon Gazette", block)
            self.assertIn("#addon-10)", active)
            self.assertIn('href="https://www.curseforge.com/wow/addons/sample/download/"', active)
            download = active.split('<a class="download"', 1)[1].split("</a>", 1)[0]
            self.assertIn('aria-label="Download Map &amp; Guide on CurseForge"', download)
            self.assertIn('title="Download Map &amp; Guide on CurseForge"', download)
            self.assertIn('href="#download-icon"', download)
            self.assertNotIn(">Download", download)
            for block in (review, archived):
                card = block.split("</article>")[0]
                self.assertNotIn(install, card)
                self.assertNotIn("/download/", card)
                self.assertNotIn("Copy README badge", card)
            markdown = (Path(tmp) / "CurseForge.md").read_text()
            self.assertIn("[Download Map &amp; Guide](https://www.curseforge.com/wow/addons/sample/download/)", markdown)

    def test_one_card_can_show_different_verified_releases_by_client(self):
        extra = {"flavors": ["Retail", "Classic Era / Hardcore"], "version": "2.0.0",
                 "checkedOn": "2026-12-17", "fileId": 35}
        item = project(additionalChecks=[extra])
        with tempfile.TemporaryDirectory() as tmp, patch.object(directory, "load", return_value=[item]):
            html = directory.render(Path(tmp))
            self.assertEqual(html.count('id="addon-10"'), 1)
            self.assertIn("<strong>1</strong> supported addon", html)
            card = html.split("<article ")[1].split("</article>")[0]
            summary, details = card.split("<details>")
            self.assertIn("WoW Forever", summary)
            self.assertIn("Retail", summary)
            self.assertIn("Classic Era", summary)
            self.assertNotIn("Mists", summary)
            self.assertIn("1.0.0", details)
            self.assertIn("2.0.0", details)
            self.assertIn("17 Dec 2026", details)
            for file_id in (20, 35):
                self.assertIn(f'href="https://www.curseforge.com/wow/addons/sample/files/{file_id}"', details)
            self.assertIn("Retail", (Path(tmp) / "CurseForge.md").read_text())

    def test_accepts_non_forever_projects_and_checks_shared_by_multiple_clients(self):
        extra = {"flavors": ["WoW Forever", "Mists of Pandaria Classic"], "version": "2.0.0",
                 "checkedOn": "2026-12-17", "fileId": 35}
        item = project(flavor="Retail", additionalChecks=[extra])
        try:
            result = directory.validate([item])
        except ValueError as exc:
            self.fail(str(exc))
        self.assertEqual(result, [item])

    def test_every_additional_client_needs_unique_valid_evidence(self):
        extra = {"flavors": ["Retail"], "version": "2.0.0", "checkedOn": "2026-12-17", "fileId": 35}
        for checks in (
            None, {}, [], [None], [extra, extra], [dict(extra, flavors=["WoW Forever"])],
            [dict(extra, flavors=["Retail", "Retail"])], [dict(extra, flavors=["Unknown"])],
            [dict(extra, flavors=[])], [dict(extra, flavors="Retail")], [dict(extra, flavors=[{}])],
            [dict(extra, fileId=True)], [dict(extra, github={})], [dict(extra, unexpected="x")],
            [dict(extra, checkedOn="2026-02-29")], [dict(extra, version="<invalid>")],
            [{k: v for k, v in extra.items() if k != "fileId"}],
        ):
            with self.subTest(checks=checks), self.assertRaises(ValueError):
                directory.validate([project(additionalChecks=checks)])

    def test_full_card_text_remains_available_in_details(self):
        item = project(name="A & B " * 12 + "Plugin", description="A < B & C " * 17 + "end")
        with tempfile.TemporaryDirectory() as tmp, patch.object(directory, "load", return_value=[item]):
            html = directory.render(Path(tmp))
            details = html.split("<details>", 1)[1].split("</details>", 1)[0]
            self.assertIn("A &amp; B " * 12 + "Plugin", details)
            self.assertIn("A &lt; B &amp; C " * 17 + "end", details)
            self.assertIn('data-copy="/gazette check Sample"', details)

    def test_source_has_unique_stable_ids_and_verified_assets(self):
        projects = directory.load()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            html = directory.render(out)
            self.assertEqual(projects, json.loads((out / "addons.json").read_text())["projects"])
            for p in projects:
                self.assertIn(f'id="addon-{p["projectId"]}"', html)
                if p["status"] == "verified":
                    self.assertIn(f'Verified since {p["version"]}', html)
                    self.assertIn(f'href="{directory.curseforge(p)}/download/"', html)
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

    def test_download_is_independent_of_the_original_evidence(self):
        github = {
            "repository": "author/Sample",
            "tag": "v1.0.0",
            "asset": "Sample+Forever.zip",
            "digest": "sha256:" + "a" * 64,
        }
        no_file = project()
        del no_file["fileId"]
        with self.assertRaises(ValueError):
            directory.validate([no_file])
        with self.assertRaises(ValueError):
            directory.validate([project(github=github, fileId=None)])
        url = "https://www.curseforge.com/wow/addons/sample"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for item in (project(), dict(no_file, github=github), project(github=github)):
                with (
                    self.subTest(sources=item.keys()),
                    patch.object(directory, "load", return_value=directory.validate([item])),
                ):
                    html = directory.render(out)
                    self.assertIn("Verified since 1.0.0", html)
                    self.assertIn('datetime="2026-10-10"', html)
                    self.assertNotIn("Last checked", html)
                    self.assertIn(f'href="{url}"', html)
                    self.assertIn(f'href="{url}/download/"', html)
                    self.assertIn('aria-label="Download Sample on CurseForge"', html)
                    self.assertEqual(html.count("/download/"), 1)
                    if "github" in item:
                        self.assertIn('href="https://github.com/author/Sample/releases/tag/v1.0.0"', html)
                    if "fileId" in item:
                        self.assertIn(f'href="{url}/files/20"', html)
                    markdown = (out / "CurseForge.md").read_text()
                    self.assertIn(f"({url}/download/)", markdown)
                    self.assertIn("Verified since 1.0.0", markdown)
                    self.assertNotIn("/releases/", markdown)
                    self.assertEqual(json.loads((out / "addons.json").read_text())["projects"], [item])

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
            {"flavor": "Unknown"},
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
            self.assertEqual(html.count("Verified since 1.0.0"), 1)
            self.assertIn("Needs review", html)
            self.assertIn("Archived", html)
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


@patch.dict("os.environ", GITHUB_ACTIONS="", GITHUB_OUTPUT="", DIRECTORY_EXCLUSIONS="")
class DirectoryAudit(unittest.TestCase):
    def setUp(self):
        self.payload = package("1.1.0", "120107, 16001")
        self.item = project(
            github={
                "repository": "author/Sample",
                "tag": "v1.0.0",
                "digest": "sha256:" + "a" * 64,
                "asset": "Sample.zip",
            }
        )
        self.cf = {
            "modId": 10,
            "id": 21,
            "fileName": "Sample.zip",
            "releaseType": 1,
            "gameVersions": ["1.60.1"],
            "fileDate": "2026-12-11",
            "isAvailable": True,
            "hashes": [{"algo": 1, "value": hashlib.sha1(self.payload).hexdigest()}],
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

    def test_bigwigs_forever_manifests_with_and_without_a_fallback(self):
        retail = "## Interface: 120107\n## Version: 1.0.0\nMain.lua\n"
        for name in ("Sample_Camelot.toc", "Sample-Camelot.toc"):
            for others in ((), (("Sample.toc", retail), ("Sample_Mists.toc", "## Interface: 50504"))):
                with self.subTest(name=name, others=others):
                    payload = package("v1.2.3", toc_name=name, extra_tocs=others)
                    self.assertEqual(audit.inspect_zip(payload, "Sample"), "v1.2.3")
                    self.assertEqual(audit.curseforge_zip_signal(payload), "provider found")

    def test_forever_manifest_shadows_fallback_even_if_missing_a_provider(self):
        for text in (
            "## Interface: 16001\n## Version: 1.1.0\nMain.lua\n",
            "## Interface: 120107\n## Version: 1.1.0\nGazetteProvider.lua\n",
        ):
            payload = package(extra_tocs=[("Sample_Camelot.toc", text)])
            with self.assertRaises(audit.Review):
                audit.inspect_zip(payload, "Sample")
            self.assertIsNone(audit.curseforge_zip_signal(payload))
        payload = package(toc_name="Sample_Mists.toc")
        with self.assertRaises(audit.Review):
            audit.inspect_zip(payload, "Sample")
        self.assertIsNone(audit.curseforge_zip_signal(payload))

    def test_ambiguous_forever_manifests_require_review(self):
        for name in ("Sample-Camelot.toc", "Sample_camelot.toc"):
            payload = package(toc_name="Sample_Camelot.toc", extra_tocs=[(name, "")])
            with self.assertRaises(audit.Review):
                audit.inspect_zip(payload, "Sample")
            with self.assertRaises(audit.Review):
                audit.curseforge_zip_signal(payload)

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
            results, stats, seen = audit.discover_curseforge([], "key", seen)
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

    def test_discovery_only_checks_latest_stable_forever_candidate_and_retries_bad_hash(self):
        release = dict(self.cf, downloadUrl="https://mediafilez.forgecdn.net/files/0/21/Sample.zip")
        newer = dict(release, fileDate="2026-12-12", id=22, downloadUrl="https://example.com/skip")
        files = [
            release,
            dict(newer, releaseType=2),
            dict(newer, gameVersions=["12.1.7"]),
            dict(newer, isAvailable=False),
            dict(newer, modId=100),
        ]
        mod = {"id": 10, "slug": "quiet-addon", "latestFiles": files}
        with (
            patch.object(audit, "curseforge_recent", return_value=[mod]),
            patch.object(audit, "fetch_curseforge_zip", return_value=package("2.0.0")) as fetch,
        ):
            results, stats, seen = audit.discover_curseforge([], "key", set())
        fetch.assert_called_once_with(release["downloadUrl"])
        self.assertEqual((results, stats["unavailable"], seen), ([], 1, set()))

    def test_curseforge_static_check_distinguishes_marker_and_registration(self):
        self.assertEqual(audit.curseforge_zip_signal(
            package(entry="## X-AddonGazette: 1", code="AddonGazette.Register()")
        ), "marker only")
        self.assertEqual(audit.curseforge_zip_signal(
            package(code="pcall(receiver.Register, name, data)\nlocal q = AddonGazettePendingV1")
        ), "provider found")
        self.assertIsNone(audit.curseforge_zip_signal(package(interface="120107")))

    def test_intake_command_checks_one_local_zip_offline(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(directory, "load") as listings,
            patch.object(discovery, "github") as gh,
            patch.object(audit, "curseforge_get") as cf,
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            path = Path(tmp) / "Sample.zip"
            path.write_bytes(self.payload)
            audit.main(["--verify-zip", str(path), "--folder", "Sample"])
            self.assertIn("1.1.0", output.getvalue())
            self.assertIn("sha256:" + hashlib.sha256(self.payload).hexdigest(), output.getvalue())
            listings.assert_not_called()
            gh.assert_not_called()
            cf.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()), [path])

    def test_intake_checks_the_selected_clients_manifest_and_interface(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Sample.zip"
            args = ["--verify-zip", str(path), "--folder", "Sample", "--client"]
            for product, suffix, interface, name in (
                ("wow", "Mainline", "120107", "Retail"),
                ("wow_classic_era", "Vanilla", "11509", "Classic Era / Hardcore"),
                ("wow_anniversary", "TBC", "20506", "Burning Crusade Classic Anniversary"),
                ("wow_classic", "Mists", "50504", "Mists of Pandaria Classic"),
                ("wowf", "Camelot", "16001", "WoW Forever"),
            ):
                with self.subTest(product=product), patch("sys.stderr", new_callable=io.StringIO):
                    path.write_bytes(package(interface=interface, toc_name=f"Sample_{suffix}.toc"))
                    with patch("sys.stdout", new_callable=io.StringIO) as output:
                        try:
                            audit.main([*args, product])
                        except SystemExit as exc:
                            self.fail(f"Valid package rejected for {product} ({exc})")
                        self.assertIn(name, output.getvalue())
                    # A specific manifest that omits Gazette takes precedence over a valid generic one.
                    bad = f"## Interface: {interface}\n## Version: 1.0.0\nOther.lua"
                    for payload in (package(interface="12345"),
                                    package(interface=interface, extra_tocs=[(f"Sample-{suffix}.toc", bad)])):
                        path.write_bytes(payload)
                        with self.assertRaises(SystemExit):
                            audit.main([*args, product])

    def test_intake_rejects_malformed_and_oversized_packages(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.stderr", new_callable=io.StringIO):
            path = Path(tmp) / "Sample.zip"
            args = ["--verify-zip", str(path)]
            path.write_bytes(self.payload)
            for extra in ([], ["--folder", "Wrong"], ["--folder", "Sample", "--discover"]):
                with self.assertRaises(SystemExit):
                    audit.main(args + extra)
            with patch.object(audit, "MAX_ZIP", len(self.payload) - 1), self.assertRaises(SystemExit):
                audit.main(args + ["--folder", "Sample"])
            path.write_bytes(b"bad")
            with self.assertRaises(SystemExit):
                audit.main(args + ["--folder", "Sample"])

    def test_discovery_skips_all_listed_projects_even_on_new_releases(self):
        projects = [
            project(projectId=i, folder=f"Sample{i}", slug=f"sample-{i}")
            for i in range(1, 2001)
        ]
        projects[0]["status"] = "archived"
        projects[1]["status"] = "review"
        projects[-1]["github"] = self.item["github"]
        del projects[-1]["fileId"]
        initial = json.dumps(projects)
        hits = [
            {
                "id": i,
                "slug": f"renamed-{i}",
                "latestFiles": [dict(self.cf, modId=i, downloadUrl="https://example.com/new.zip")],
            }
            for i in (1, 2, 3, 2000)
        ]
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(directory, "load", return_value=projects),
            patch.object(discovery, "watchlist", return_value=set()),
            patch.object(discovery, "github", return_value={"items": []}) as gh,
            patch.object(audit, "curseforge_get", return_value=hits) as cf,
            patch.object(audit, "fetch_curseforge_zip") as fetch,
            patch.dict("os.environ", CURSEFORGE_API_KEY="test-key"),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            audit.main(["--discover", "--curseforge-discover"])
            self.assertEqual(gh.call_count, 14)
            self.assertTrue(all(call.args[0].startswith("search/") for call in gh.call_args_list))
            cf.assert_called_once()
            self.assertTrue(cf.call_args.args[0].startswith("/v1/mods/search?"))
            fetch.assert_not_called()
            self.assertEqual(json.dumps(projects), initial)
            self.assertEqual(
                {p.name for p in Path(tmp).iterdir()},
                {"report.md", "candidates.json", "curseforge-seen.json", "github-seen.json", "cache-start.txt"},
            )
            self.assertNotIn("sample-2000", (Path(tmp) / "report.md").read_text(encoding="utf-8"))

    def test_discovery_outages_preserve_cache_and_omit_credentials(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(discovery, "github", side_effect=discovery.GitHubError("HTTP 503")),
            patch.object(audit, "curseforge_recent", side_effect=HTTPError("", 403, "test-key", {}, None)),
            patch.dict("os.environ", CURSEFORGE_API_KEY="test-key"),
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            audit.expire_local_cache(datetime.now(timezone.utc).date())
            cache = Path(tmp) / "curseforge-seen.json"
            cache.write_text("[21]")
            with self.assertRaises(SystemExit) as failure:
                audit.main(["--discover", "--curseforge-discover"])
            self.assertEqual(failure.exception.code, 1)
            self.assertIn("Incomplete discovery", (Path(tmp) / "report.md").read_text())
            self.assertEqual(json.loads(cache.read_text()), [21])
            self.assertNotIn("test-key", output.getvalue())
            self.assertIn("GitHub Code query 1 failed (HTTP 503)", output.getvalue())
            self.assertIn("CurseForge API unavailable", output.getvalue())

    def test_no_api_key_skips_curseforge_and_bounds_the_file_cache(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(audit, "curseforge_get") as cf,
            patch.dict("os.environ", CURSEFORGE_API_KEY=""),
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            audit.expire_local_cache(datetime.now(timezone.utc).date())
            cache = Path(tmp) / "curseforge-seen.json"
            cache.write_text(json.dumps(list(range(1, 2003))))
            with self.assertRaises(SystemExit):
                audit.main(["--curseforge-discover"])
            self.assertIn("No active source", output.getvalue())
            self.assertEqual(json.loads(cache.read_text()), list(range(2002, 2, -1)))
            cf.assert_not_called()
            self.assertIn("CURSEFORGE_API_KEY is not configured", output.getvalue())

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

        def respond(endpoint, **kwargs):
            return {"items": results if endpoint.startswith("search/code?") else []}

        with patch.object(discovery, "github", side_effect=respond):
            known = discovery.known_repositories([self.item])
            self.assertEqual(discovery.search(known, [], []), {"user/real": {"Code"}})

    def test_builtin_token_denied_uses_public_search(self):
        def respond(endpoint, **kwargs):
            if endpoint.startswith("search/code?"):
                raise discovery.CodeSearchDenied("HTTP 403")
            hit = {"full_name": "User/Addon", "private": False, "fork": False}
            return {"items": [hit] if "repositories?" in endpoint else []}

        report, errors = [], []
        with (
            patch.object(discovery, "github", side_effect=respond),
            patch.dict("os.environ", DIRECTORY_BUILTIN_TOKEN="true"),
            patch("sys.stdout", new_callable=io.StringIO) as log,
        ):
            self.assertEqual(discovery.search(set(), report, errors), {"user/addon": {"README"}})
        self.assertFalse(errors)
        self.assertIn("Code index denied", str(report))
        self.assertIn("::warning::", log.getvalue())
        with (
            patch.object(discovery, "github", side_effect=respond),
            patch.dict("os.environ", DIRECTORY_BUILTIN_TOKEN="false"),
        ):
            discovery.search(set(), report, errors)
        self.assertIn("HTTP 403", str(errors))

    def test_watchlist_only_resolves_public_unexpired_project_ids(self):
        for row in json.loads(discovery.WATCH.read_text()):
            self.assertEqual(set(row), {"id", "until"})
            self.assertIs(type(row["id"]), int)
        with tempfile.TemporaryDirectory() as tmp:
            watch = Path(tmp) / "watch.json"
            watch.write_text(json.dumps([
                {"id": i, "until": "3000-01-01"} for i in [1, 2, 3, 4]
            ] + [{"id": 5, "until": "2020-01-01"}]))
            repo = dict(id=1, full_name="Team/Addon", private=False, fork=False)
            with (patch.object(discovery, "WATCH", watch),
                  patch.object(discovery, "github", side_effect=[repo, dict(repo, id=2, private=True),
                                dict(repo, id=3, full_name="team/known"), discovery.GitHubError("HTTP 404")]) as get):
                self.assertEqual(discovery.watchlist({"team/known"}), {"team/addon"})
                self.assertEqual([x.args[0] for x in get.call_args_list], [f"repositories/{i}" for i in range(1, 5)])

    def test_release_watch_compares_published_dates_not_api_order(self):
        repo = {"full_name": "User/Addon", "private": False, "fork": False}
        stable = dict(draft=False, published_at="2026-12-03", prerelease=False)
        preview = dict(stable, published_at="2026-12-04", prerelease=True)
        items = [dict(stable, published_at="2026-11-02"), preview,
                 dict(preview, published_at="2026-12-05", draft=True), stable]
        with patch.object(discovery, "github", side_effect=[repo, items]):
            self.assertEqual(discovery.latest_releases("user/addon"), [stable, preview])
        with patch.object(discovery, "github", side_effect=[repo, [stable, dict(preview, published_at="2026-11-04")]]):
            self.assertEqual(discovery.latest_releases("user/addon"), [stable])
        with patch.object(discovery, "github", return_value=dict(repo, private=True)) as gh:
            self.assertIsNone(discovery.latest_releases("user/addon"))
            gh.assert_called_once()

    def test_commits_and_prs_are_independent_case_insensitive_signals(self):
        def respond(endpoint, **kwargs):
            if endpoint.startswith("search/commits?"):
                return {"items": [{
                    "repository": {"full_name": "User/MyAddon", "fork": False, "private": False},
                    "commit": {"message": "Support Addon Gazette"},
                }]}
            if endpoint.startswith("search/issues?"):
                def pr(url, title):
                    return {"repository_url": url, "pull_request": {}, "title": title}
                return {"items": [
                    pr("https://api.github.com/repos/USER/myaddon", "Add GazetteProvider.lua"),
                    pr("https://api.github.com/repos/USER/another", "Unrelated gazette"),
                    pr("https://api.github.com/repos/other/fake?bad", "AddonGazette"),
                    pr("https://example.org/repos/other/fake", "AddonGazette"),
                ]}
            return {"items": []}
        errors = []
        with patch.object(discovery, "github", side_effect=respond):
            results = discovery.search(set(), [], errors)
        self.assertFalse(errors)
        self.assertEqual(results, {"user/myaddon": {"Commits", "PRs"}})

    def test_github_package_scans_all_clients_and_only_live_provider_entries(self):
        for name, interface in [
            ("Mainline", "120107"), ("Classic", "11509"), ("TBC", "20506"),
            ("Mists", "50504"), ("Camelot", "16002"),
        ]:
            entry = f"Sample_{name}.toc"
            payload = package(interface=interface, toc_name=entry)
            self.assertEqual(audit.zip_signal(payload, audit.CLIENTS), "provider found")
            shadow = f"## Interface: {interface}\nOther.lua"
            payload = package(interface=interface, extra_tocs=[(entry, shadow)])
            self.assertIsNone(audit.zip_signal(payload, audit.CLIENTS))
        self.assertEqual(audit.zip_signal(package(entry="## X-AddonGazette: 1"), audit.CLIENTS), "marker only")
        self.assertIsNone(audit.zip_signal(package(entry="# GazetteProvider.lua"), audit.CLIENTS))

    def test_github_zip_cache_reports_same_hit_and_rechecks_replaced_asset(self):
        asset = dict(id=73, state="uploaded", name="Sample.zip", updated_at="first", size=len(self.payload))
        release = dict(prerelease=False, tag_name="v1", assets=[asset])
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(discovery, "latest_releases", return_value=[release]),
            patch.object(discovery, "download", return_value=self.payload) as fetch,
        ):
            for count, current in [(1, "first"), (1, "first"), (2, "second")]:
                asset["updated_at"] = current
                report, errors = [], []
                audit.github_releases({"user/sample"}, {}, report, errors)
                self.assertFalse(errors)
                self.assertIn("provider found", str(report))
                self.assertEqual(fetch.call_count, count)

    def test_release_download_checks_size_digest_and_host(self):
        release = dict(tag_name="v1")
        asset = dict(name="Sample.zip", size=len(self.payload),
                     digest="sha256:" + hashlib.sha256(self.payload).hexdigest())
        with patch.object(discovery, "build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = self.payload
            self.assertEqual(discovery.download("u/addon", release, asset, audit.MAX_ZIP), self.payload)
            for change in (dict(size=42), dict(digest="sha256:wrong"), dict(size=audit.MAX_ZIP + 1)):
                with self.assertRaises(discovery.GitHubError):
                    discovery.download("u/addon", release, dict(asset, **change), audit.MAX_ZIP)
        for url in ["https://example.org/a", "http://github.com/x", "https://github.com@example.org/a"]:
            with self.assertRaises(discovery.GitHubError):
                discovery.ReleaseRedirect().redirect_request(None, None, 302, "", {}, url)

    def test_large_provider_limits_and_commented_registration(self):
        lua = "AddonGazette.Register()\nlocal q = AddonGazettePendingV1"
        big = package(code=" " * (1024 * 1024 + 1) + lua)
        self.assertEqual(audit.zip_signal(big, audit.CLIENTS), "provider found")
        with patch.object(audit, "MAX_TEXT", 512):
            self.assertEqual(audit.zip_signal(big, audit.CLIENTS), "partial scan")
        comments = package(code="-- AddonGazette.Register()\n   -- local q = AddonGazettePendingV1")
        self.assertIsNone(audit.zip_signal(comments, audit.CLIENTS))

    def test_many_client_zips_and_failed_download_retried(self):
        assets = [dict(id=i, state="uploaded", name=f"Sample{i}.zip", updated_at="first",
                       size=len(self.payload)) for i in range(8)]
        release = dict(prerelease=False, tag_name="v1", assets=assets)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(discovery, "latest_releases", return_value=[release]),
            patch.object(discovery, "download", side_effect=[OSError("sensitive")] +
                         [package(entry="Main.lua")] * 6 + [self.payload, self.payload]) as fetch,
        ):
            report, errors = [], []
            audit.github_releases({"user/sample"}, {}, report, errors)
            self.assertEqual(len(errors), 1)
            self.assertNotIn("sensitive", str(errors))
            self.assertIn("asset 7 · provider found", str(report))
            self.assertEqual(fetch.call_count, 8)
            report, errors = [], []
            audit.github_releases({"user/sample"}, {}, report, errors)
            self.assertFalse(errors)
            self.assertEqual(fetch.call_count, 9)
            self.assertIn("asset 0 · provider found", str(report))
            self.assertIn("asset 7 · provider found (cached)", str(report))

    def test_no_curseforge_key_still_runs_github_and_tolerates_malformed_caches(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(discovery, "github", return_value={"items": []}) as gh,
            patch.object(discovery, "watchlist", return_value={"user/fixture"}),
            patch.object(discovery, "latest_releases", return_value=[]) as releases,
            patch.object(audit, "curseforge_recent") as cf,
            patch.dict("os.environ", CURSEFORGE_API_KEY=""),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            audit.expire_local_cache(datetime.now(timezone.utc).date())
            for name in ("github-seen.json", "curseforge-seen.json"):
                (Path(tmp) / name).write_text("{")
            audit.main(["--discover", "--curseforge-discover"])
            self.assertTrue(gh.called)
            self.assertTrue(releases.called)
            cf.assert_not_called()
            contents = (Path(tmp) / "report.md").read_text()
            self.assertIn("Optional source disabled", contents)
            self.assertIn("Invalid GitHub cache", contents)
            self.assertIn("Invalid CurseForge cache", contents)
            self.assertNotIn("Incomplete discovery", contents)

    def test_partial_outage_keeps_working_sources_and_fails_after_reporting(self):
        def respond(endpoint, **kwargs):
            if "commits?" in endpoint:
                raise discovery.GitHubError("rate limit exceeded")
            return {"items": []}

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audit, "OUTPUT", Path(tmp)),
            patch.object(discovery, "github", side_effect=respond),
            patch.object(discovery, "watchlist", return_value={"user/fixture"}),
            patch.object(discovery, "latest_releases", return_value=[]) as releases,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            with self.assertRaises(SystemExit) as failure:
                audit.main(["--discover"])
            self.assertEqual(failure.exception.code, 1)
            self.assertTrue(releases.called)
            contents = (Path(tmp) / "report.md").read_text()
            self.assertIn("GitHub Commits query 1 failed (rate limit exceeded)", contents)
            self.assertIn("GitHub PRs · 4/4", contents)
            self.assertIn("GitHub Code · 4/4", contents)

    def test_cli_retry_sanitizes_errors_and_omits_curseforge_secret(self):
        failure = discovery.subprocess.CompletedProcess([], 1, b"", b"gh: private info (HTTP 503)")
        success = discovery.subprocess.CompletedProcess([], 0, b'{"items":[]}', b"")
        with (
            patch.object(discovery.subprocess, "run", side_effect=[failure, success, failure, failure]) as run,
            patch.object(discovery.time, "sleep"),
            patch.dict("os.environ", CURSEFORGE_API_KEY="secret"),
        ):
            self.assertEqual(discovery.github("search/code?q=test"), {"items": []})
            self.assertNotIn("CURSEFORGE_API_KEY", run.call_args.kwargs["env"])
            with self.assertRaisesRegex(discovery.GitHubError, "^HTTP 503$"):
                discovery.github("search/code?q=test")
            self.assertEqual(run.call_count, 4)

    def test_release_deadline_leaves_a_reportable_error(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit, "OUTPUT", Path(tmp)):
            errors = []
            with patch.object(discovery, "latest_releases") as releases:
                audit.github_releases({"user/sample"}, {}, [], errors, deadline=-1)
                releases.assert_not_called()
            self.assertIn("time budget", str(errors))

    def test_api_rate_limit_waits_for_a_new_search_window_then_stops(self):
        failure = discovery.subprocess.CompletedProcess([], 1, b"", b"gh: rate limit exceeded (HTTP 403)")
        success = discovery.subprocess.CompletedProcess([], 0, b'{"items":[]}', b"")
        with (
            patch.object(discovery.subprocess, "run", side_effect=[failure, success, failure, failure, failure]),
            patch.object(discovery.time, "sleep") as pause,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(discovery.github("search/code?q=test"), {"items": []})
            pause.assert_called_once_with(65)
            with self.assertRaisesRegex(discovery.GitHubError, "rate limit exceeded after retry"):
                discovery.github("search/code?q=test")
            self.assertEqual([call.args[0] for call in pause.call_args_list], [65, 65, 130])

    def test_search_honors_rate_headers_without_printing_them(self):
        def response(status, headers, body=b""):
            output = b"HTTP/2.0 " + str(status).encode() + b"\n" + headers + b"\r\n\r\n" + body
            return discovery.subprocess.CompletedProcess([], int(status != 200), output, b"")
        replies = [
            response(429, b"Retry-After: 71\r\nX-Private: secret"),
            response(403, b"X-RateLimit-Remaining: 0\r\nX-RateLimit-Reset: 1032"),
            response(200, b"Content-Type: application/json", b'{"items":[]}'),
        ]
        with (
            patch.object(discovery.subprocess, "run", side_effect=replies),
            patch.object(discovery.time, "sleep") as sleep,
            patch.object(discovery.time, "time", return_value=1000),
            patch("sys.stdout", new_callable=io.StringIO) as log,
        ):
            self.assertEqual(discovery.github("search/code?q=secret"), {"items": []})
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [72, 34])
            self.assertNotIn("secret", log.getvalue())
            self.assertIn("search/code", log.getvalue())

    def test_long_server_backoff_uses_remaining_scan_budget(self):
        limited = discovery.subprocess.CompletedProcess(
            [], 1, b"HTTP/2.0 429\r\nRetry-After: 210\r\n\r\n", b""
        )
        success = discovery.subprocess.CompletedProcess([], 0, b'{"items":[]}', b"")
        with (
            patch.object(discovery.subprocess, "run", side_effect=[limited, success, limited, limited]) as run,
            patch.object(discovery.time, "sleep") as pause,
            patch.object(discovery.time, "monotonic", return_value=100),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(discovery.github("search/code?q=test", deadline=400), {"items": []})
            with self.assertRaisesRegex(discovery.GitHubError, "time budget"):
                discovery.github("search/code?q=test", deadline=300)
            with self.assertRaisesRegex(discovery.GitHubError, "time budget"):
                discovery.github("search/code?q=test")
            self.assertEqual([call.args[0] for call in pause.call_args_list], [15, 211, 15])
            self.assertEqual(run.call_count, 4)

    def test_search_paces_actions_and_refuses_wait_beyond_deadline(self):
        success = discovery.subprocess.CompletedProcess([], 0, b'{"items":[]}', b"")
        failure = discovery.subprocess.CompletedProcess([], 1, b"", b"gh: rate limit exceeded (HTTP 403)")
        with (
            patch.object(discovery.subprocess, "run", side_effect=[success, failure]) as run,
            patch.object(discovery.time, "sleep") as pause,
            patch.object(discovery.time, "monotonic", return_value=100),
        ):
            discovery.github("search/commits?q=x", deadline=300)
            with self.assertRaisesRegex(discovery.GitHubError, "time budget"):
                discovery.github("search/code?q=x", deadline=150)
            self.assertEqual([call.args[0] for call in pause.call_args_list], [6.5, 15])
            self.assertEqual(run.call_count, 2)
