"""Offline notification and directory draft tests. No GitHub writes."""

import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import directory, discovery_drafts as drafts, discovery_issues as issues


def record(**values):
    digest = values.get("digest", "sha256:" + "1" * 64)
    row = dict(folder="Sample", provider="Core/News.lua", digest=digest, clients=["wowf"],
               name="Sample Addon", author="Maintainer", category="Quests", description="Find quests.",
               version="1.0", checkedOn="2026-12-19", projectId=123, slug="sample",
               github=dict(repository="team/sample", asset="Sample.zip", tag="v1", digest=digest))
    row.update(values)
    if "fileId" in row:
        del row["github"]
    return row


def ticket(number=1, title="Some issue", body="", state="open", user="writer", **fields):
    return dict(number=number, title=title, body=body, state=state, user={"login": user}, assignees=[], **fields)


class Drafts(unittest.TestCase):
    def test_combine_cross_source_clients_and_preserve_distinct_file_identity(self):
        combined = record(clients=["wowf", "wow"])
        same = record(fileId=10)
        era = record(fileId=11, digest="sha256:" + "2" * 64, clients=["wow_classic_era"], version="2")
        group, = drafts.group([combined, era, same, combined], [])
        candidate = drafts.draft(group)
        entry = candidate.entry
        self.assertEqual(directory.validate([entry]), [entry])
        self.assertEqual(entry["status"], "review")
        self.assertEqual(entry["fileId"], 10)
        self.assertIn("github", entry)
        self.assertEqual(entry["flavor"], "WoW Forever")
        self.assertEqual(entry["additionalChecks"][0]["flavors"], ["Retail"])
        self.assertEqual(entry["additionalChecks"][1], {
            "flavors": ["Classic Era / Hardcore"], "fileId": 11, "checkedOn": era["checkedOn"], "version": "2",
        })
        self.assertIn("/gazette check Sample", candidate.body)
        self.assertIn("Sample/Core/News.lua", candidate.body)
        self.assertIn("https://github.com/team/sample/releases/tag/v1", candidate.body)
        self.assertIn("https://www.curseforge.com/wow/addons/sample/files/10", candidate.body)
        self.assertIn("Maintainer", candidate.body)
        self.assertEqual(json.loads(candidate.body.split("```json\n")[1].split("```")[0]), entry)

    def test_unknowns_stay_null_and_untrusted_text_cannot_notify_or_link(self):
        row = record(name="|cffffabcdSample|r", version="@project-version@", category="```\n@team",
                     description="![image](https://bad.invalid)", author="@everyone")
        del row["slug"], row["projectId"]
        candidate = drafts.draft([row])
        self.assertEqual(candidate.title, "[Discovery] New Addon Gazette integration detected – Sample")
        for field in ("version", "category", "description", "slug", "projectId"):
            self.assertIsNone(candidate.entry[field])
        self.assertNotIn("@", candidate.body)
        self.assertNotIn("bad.invalid", candidate.body)
        self.assertIn("Complete the null fields", candidate.body)
        self.assertIn("team (repository owner)", candidate.body)

    def test_malformed_evidence_is_never_posted(self):
        for override in [
            {"slug": "bad/link"}, {"folder": "bad @user"}, {"provider": "../Core.lua"},
            {"clients": ["invalid"]}, {"clients": []}, {"projectId": True}, {"fileId": -1},
            {"unknown": "ignored?"}, {"checkedOn": "2026-02-31"}, {"digest": "invalid"},
            {"github": dict(record()["github"], digest="sha256:" + "0" * 64)},
            {"github": dict(record()["github"], tag="main/../../issue")},
        ]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                drafts.group([record(**override)], [])

    def test_known_projects_and_bundled_examples_get_no_drafts(self):
        row = record()
        for override in ({"projectId": 123}, {"folder": "sAMPLE"}, {"slug": "sample"}):
            known = {"folder": "Another", "projectId": 321, "slug": "another", **override}
            self.assertFalse(drafts.group([row], [known]))
        for override in ({"folder": "AddonGazette"}, {"folder": "GazetteExampleBasic"},
                         {"projectId": 1870178}, {"slug": "addon-gazette"},
                         {"github": dict(row["github"], repository=drafts.REPOSITORY)}):
            self.assertFalse(drafts.group([record(**override)], []))

    def test_enrichment_once_for_unknown_id_only_with_optional_outage(self):
        row = record()
        del row["slug"]
        with patch.object(drafts.discovery_project, "lookup", return_value={"slug": "found"}) as lookup:
            drafts.group([row], [dict(projectId=123)], enrich=True)
            lookup.assert_not_called()
            group, = drafts.group([dict(row), dict(row)], [], enrich=True)
            self.assertEqual(drafts.draft(group).entry["slug"], "found")
            lookup.assert_called_once_with(123)
            lookup.return_value = {}
            group, = drafts.group([row], [], enrich=True)
            self.assertIsNone(drafts.draft(group).entry["slug"])

    def test_transitive_identity_and_conflict(self):
        groups = drafts.group([record(), record(folder="Renamed", slug="sample", projectId=123),
                               record(folder="Renamed", fileId=45)], [])
        self.assertEqual(len(groups), 1)
        candidate = drafts.draft(groups[0])
        self.assertIsNone(candidate.entry["folder"])
        self.assertIn("/gazette check Renamed", candidate.body)
        self.assertIn("/gazette check Sample", candidate.body)
        with self.assertRaises(ValueError):
            drafts.group([record(), record(projectId=124)], [])


class Notifications(unittest.TestCase):
    def setUp(self):
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.root = Path(output.name)
        self.path = self.root / "candidates.json"
        self.path.write_text(json.dumps([record()]))
        self.items, self.comments, self.writes = [], [], []
        self.environment = dict(GITHUB_REPOSITORY=drafts.REPOSITORY, GITHUB_REPOSITORY_ID="1477102888",
                                GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main", GITHUB_SHA="current",
                                GITHUB_EVENT_NAME="schedule", GITHUB_OUTPUT=str(self.root / "outputs"),
                                GITHUB_STEP_SUMMARY=str(self.root / "summary"))
        for mock in (patch.dict(os.environ, self.environment), patch.object(issues, "OUTPUT", self.root),
                     patch.object(issues.gh, "github", side_effect=self.get),
                     patch.object(issues, "post", side_effect=self.post), patch("sys.stdout", new_callable=io.StringIO)):
            mock.start()
            self.addCleanup(mock.stop)

    def publish(self):
        # The privileged job only receives the minimized output of the scanner.
        records = json.loads(self.path.read_text())
        candidates = issues.prepare(records, [], [], set())
        issues.save_notices(self.root / "notifications.json", map(issues.notice, candidates))
        issues.run(True)

    def get(self, endpoint):
        if endpoint == issues.API + "/commits/main":
            return {"sha": "current"}
        if endpoint.startswith(issues.API + "/issues?state=all&"):
            return self.items
        if endpoint.startswith(issues.API + "/issues/comments?"):
            return self.comments
        self.fail(endpoint)

    def post(self, path, payload):
        self.writes.append(path)
        if path == "issues":
            created = ticket(len(self.items) + 1, payload["title"], payload["body"], user="github-actions[bot]")
            created["assignees"] = [{"login": name} for name in payload["assignees"]]
            self.items.append(created)
            return created
        _, number, target = path.split("/")
        item = next(i for i in self.items if i["number"] == int(number))
        if target == "assignees":
            item["assignees"].extend({"login": name} for name in payload["assignees"])
            return item
        self.assertEqual(target, "comments")
        comment = dict(issue_url=f"https://api.github.com/{issues.API}/issues/{number}",
                       user={"login": "github-actions[bot]"}, body=payload["body"])
        self.comments.append(comment)
        return comment

    def test_preview_then_publish_once_across_retries_renames_and_versions(self):
        issues.run()
        self.assertIn("has_candidates=true", (self.root / "outputs").read_text())
        self.assertIn("```json", (self.root / "issue-previews.md").read_text())
        self.assertFalse(self.writes)
        self.publish()
        self.assertEqual(self.items[0]["assignees"], [{"login": "simonjacknine"}])
        self.items[0]["title"] = "Renamed"
        self.path.write_text(json.dumps([record(version="2", folder="Renamed", slug="another", name="New name")]))
        self.publish()
        self.items[0]["state"] = "closed"
        self.items[0]["assignees"] = []
        self.publish()
        self.assertEqual(self.writes, ["issues"])

    def test_public_handoff_and_notices_omit_names_and_evidence_but_local_checklist_survives(self):
        self.publish()
        issues.main([])
        for text in ((self.root / "summary").read_text(), (self.root / "notifications.json").read_text(),
                     json.dumps(self.items), (self.root / "outputs").read_text()):
            for private in ["Sample", "Maintainer", "team/sample", "Core/News", "cf:123", "Find quests."]:
                self.assertNotIn(private, text)
        self.assertEqual(json.loads((self.root / "notifications.json").read_text()), [])
        self.assertFalse((self.root / "issue-previews.md").is_file())
        issues.run()
        details = (self.root / "issue-previews.md").read_text()
        self.assertIn("Core/News.lua", details)
        self.assertIn("issues/1", details)
        self.assertIn(self.items[0]["title"], details)

    def test_legacy_marker_keeps_previously_closed_ticket_suppressed(self):
        self.items = [ticket(42, body="<!-- addon-gazette-discovery:v1 cf:123 -->",
                             state="closed", user="github-actions[bot]")]
        self.publish()
        self.assertFalse(self.writes)

    def test_writer_refuses_duplicate_references(self):
        item = [["a" * 64], ["b" * 64]]
        (self.root / "notifications.json").write_text(json.dumps([item, item]))
        with self.assertRaises(ValueError):
            issues.run(True)
        self.assertFalse(self.writes)

    def test_writer_refuses_cleartext_handoff(self):
        path = self.root / "notifications.json"
        for value in ([record()], [[["folder:sample"], []]], [[["a" * 64], ["name:private"]]]):
            path.write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                issues.run(True)
        self.assertFalse(self.writes)

    def test_exclusions_cover_connected_identities_before_enrichment(self):
        alias = record(folder="Renamed", fileId=10)
        with patch.object(drafts.discovery_project, "lookup") as lookup:
            for key in ("folder:renamed", "repo:team/sample", "cf:123", "slug:sample"):
                first = record()
                del first["slug"]
                self.assertFalse(issues.prepare([first, alias], [], [], {key}))
            lookup.assert_not_called()
        with patch.dict(os.environ, DIRECTORY_EXCLUSIONS="  repo:TEam/Sample\nCF:123"):
            self.assertEqual(drafts.exclusions(), {"repo:team/sample", "cf:123"})
        with patch.dict(os.environ, DIRECTORY_EXCLUSIONS="invalid"), self.assertRaises(ValueError):
            drafts.exclusions()

    def test_tracking_issue_gets_one_comment_per_addon_even_after_replay(self):
        self.items = [ticket(22, "[Directory] Rollout",
                             "- [ ] https://github.com/Team/first/releases\n"
                             "- [ ] https://github.com/team/second/releases")]
        first = record(folder="First", slug="first",
                        github=dict(record()["github"], repository="team/first"))
        second = record(folder="Second", projectId=999, slug="second",
                        github=dict(record()["github"], repository="team/second"))
        self.path.write_text(json.dumps([first, second, first]))
        self.publish()
        self.publish()
        self.assertEqual(self.writes, ["issues/22/assignees", "issues/22/comments", "issues/22/comments"])
        for comment in self.comments:
            self.assertEqual(comment["body"].count("@simonjacknine"), 1)
            self.assertNotIn("```json", comment["body"])
            self.assertNotIn("team/second", comment["body"])

    def test_existing_form_and_closed_title_match_ignore_outreach_and_pull_requests(self):
        self.items = [
            ticket(2, "Unrelated outreach", "https://github.com/team/sample"),
            ticket(3, "[Directory] Sample", pull_request={}),
            ticket(4, "Sample request", "### CurseForge project\nhttps://www.curseforge.com/wow/addons/sample\n"
                   "### Release with Gazette support\nhttps://github.com/team/sample/releases/tag/v1", "closed"),
        ]
        self.publish()
        self.assertEqual(self.writes, [])
        self.items[2]["state"] = "open"
        self.publish()
        self.assertEqual(self.writes, ["issues/4/assignees", "issues/4/comments"])
        self.items[2]["body"] = ""
        self.publish()
        self.assertEqual(len(self.writes), 2)

    def test_unrelated_issue_link_and_other_projects_in_one_repository(self):
        self.items = [ticket(1, "[Directory] Rollout", "Migration https://github.com/team/sample/issues/33")]
        self.publish()
        self.items[1]["state"] = "closed"
        self.path.write_text(json.dumps([record(folder="Second", name="Second", projectId=987, slug="second")]))
        self.publish()
        self.publish()
        self.assertEqual(self.writes, ["issues", "issues"])

    def test_reconcile_lost_response_and_failed_assignment_no_second_issue(self):
        def timeout(path, payload):
            item = self.post(path, payload)
            item["assignees"] = []
            raise issues.gh.GitHubError("Timeout after posting")
        with patch.object(issues, "post", side_effect=timeout), self.assertRaises(issues.gh.GitHubError):
            self.publish()
        self.publish()
        self.publish()
        self.assertEqual(self.writes, ["issues", "issues/1/assignees"])

    def test_writer_rechecks_submissions_that_arrive_after_preview(self):
        issues.run()
        self.assertIn("create", (self.root / "issue-previews.md").read_text())
        path = self.root / "notifications.json"
        issues.save_notices(path, [issues.notice(drafts.draft([record()]))])
        issues.main(["--public"])
        self.assertEqual(len(json.loads(path.read_text())), 1)
        self.items = [ticket(9, "[Directory] Sample Addon", "https://github.com/team/sample/releases")]
        issues.main(["--publish"])
        self.assertEqual(self.writes, ["issues/9/assignees", "issues/9/comments"])

    def test_ambiguous_projects_do_not_block_other_notifications(self):
        other = record(folder="Other", projectId=333, slug="other", name="Other")
        self.path.write_text(json.dumps([record(), record(projectId=456), other]))
        issues.run()
        self.assertIn("conflicting CurseForge identities", (self.root / "issue-previews.md").read_text())
        self.publish()
        self.assertEqual(self.writes, ["issues"])
        self.assertIn(issues.fingerprint("folder:other"), self.items[0]["body"])

    def test_limit_defers_only_excess_notifications_without_duplicates(self):
        other = record(folder="Other", projectId=333, slug="other", name="Other")
        self.path.write_text(json.dumps([record(), other]))
        with patch.object(issues, "LIMIT", 1):
            self.publish()
            self.assertEqual(self.writes, ["issues"])
            self.assertIn("1 sent · 1 deferred", (self.root / "summary").read_text())
            self.publish()
            self.publish()
        self.assertEqual(self.writes, ["issues", "issues"])
        self.assertNotEqual(self.items[0]["title"], self.items[1]["title"])

    def test_lost_comment_response_and_removed_manual_body(self):
        self.items = [ticket(4, "[Directory] Sample", "CurseForge #123")]
        def timeout(path, payload):
            result = self.post(path, payload)
            if path.endswith("comments"):
                raise issues.gh.GitHubError("Lost comment response")
            return result
        with patch.object(issues, "post", side_effect=timeout), self.assertRaises(issues.gh.GitHubError):
            self.publish()
        self.items[0].update(title="Edited", body="")
        self.publish()
        self.assertEqual(self.writes, ["issues/4/assignees", "issues/4/comments"])

    def test_no_post_when_history_not_fully_read(self):
        with patch.object(issues.gh, "github", side_effect=[{"sha": "current"}, [], issues.gh.GitHubError("failed")]):
            with self.assertRaises(issues.gh.GitHubError):
                self.publish()
        self.assertFalse(self.writes)

    def test_all_pages_and_bot_comments_only(self):
        rows = [ticket(i + 1) for i in range(100)]
        forged = dict(issue_url="https://api.github.com/repos/a/b/issues/101",
                      body="<!-- addon-gazette-discovery:v1 cf:123 -->", user={"login": "stranger"})
        with patch.object(issues.gh, "github", side_effect=[rows, [ticket(101)], [forged] * 100,
                                                          [dict(forged, user={"login": "github-actions[bot]"})]]) as get:
            result = issues.history()
        self.assertEqual(result[-1].notified, {"cf:123"})
        self.assertIn("page=2", get.call_args_list[1].args[0])
        self.assertIn("page=2", get.call_args_list[3].args[0])

    def test_no_write_on_dispatch_other_branch_fork_or_old_commit(self):
        for key, value in [("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_EVENT_NAME", "pull_request"),
                           ("GITHUB_REF", "refs/heads/draft"), ("GITHUB_REPOSITORY", "other/addongazette"),
                           ("GITHUB_REPOSITORY_ID", "42"), ("GITHUB_ACTIONS", "false"), ("GITHUB_SHA", "old")]:
            with self.subTest(key=key), patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                self.publish()
        self.assertFalse(self.writes)

    def test_no_candidates_no_api(self):
        self.path.write_text("[]")
        with patch.object(issues.gh, "github") as get:
            issues.run()
            get.assert_not_called()
        self.assertIn("has_candidates=false", (self.root / "outputs").read_text())


class Workflow(unittest.TestCase):
    def test_only_serialized_writer_has_issue_write_and_uses_own_artifact(self):
        source = (directory.SOURCE.parents[1] / ".github/workflows/directory.yml").read_text()
        discover, notify = source.split("\n  notify:")
        self.assertIn("group: directory-review-" + "${{ github.ref }}", discover)
        self.assertIn("cancel-in-progress: false", discover)
        self.assertNotIn("issues: write", discover)
        self.assertIn("issues: write", notify)
        self.assertIn("needs: discover", notify)
        self.assertIn("steps.scan.outputs.scan_complete", discover)
        self.assertIn("needs.discover.outputs.scan_complete == 'true'", notify)
        self.assertIn("github.ref == 'refs/heads/main'", notify)
        self.assertIn("github.event_name == 'schedule' || github.event_name == 'push'", notify)
        self.assertNotIn("secrets.", notify)
        self.assertIn("actions/download-artifact@", notify)
        self.assertIn("--curseforge-discover --public", discover)
        self.assertIn("discovery_issues.py --public", discover)
        self.assertIn("dist/directory-review/notifications.json", discover)
        self.assertTrue(discover.rstrip().endswith("retention-days: 1"))
        for private in ("candidates.json", "issue-previews.md", "-seen.json", "gh run download"):
            self.assertNotIn(private, source)
        self.assertIn("python3 tools/discovery_issues.py --publish", notify)

    def test_write_uses_json_stdin_fixed_endpoint_and_no_retry_or_secret_leak(self):
        error = subprocess.CalledProcessError(1, ["gh"], stderr=b"secret")
        with patch.object(issues.subprocess, "run", side_effect=error) as send:
            with self.assertRaises(issues.gh.GitHubError) as caught:
                issues.post("issues", {"body": "sample"})
        send.assert_called_once()
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(send.call_args.args[0][-3:], ["repos/simonjacknine/addongazette/issues", "--input", "-"])
        self.assertEqual(json.loads(send.call_args.kwargs["input"]), {"body": "sample"})
