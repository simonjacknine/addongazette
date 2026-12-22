"""Offline checks for optional CurseForge project details in discovery issues."""

import json
import unittest
from unittest.mock import patch

from tools import discovery_project as project


DATA = {
    "id": 123, "type": "Addons", "game": "wow",
    "urls": {"curseforge": "https://www.curseforge.com/wow/addons/test-project"},
    "title": "Test Project", "summary": "Track quests.", "description": "<p>Other text</p>",
    "categories": ["Quests & Leveling", "Professions"],
    "members": [{"title": "Contributor", "username": "Other"}, {"title": "Owner", "username": "Creator"}],
}


class DiscoveryProject(unittest.TestCase):
    def setUp(self):
        opener = patch.object(project, "build_opener")
        self.addCleanup(opener.stop)
        self.open = opener.start().return_value.open
        self.response = self.open.return_value.__enter__.return_value
        self.response.status = 200

    def lookup(self, **fields):
        self.response.read.return_value = json.dumps({**DATA, **fields}).encode()
        return project.lookup(123)

    def test_exact_project_only_returns_directory_fields_and_owner(self):
        self.assertEqual(self.lookup(), {
            "slug": "test-project", "name": "Test Project", "description": "Track quests.",
            "author": "Creator", "category": "Quests & Leveling",
        })
        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.cfwidget.com/123")
        self.assertEqual(set(request.headers), {"User-agent"})
        self.assertGreater(self.open.call_args.kwargs["timeout"], 0)
        self.response.read.assert_called_once_with(project.MAX_BYTES + 1)
        self.assertEqual(self.lookup(urls={"project": "https://curseforge.com/wow/addons/test/"})["slug"], "test")

    def test_invalid_input_never_leaves_the_process(self):
        for bad in (True, 0, -1, 2147483648, "123", "https://example.org"):
            self.assertEqual(project.lookup(bad), {})
        self.open.assert_not_called()

    def test_mismatch_and_untrusted_urls_are_rejected(self):
        for fields in ({"id": 124}, {"id": 123.0}, {"game": "minecraft"}, {"type": "Mods"}, {"urls": []}):
            self.assertEqual(self.lookup(**fields), {})
        for url in (None, {}, "http://curseforge.com/wow/addons/demo", "https://curseforge.com.evil/wow/addons/demo",
                    "https://curseforge.com/wow/addons/../demo", "https://curseforge.com/wow/addons/demo/files",
                    "https://curseforge.com/wow/addons/demo?redirect=example"):
            self.assertEqual(self.lookup(urls={"curseforge": url}), {})
        with self.assertRaises(OSError):
            project.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.org")

    def test_unsafe_optional_fields_are_omitted(self):
        self.assertEqual(self.lookup(title="@someone", summary="Hello\nbody", categories=["x" * 33],
                                     members=[{"title": "Owner", "username": "@someone"}]),
                         {"slug": "test-project"})
        self.assertEqual(self.lookup(title=None, summary="[link](https://example.org)", categories={},
                                     members=[None, {"title": "Contributor", "username": "Other"}]),
                         {"slug": "test-project"})

    def test_outage_and_bad_responses_leave_metadata_for_review(self):
        for value in (b"[]", b"{", b"null"):
            self.response.read.return_value = value
            self.assertEqual(project.lookup(123), {})
        with patch.object(project, "MAX_BYTES", 5):
            self.assertEqual(self.lookup(), {})
        for status in (202, 403, 429, 503):
            self.response.status = status
            self.assertEqual(self.lookup(), {})
        self.open.side_effect = TimeoutError("timeout")
        self.assertEqual(project.lookup(123), {})
