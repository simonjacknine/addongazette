"""Offline tests for the directory's all-project download counter."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import directory
from tools import directory_downloads as downloads


def snapshot(counts, day="2026-12-10"):
    return {"checkedOn": day, "projects": counts}


class DirectoryDownloads(unittest.TestCase):
    def test_partial_snapshot_keeps_valid_counts_without_a_total(self):
        data = snapshot({"2": 14, "3": 0, "4": False, "5": -5, "6": 800})
        self.assertEqual(downloads.summarize(data, [2, 3, 4, 5, 7]), ({2: 14, 3: 0}, None))
        self.assertEqual(downloads.summarize(data, [2, 3]), ({2: 14, 3: 0}, 14))
        self.assertEqual(downloads.summarize(None, [2, 3]), ({}, None))

    def test_only_requested_projects_count_once_and_zero_is_valid(self):
        data = snapshot({"2": 14, "3": 0, "4": 90})
        self.assertEqual(downloads.total(data, iter([2, 2, 3])), 14)
        self.assertEqual(downloads.total(data, [3]), 0)
        self.assertEqual(downloads.total(data, []), 0)

    def test_incomplete_or_invalid_snapshots_never_produce_a_total(self):
        for data in (
            None, [], {}, snapshot([]),
            snapshot({"2": 1}, "2026-02-29"), snapshot({"3": 5}),
            *(snapshot({"2": n}) for n in (False, None, -1, 0.1, "10")),
        ):
            with self.subTest(data=data):
                self.assertIsNone(downloads.total(data, [2]))

    def test_fetch_checks_http_size_identity_and_project_lifetime_total(self):
        with patch.object(downloads, "HTTPSConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"id":2,"downloads":{"total":17,"monthly":1}}'
            self.assertEqual(downloads.fetch(2), 17)
            self.assertEqual(connect.call_args.args[0], "api.cfwidget.com")
            self.assertGreater(connect.call_args.kwargs["timeout"], 0)
            self.assertEqual(connect.return_value.request.call_args.args[:2], ("GET", "/2"))
            self.assertEqual(response.read.call_args.args, (downloads.MAX_BYTES + 1,))
            for body in (
                b'{"id":3,"downloads":{"total":17}}',
                b'{"id":2,"downloads":{"total":false}}',
                b'{"id":2,"downloads":{"total":17}}' + b" " * downloads.MAX_BYTES,
            ):
                response.read.return_value = body
                with self.assertRaises(ValueError):
                    downloads.fetch(2)
            response.status = 503
            with self.assertRaises(OSError):
                downloads.fetch(2)

    def test_queued_project_is_retried_only_once(self):
        with patch.object(downloads, "sleep"), patch.object(downloads, "request_project") as request:
            request.side_effect = [None, {"id": 2, "downloads": {"total": 0}}, None, None]
            self.assertEqual(downloads.fetch(2), 0)
            with self.assertRaises(ValueError):
                downloads.fetch(2)
            self.assertEqual(request.call_count, 4)


class DownloadRefresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name)
        self.seed = source / "downloads.json"
        self.previous = source / "previous.json"
        self.original = json.dumps(snapshot({"2": 1, "3": 2}))
        self.seed.write_text(self.original)
        projects = [
            {"projectId": i, "status": state}
            for i, state in enumerate(("archived", "review", "verified", "verified"))
        ]
        for stub in (
            patch.object(directory, "SOURCE", source),
            patch.object(directory, "load", return_value=projects),
        ):
            stub.start()
            self.addCleanup(stub.stop)

    def run_refresh(self, fetch):
        with (
            patch.object(downloads, "fetch", side_effect=fetch),
            patch("sys.stderr", new_callable=io.StringIO) as log,
        ):
            downloads.main(["--previous", str(self.previous)])
            return log.getvalue()

    def test_success_updates_verified_projects_only(self):
        self.assertFalse(self.run_refresh({2: 100, 3: 0}.__getitem__))
        data = downloads.read_snapshot(self.seed)
        self.assertEqual(data["projects"], {"2": 100, "3": 0})
        self.assertEqual(downloads.total(data, [2, 3]), 100)

    def test_on_failure_only_reuse_newer_complete_data(self):
        def partial(project_id):
            if project_id == 3:
                raise OSError("sensitive exception details")
            return 500

        for previous in (
            None, "bad JSON",
            snapshot({"2": 7, "3": 8}, "2026-12-09"),
            snapshot({"2": 7}, "2026-12-11"),
            snapshot({"2": 7, "3": -1}, "2026-12-11"),
        ):
            with self.subTest(previous=previous):
                if previous is not None:
                    self.previous.write_text(previous if isinstance(previous, str) else json.dumps(previous))
                warning = self.run_refresh(partial)
                self.assertIn("warning", warning.lower())
                self.assertNotIn("sensitive", warning)
                self.assertEqual(self.seed.read_text(), self.original)
        good = snapshot({"2": 7, "3": 8}, "2026-12-11")
        self.previous.write_text(json.dumps(good))
        self.assertIn("warning", self.run_refresh(partial).lower())
        self.assertEqual(downloads.read_snapshot(self.seed), good)
