"""Public GitHub discovery. Only validated identifiers enter URLs and reports."""

import hashlib
import json
import os
import re
import subprocess
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from . import directory
else:
    import directory


class GitHubError(Exception):
    """Only locally generated diagnostics are safe to show in the job summary."""


class CodeSearchDenied(GitHubError):
    """The built-in Actions token may lack access to the code index."""


class SearchLimit(GitHubError):
    """Search throttling or a depleted search budget, distinct from a failed API call."""


def api_response(output):
    """Split gh --include output without logging request or response data."""
    if not output.startswith(b"HTTP/"):
        return {}, output
    parts = re.split(rb"\r?\n\r?\n", output, maxsplit=1)
    head, body = parts if len(parts) == 2 else (output, b"")
    headers = {}
    for line in head.splitlines()[1:]:
        key, _, value = line.partition(b":")
        if value.strip().isdigit() and len(value.strip()) <= 12:
            headers[key.lower()] = int(value)
    return headers, body


def rate_delay(headers, attempt):
    # Respect the server's clock window and allow for rounding to whole seconds.
    if b"retry-after" in headers:
        return headers[b"retry-after"] + 1
    if headers.get(b"x-ratelimit-remaining") == 0:
        remaining = headers.get(b"x-ratelimit-reset", 0) - int(time.time())
        if remaining > 0:
            return remaining + 2
    return 65 * (2 ** attempt)


def github(endpoint, *, deadline=None):
    """Pace search separately from release metadata. Never echo CLI output."""
    env = os.environ.copy()
    env.pop("CURSEFORGE_API_KEY", None)
    env.pop("DIRECTORY_EXCLUSIONS", None)
    search = endpoint.startswith("search/")
    category = endpoint.partition("?")[0] if search else "release metadata"
    if search and deadline is not None:
        # Keep general search below 10 requests/minute and spread out the code index.
        spacing = 15 if category == "search/code" else 6.5
        if time.monotonic() + spacing >= deadline:
            raise SearchLimit("time budget exceeded")
        time.sleep(spacing)
    max_retries = 2 if search else 1
    for attempt in range(max_retries + 1):
        try:
            result = subprocess.run(
                ["gh", "api", "--include", "--method", "GET", endpoint], capture_output=True,
                timeout=20, env=env,
            )
        except subprocess.TimeoutExpired:
            reason = "request timed out"
        except OSError:
            raise GitHubError("GitHub CLI unavailable") from None
        else:
            headers, body = api_response(result.stdout)
            if result.returncode == 0:
                try:
                    data = json.loads(body)
                except ValueError:
                    raise GitHubError("invalid JSON response") from None
                if not isinstance(data, (dict, list)):
                    raise GitHubError("unexpected response")
                if not isinstance(data, dict) or not data.get("incomplete_results"):
                    return data
                reason = "incomplete search results"
            else:
                status = re.search(rb"HTTP(?:/[0-9.]+)? (\d{3})", result.stderr)
                if not status:
                    status = re.match(rb"HTTP/[0-9.]+ (\d{3})", result.stdout)
                code = int(status[1]) if status else None
                if (code == 429 or b"rate limit" in result.stderr.lower()
                        or code == 403 and (b"retry-after" in headers or headers.get(b"x-ratelimit-remaining") == 0)):
                    if attempt == max_retries:
                        raise SearchLimit("rate limit exceeded after retry")
                    delay = rate_delay(headers, attempt)
                    # A scheduled scan has a shared deadline. Keep the standalone
                    # cap only when there is no overall budget for the caller.
                    if ((deadline is None and delay > 180)
                            or (deadline is not None and time.monotonic() + delay >= deadline)):
                        raise SearchLimit("rate limit wait exceeds time budget")
                    print(f"GitHub {category} rate limit. Retrying in {delay} seconds.", flush=True)
                    time.sleep(delay)
                    continue
                if code == 403 and category == "search/code" and (
                    b"not accessible by integration" in result.stderr.lower()
                ):
                    raise CodeSearchDenied("HTTP 403 for the Actions integration")
                reason = f"HTTP {code}" if code else "GitHub CLI request failed"
                if code and code < 500:
                    raise GitHubError(reason)
        if attempt:
            break
        time.sleep(2)
    raise GitHubError(reason)


def known_repositories(projects):
    known = {"simonjacknine/addongazette"}
    known.update(record["github"]["repository"].lower() for p in projects
                 for _, record in directory.checks(p) if "github" in record)
    return known


WATCH = Path(__file__).with_name("directory_watch.json")


def watchlist(known):
    """Resolve unexpired public project IDs for this run only."""
    today = datetime.now(timezone.utc).date()
    watch = set()
    for entry in json.loads(WATCH.read_text(encoding="utf-8")):
        project_id = entry["id"]
        if type(project_id) is not int or project_id <= 0:
            raise ValueError("Invalid watch project ID")
        if date.fromisoformat(entry["until"]) <= today:
            continue
        try:
            repo = github(f"repositories/{project_id}")
        except GitHubError as exc:
            if str(exc) == "HTTP 404":
                continue
            raise
        if repo["id"] == project_id and eligible(repo):
            name = repo["full_name"].lower()
            if name not in known:
                watch.add(name)
    return watch


def eligible(repo):
    return (repo["private"] is False and repo["fork"] is False and not repo.get("archived")
            and re.fullmatch(directory.REPO, repo["full_name"]))


def candidate(kind, hit):
    if kind in {"issues", "commits"}:
        text = (hit["title"] + " " + (hit.get("body") or "")
                if kind == "issues" else hit["commit"]["message"])
        if not re.search(r"addon[-_ ]?gazette|gazetteprovider", text, re.I):
            return None
    if kind == "issues":
        # Search returns only a repo URL. Verify visibility and fork status before reporting.
        match = re.fullmatch(r"https://api\.github\.com/repos/(" + directory.REPO + ")", hit["repository_url"])
        return match[1] if match and "pull_request" in hit else None
    if kind == "code" and re.search(
        r"(^|/)(examples?|tests?|demo|fixtures?)/", hit["path"], re.I
    ):
        return None
    repo = hit if kind == "repositories" else hit["repository"]
    if eligible(repo):
        return repo["full_name"]
    return None


def search(known, report, errors, deadline=None, *, deferred=None, coverage=None):
    """Keep good results. Only callers that can defer publication may tolerate code limits."""
    since = (datetime.now(timezone.utc) - timedelta(days=30)).date()
    terms = ['"Addon Gazette"', '"AddonGazette"', '"simonjacknine/addongazette"', '"GazetteProvider.lua"']
    sources = {
        "commits": ("Commits", [
            f"{term} committer-date:>={since} is:public" for term in terms
        ]),
        "issues": ("PRs", [
            f"{term} is:pr in:title,body updated:>={since} is:public" for term in terms
        ]),
        "repositories": ("README", [
            '"Addon Gazette" in:readme language:Lua is:public',
            '"AddonGazette" in:readme is:public',
        ]),
        "code": ("Code", [
            '"AddonGazettePendingV1" extension:lua is:public',
            '"X-AddonGazette" extension:toc is:public',
            '"simonjacknine/addongazette" extension:yml is:public',
            '"simonjacknine/addongazette" extension:yaml is:public',
        ]),
    }
    found = {}
    for kind, (label, queries) in sources.items():
        # Bound the optional index independently. Reserve at least three
        # minutes of the shared window for release and package inspection.
        stop = deadline
        if kind == "code" and deadline is not None:
            stop = min(deadline - 3 * 60, time.monotonic() + 4 * 60)
        completed = 0
        for query in queries:
            try:
                if stop is not None and time.monotonic() >= stop:
                    raise SearchLimit("time budget exceeded")
                endpoint = "search/" + kind + "?" + urlencode({"q": query, "per_page": 100})
                data = github(endpoint, deadline=stop)
                if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                    raise GitHubError("missing search results")
                for hit in data["items"]:
                    name = candidate(kind, hit)
                    if name and name.lower() not in known:
                        found.setdefault(name.lower(), set()).add(label)
                completed += 1
            except (GitHubError, KeyError, TypeError) as exc:
                if kind == "code" and isinstance(exc, SearchLimit) and deferred is not None:
                    deferred.append(f"GitHub code search paused at query {completed + 1} ({exc}).")
                    break
                if isinstance(exc, CodeSearchDenied) and os.getenv("DIRECTORY_BUILTIN_TOKEN") == "true":
                    print("::warning::GitHub code search denied to the Actions token. Public metadata search remains enabled.")
                    report.append("- Code index denied to the Actions token (HTTP 403). "
                                  "Using public metadata. Set DIRECTORY_GITHUB_TOKEN to enable code search.")
                    break
                reason = str(exc) if isinstance(exc, GitHubError) else "invalid search result"
                errors.append(f"GitHub {label} query {completed + 1} failed ({reason}).")
                break
        line = f"- GitHub {label} · {completed}/{len(queries)} queries complete"
        report.append(line)
        if coverage is not None:
            coverage.append(line)
    return found


def latest_releases(name):
    """Select by publication date. A new preview must not hide a stable build."""
    repo = github(f"repos/{name}")
    if not eligible(repo) or repo["full_name"].lower() != name:
        return None
    data = github(f"repos/{name}/releases?per_page=30")
    if not isinstance(data, list):
        raise GitHubError("missing release list")
    published = [r for r in data if not r["draft"] and r["published_at"]]
    stable = max((r for r in published if not r["prerelease"]),
                 key=lambda r: r["published_at"], default=None)
    latest = max(published, key=lambda r: r["published_at"], default=None)
    selected = [stable] if stable else []
    if latest and latest["prerelease"]:
        selected.append(latest)
    return selected


def release_link(name, release):
    tag = release["tag_name"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}", tag):
        return f"[release](https://github.com/{name}/releases)"
    return f"[{tag}](https://github.com/{name}/releases/tag/{quote(tag)})"


class ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != "https" or parsed.netloc not in {
            "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        }:
            raise GitHubError("unexpected release download host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def asset_key(repo, asset):
    # Invalidate cached misses when provider detection changes, and recheck replaced assets.
    identity = [3, repo, asset["id"], asset["size"], asset["updated_at"], asset.get("digest")]
    return hashlib.sha256(json.dumps(identity).encode()).hexdigest()


def download(repo, release, asset, limit):
    """Use only the public GitHub download, with no API credentials."""
    tag, filename = release["tag_name"], asset["name"]
    if not (0 < asset["size"] <= limit and tag not in ("", ".", "..")
            and "/" not in filename and "\\" not in filename):
        raise GitHubError("invalid release asset")
    url = f"https://github.com/{repo}/releases/download/{quote(tag, safe='')}/{quote(filename, safe='')}"
    request = Request(url, headers={"User-Agent": "AddonGazette-directory/1.0"})
    with build_opener(ReleaseRedirect()).open(request, timeout=20) as response:
        payload = response.read(limit + 1)
    if len(payload) != asset["size"]:
        raise GitHubError("download size mismatch")
    digest = "sha256:" + hashlib.sha256(payload).hexdigest()
    if asset.get("digest") and digest != asset["digest"]:
        raise GitHubError("SHA-256 mismatch")
    return payload
