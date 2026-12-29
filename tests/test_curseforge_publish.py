"""Exercise the release workflow offline, including its one-way upload boundary."""

import hashlib
import io
import os
import unittest
import zipfile
from unittest.mock import patch

from tools import publish_curseforge as pub


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.tag = "v1.2.3"
        self.sha = "a" * 40
        self.env = {
            "GITHUB_REPOSITORY": "simonjacknine/addongazette",
            "GITHUB_REPOSITORY_ID": "1477102888",
            "GITHUB_SHA": self.sha,
            "GITHUB_REF": "refs/tags/" + self.tag,
            "GITHUB_EVENT_NAME": "release",
            "RELEASE_ID": "77",
            "CURSEFORGE_ENABLED": "true",
            "CURSEFORGE_PROJECT_ID": "1870178",
            "CF_API_TOKEN": "test-token",
        }
        self.files = {
            "AddonGazette/AddonGazette.toc": (
                b"## Version: 1.2.3\n## Interface: 120107,11509, 20506, 50504, 16001\nGazetteProvider.lua\n"
            ),
            "AddonGazette/GazetteProvider.lua": b"-- provider\n",
            "AddonGazette/Media/AddonGazette.tga": b"\x00\r\n\xff",
            "AddonGazette/LICENSE": b"MIT\n",
        }
        self.tree = self.source_tree()
        self.asset = {"name": "AddonGazette-1.2.3.zip", "id": 55, "state": "uploaded"}
        self.package()
        self.release = {
            "id": 77,
            "draft": False,
            "prerelease": False,
            "tag_name": self.tag,
            "body": "## Neu\n- Übersicht",
            "assets": [self.asset],
        }
        # Version IDs are assigned by CurseForge, independently of client type and interface.
        self.versions = [
            {"name": "1.60.1", "id": 123, "gameVersionTypeID": 88568},
            {"name": "12.1.7", "id": 456, "gameVersionTypeID": 517},
            {"name": "2.5.6", "id": 789, "gameVersionTypeID": 73246},
            {"name": "5.5.4", "id": 321, "gameVersionTypeID": 79434},
            {"name": "1.15.9", "id": 654, "gameVersionTypeID": 67408},
            {"name": "12.1.7", "id": 999, "gameVersionTypeID": 90000},
        ]
        self.previous_refs = []
        self.writes = []
        self.reserved = False
        for mock in (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(pub, "github", side_effect=self.github),
            patch.object(pub, "curseforge", side_effect=self.curseforge),
            patch.object(pub, "report"),
            patch.object(pub.time, "sleep"),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def source_tree(self):
        return {
            "truncated": False,
            "tree": [
                {
                    "path": "LICENSE" if name.endswith("/LICENSE") else name,
                    "mode": "100644",
                    "sha": hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest(),
                }
                for name, content in self.files.items()
            ],
        }

    def package(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            for name, data in self.files.items():
                archive.writestr(
                    name, data if name.endswith(".tga") else data.replace(b"\n", b"\r\n")
                )
        self.data = output.getvalue()
        self.asset.update(
            size=len(self.data), digest="sha256:" + hashlib.sha256(self.data).hexdigest()
        )

    def github(self, path, *args, binary=False):
        if path == f"git/matching-refs/tags/curseforge/{self.tag}/":
            return self.previous_refs
        if path == "git/refs":
            self.assertEqual(
                args,
                (
                    "--method",
                    "POST",
                    "-f",
                    f"ref=refs/tags/curseforge/{self.tag}/All",
                    "-f",
                    f"sha={self.sha}",
                ),
            )
            if self.reserved:
                raise pub.PublishError("Ref exists")
            self.reserved = True
            return {}
        self.assertEqual(binary, path == "releases/assets/55")
        return {
            f"releases/tags/{self.tag}": self.release,
            f"commits/refs/tags/{self.tag}": {"sha": self.sha},
            f"git/trees/{self.sha}?recursive=1": self.tree,
            "releases/assets/55": self.data,
        }[path]

    def curseforge(self, path, data=None, content_type=None):
        if path == "/game/versions":
            return self.versions
        self.assertTrue(self.reserved)
        self.assertEqual(path, "/projects/1870178/upload-file")
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))
        self.writes.append(data)
        return {"id": 812}

    def test_published_release_sends_exact_zip_and_markdown_only_once(self):
        pub.run(self.tag, publish=True)
        pub.report.assert_called_with(
            "CurseForge accepted **AddonGazette-1.2.3.zip** with file ID **812**."
        )
        with self.assertRaisesRegex(pub.PublishError, "reserve"):
            pub.run(self.tag, publish=True)
        self.assertEqual(len(self.writes), 1)
        payload = self.writes[0]
        self.assertIn(self.data, payload)
        self.assertIn(b'filename="AddonGazette-1.2.3.zip"', payload)
        self.assertIn(b'"gameVersions": [654, 789, 321, 123, 456]', payload)
        self.assertIn(b'"changelogType": "markdown"', payload)
        self.assertIn("Übersicht".encode(), payload)

    def test_manual_validation_does_not_reserve_or_upload(self):
        os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"
        pub.run(self.tag)
        pub.curseforge.assert_called_once_with("/game/versions")
        with self.assertRaises(pub.PublishError):
            pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)

    def test_enable_flag_matches_github_actions_case_insensitive_comparison(self):
        os.environ["CURSEFORGE_ENABLED"] = "TRUE"
        pub.run(self.tag)
        pub.report.assert_called_with(
            "Dry run only. No reservation or upload. Automatic publishing enabled: True."
        )
        self.assertFalse(self.reserved)
        pub.run(self.tag, publish=True)
        self.assertEqual(len(self.writes), 1)

    def test_manual_history_and_unsafe_inputs_are_not_published(self):
        for tag in ("v1.0.0", "v1.1.0", "v1.2.3-rc1", "v1.2.3\n", "--help", "../v1.2.3"):
            with self.subTest(tag=tag), self.assertRaises(pub.PublishError):
                pub.run(tag, publish=True)
        pub.github.assert_not_called()
        pub.curseforge.assert_not_called()

    def test_wrong_project_fork_disabled_missing_token_stale_release_or_moved_tag(self):
        for key, value in {
            "CURSEFORGE_ENABLED": "false",
            "CURSEFORGE_PROJECT_ID": "1867422",
            "CF_API_TOKEN": "",
            "GITHUB_REPOSITORY_ID": "1",
            "GITHUB_REPOSITORY": "fork/addongazette",
            "GITHUB_SHA": "b" * 40,
            "GITHUB_REF": "refs/heads/main",
            "RELEASE_ID": "9",
        }.items():
            with (
                self.subTest(key=key),
                patch.dict(os.environ, {key: value}),
                self.assertRaises(pub.PublishError),
            ):
                pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)
        pub.curseforge.assert_not_called()

    def test_drafts_prereleases_incomplete_assets_and_empty_notes(self):
        for changes in (
            {"draft": True},
            {"prerelease": True},
            {"body": " "},
            {"assets": []},
            {"tag_name": "v1.0.0"},
        ):
            with (
                self.subTest(changes=changes),
                patch.dict(self.release, changes),
                self.assertRaises(pub.PublishError),
            ):
                pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)
        pub.curseforge.assert_not_called()

    def test_wrong_digest_changed_content_or_extra_file_stops_upload(self):
        self.asset["digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(pub.PublishError, "SHA-256"):
            pub.run(self.tag, publish=True)
        self.files["AddonGazette/GazetteProvider.lua"] = b"-- replaced"
        self.package()
        with self.assertRaisesRegex(pub.PublishError, "differs from the release commit"):
            pub.run(self.tag, publish=True)
        self.files["../other.lua"] = b""
        self.package()
        with self.assertRaisesRegex(pub.PublishError, "file list"):
            pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)

    def test_matching_source_still_requires_right_toc_version_flavor_and_provider(self):
        toc = "AddonGazette/AddonGazette.toc"
        original = self.files[toc]
        for field in (b"1.2.3", b"16001", b"GazetteProvider.lua"):
            self.files[toc] = original.replace(field, b"wrong")
            self.tree = self.source_tree()
            self.package()
            with self.subTest(field=field), self.assertRaises(pub.PublishError):
                pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)

    def test_hotfix_keeps_numeric_toc(self):
        self.tag += "-hotfix"
        self.release["tag_name"] = self.tag
        self.asset["name"] = "AddonGazette-1.2.3-hotfix.zip"
        os.environ["GITHUB_REF"] = "refs/tags/" + self.tag
        pub.run(self.tag, publish=True)
        self.assertIn(b'filename="AddonGazette-1.2.3-hotfix.zip"', self.writes[0])

    def test_wrong_flavor_ambiguous_missing_or_reused_version_id_aborts_before_reservation(self):
        original = self.versions
        for rows in (
            original[1:], original[:1] + original[2:], original + [original[1]],
            *([dict(original[0], id=value)] + original[1:] for value in (0, -1, True, "123", 456)),
            [dict(original[0], gameVersionTypeID=67408)] + original[1:],
        ):
            self.versions = rows
            with self.subTest(rows=rows), self.assertRaises(pub.PublishError):
                pub.run(self.tag, publish=True)
            self.assertFalse(self.reserved)
            self.assertFalse(self.writes)

    def test_rejects_repeated_missing_unknown_or_malformed_interfaces(self):
        toc = "AddonGazette/AddonGazette.toc"
        original = self.files[toc]
        for replacement in (b"", b"11509,", b"123456,", b"120107,120107,", b"120107,,",
                            b"120107,\n## Interface: ", b"16001\n## interface: 120107,"):
            self.files[toc] = original.replace(b"120107,", replacement)
            self.tree = self.source_tree()
            self.package()
            with self.subTest(value=replacement), self.assertRaisesRegex(pub.PublishError, "Interface"):
                pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)
        pub.curseforge.assert_not_called()

    def test_existing_forever_reservation_blocks_universal_upload(self):
        self.previous_refs = [{"ref": f"refs/tags/curseforge/{self.tag}/Forever"}]
        with self.assertRaisesRegex(pub.PublishError, "reserve"):
            pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)
        self.assertFalse(self.writes)

    def test_versions_only_needs_no_release_and_performs_no_writes(self):
        pub.run("", publish=False)
        pub.github.assert_not_called()
        pub.curseforge.assert_called_once_with("/game/versions")
        self.assertFalse(self.writes)
        with self.assertRaises(pub.PublishError):
            pub.run("", publish=True)

    def test_legacy_release_is_still_available_for_read_only_validation(self):
        self.tag = "v1.1.1"
        self.release["tag_name"] = self.tag
        self.asset["name"] = "AddonGazette-1.1.1.zip"
        self.files["AddonGazette/AddonGazette.toc"] = b"## Version: 1.1.1\n## Interface: 16001\nGazetteProvider.lua\n"
        self.tree = self.source_tree()
        self.package()
        self.versions = self.versions[:1]
        pub.run(self.tag)
        os.environ["GITHUB_REF"] = "refs/tags/" + self.tag
        with self.assertRaises(pub.PublishError):
            pub.run(self.tag, publish=True)
        self.assertFalse(self.reserved)

    def test_uncertain_upload_keeps_reservation_without_retrying(self):
        pub.curseforge.side_effect = [self.versions, pub.PublishError("Timeout")]
        with self.assertRaisesRegex(pub.PublishError, "Timeout"):
            pub.run(self.tag, publish=True)
        self.assertTrue(self.reserved)
        self.assertEqual(pub.curseforge.call_count, 2)
        pub.curseforge.side_effect = self.curseforge
        with self.assertRaisesRegex(pub.PublishError, "reserve"):
            pub.run(self.tag, publish=True)
        self.assertEqual(self.writes, [])
