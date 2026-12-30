"""Find unlisted integrations or inspect one local game ZIP without executing addon code."""

import argparse
import hashlib
import io
import json
import os
import re
import time
import zipfile
import zlib
from datetime import date, datetime, timezone
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from . import directory, discovery_drafts, discovery_issues, github_discovery
else:
    import directory
    import discovery_drafts
    import discovery_issues
    import github_discovery

OUTPUT = directory.SOURCE.parents[1] / "dist/directory-review"
MAX_ZIP = 32 * 1024 * 1024
MAX_TEXT = 8 * 1024 * 1024
AGENT = "AddonGazette-directory/1.0"
CLIENTS = {client.product: client for client in directory.CLIENTS}
TOC_SUFFIXES = {
    "wow": ("Mainline",),
    "wow_classic_era": ("Vanilla", "Classic"),
    "wow_anniversary": ("TBC", "BCC"),
    "wow_classic": ("Mists",),
    "wowf": ("Camelot",),
}
UNAVAILABLE = (OSError, HTTPException, KeyError, ValueError, TypeError)


class Review(Exception):
    """A permanent discrepancy needs a maintainer decision."""


def check(condition, reason):
    if not condition:
        raise Review(reason)


def curseforge_get(path, key):
    # Never forward an API key to a redirected host or a public download.
    conn = HTTPSConnection("api.curseforge.com", timeout=20)
    try:
        conn.request(
            "GET",
            path,
            headers={"x-api-key": key, "User-Agent": AGENT},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise OSError("CurseForge API unavailable")
        return json.loads(response.read(MAX_TEXT))["data"]
    finally:
        conn.close()


def curseforge_recent(key):
    params = urlencode(dict(gameId=1, gameVersionTypeId=88568, sortField=3, sortOrder="desc", pageSize=30))
    return curseforge_get("/v1/mods/search?" + params, key)[:30]


def forge_cdn(url):
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc in {
        "mediafilez.forgecdn.net", "media.forgecdn.net", "edge.forgecdn.net",
    } and parsed.path.startswith("/files/"))


class ForgeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not forge_cdn(newurl):
            raise OSError("Unrecognized CurseForge download host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_curseforge_zip(url):
    if not forge_cdn(url):
        raise OSError("Unrecognized CurseForge download host")
    opener = build_opener(ForgeRedirect())
    with opener.open(Request(url, headers={"User-Agent": AGENT}), timeout=8) as response:
        payload = response.read(MAX_ZIP + 1)
    if len(payload) > MAX_ZIP:
        raise OSError("Zip exceeds the download limit")
    return payload


def zip_index(archive):
    """Detect path aliases before selecting a flavor or reading source files."""
    entries = archive.infolist()
    index = {entry.filename.replace("\\", "/").casefold(): entry for entry in entries}
    check(len(index) == len(entries), "ZIP has duplicate entry paths")
    return index


def client_toc(index, folder, product):
    """Prefer a client-specific BigWigs manifest over the generic fallback."""
    stem = f"{folder}/{folder}"
    variants = [f"{stem}{sep}{suffix}.toc" for suffix in TOC_SUFFIXES[product] for sep in ("_", "-")]
    matches = [path for path in variants if path.casefold() in index]
    check(len(matches) <= 1, f"Ambiguous {CLIENTS[product].name} manifests")
    return matches[0] if matches else stem + ".toc"


def curseforge_zip_signal(payload):
    return zip_signal(payload, ("wowf",))


def zip_signal(payload, products):
    return scan_zip(payload, products)[0]


# Match an indexed queue as one token before its key can be stripped as a
# string. Strings and comments starting earlier still consume the entire example.
LUA_SCAN_TOKENS = re.compile(
    r"(?:--)?\[(=*)\[.*?(?:\]\1\]|\Z)|--[^\r\n]*"
    r'|"[^"\\]*(?:\\.[^"\\]*)*(?:"|\\?\Z)'
    r"|'[^'\\]*(?:\\.[^'\\]*)*(?:'|\\?\Z)"
    r"""|(?P<queue>(?<![\w.:])_G\s*\[\s*(?:"AddonGazettePendingV1"|'AddonGazettePendingV1')\s*\])""", re.S,
)


def has_provider(lua):
    if "AddonGazettePendingV1" not in lua:
        return False
    code = LUA_SCAN_TOKENS.sub(lambda match: " AddonGazettePendingV1 " if match["queue"] else " ", lua)
    if not re.search(r"\bAddonGazettePendingV1\b", code):
        return False
    code = re.sub(r"\bfunction\s+[\w.]+\.Register\s*\(", " ", code)
    return bool(re.search(r"\.Register\s*\(|\bpcall\s*\(\s*[\w.]+\.Register\s*,", code))


def valid_id(value):
    return type(value) is int and 0 < value <= 2147483647


def toc_metadata(toc):
    fields = {"version": "version", "title": "name", "notes": "description",
              "author": "author", "category": "category", "x-category": "category"}
    metadata = {"version": ""}
    for key, value in re.findall(r"^##[ \t]*([\w-]+)[ \t]*:([^\r\n]*)", toc, re.M):
        key, value = key.lower(), value.strip()
        if key in fields and 0 < len(value) <= 256:
            metadata[fields[key]] = value
        elif key == "x-curse-project-id" and re.fullmatch(r"[1-9][0-9]{0,9}", value) and valid_id(int(value)):
            metadata["projectId"] = int(value)
    return metadata


def scan_zip(payload, products):
    """Inspect only Lua directly listed by an applicable TOC. Never execute it."""
    marker = False
    limited = False
    providers = []
    budget = 64 * 1024 * 1024
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        check(len(archive.infolist()) <= 4000, "ZIP has too many entries")
        index = zip_index(archive)

        def read(name):
            nonlocal budget, limited
            info = index.get(name.casefold())
            if info is None or info.filename != name:
                return ""
            if info.file_size > min(MAX_TEXT, budget):
                limited = True
                return ""
            check(info.compress_type in (0, 8), "Unsupported ZIP compression")
            budget -= info.file_size
            return archive.read(info).decode("utf-8-sig", errors="replace")

        folders = dict.fromkeys(
            item.filename.partition("/")[0] for item in index.values()
            if item.filename.count("/") == 1 and item.filename.lower().endswith(".toc")
        )
        paths = {}
        for folder in folders:
            manifests = {}
            for product in products:
                name = client_toc(index, folder, product)
                # Discovery also covers patch-level interface bumps before a reader release.
                manifests.setdefault(name, []).append(product)
            for name, targets in manifests.items():
                toc = read(name)
                versions = re.findall(r"^##\s*Interface\s*:([^\r\n]*)", toc, re.I | re.M)
                prefixes = {v.strip()[:-2] for field in versions for v in field.split(",") if v.strip().isdigit()}
                clients = [p for p in targets if CLIENTS[p].interface[:-2] in prefixes]
                if not clients:
                    continue
                marker |= bool(re.search(r"^##\s*X-AddonGazette\s*:", toc, re.I | re.M))
                metadata = toc_metadata(toc)
                for line in toc.splitlines():
                    path = line.strip().replace("\\", "/")
                    if path.startswith(("#", "/")) or ".." in path.split("/") or not path.lower().endswith(".lua"):
                        continue
                    full = folder + "/" + path
                    if full.casefold() not in index:
                        continue
                    variants = paths.setdefault(full, {})
                    key = metadata["version"], metadata.get("projectId")
                    record = variants.setdefault(key, dict(metadata, folder=folder, provider=path, clients=[]))
                    record["clients"].extend(p for p in clients if p not in record["clients"])
        # Check provider names first across all TOCs, including multi-addon ZIPs.
        for path in sorted(paths, key=lambda p: "gazette" not in p.lower()):
            if has_provider(read(path)):
                providers.extend(paths[path].values())
    if providers:
        if limited:
            return "provider found", []
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()
        checked = datetime.now(timezone.utc).date().isoformat()
        return "provider found", [dict(p, digest=digest, checkedOn=checked) for p in providers]
    if marker:
        return "marker only", []
    return ("partial scan" if limited else None), []


def discover_curseforge(projects, key, seen, deadline=None, candidates=None, excluded=frozenset()):
    known = {p["projectId"] for p in projects}
    results = []
    stats = dict(checked=0, seen=0, unavailable=0, failed=0, partial=0)
    seen = set(seen)
    for project in curseforge_recent(key):
        if deadline and time.monotonic() >= deadline:
            raise TimeoutError
        project_id, slug = project["id"], project["slug"]
        if project_id in known or f"cf:{project_id}" in excluded or f"slug:{slug}" in excluded:
            stats["seen"] += 1
            continue
        if not valid_id(project_id) or slug == "addon-gazette" or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            continue
        choices = [
            file for file in project.get("latestFiles", [])
            if valid_id(file["id"]) and file["modId"] == project_id
            and file["isAvailable"] and file["releaseType"] == 1
            and any(re.fullmatch(r"1\.60\.\d+", v) for v in file["gameVersions"])
        ]
        if not choices:
            continue
        file = max(choices, key=lambda f: (f["fileDate"], f["id"]))
        file_id = file["id"]
        if file_id in seen:
            stats["seen"] += 1
            continue
        url = file.get("downloadUrl")
        if not url or project.get("allowModDistribution") is False or file.get("fileLength", 0) > MAX_ZIP:
            stats["unavailable"] += 1
            continue
        try:
            payload = fetch_curseforge_zip(url)
            digest = next((h["value"].lower() for h in file.get("hashes", []) if h["algo"] == 1), None)
            if digest and hashlib.sha1(payload).hexdigest() != digest:
                raise Review("CurseForge SHA-1 mismatch")
            signal, records = scan_zip(payload, ("wowf",))
        except (OSError, HTTPException, Review, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error):
            stats["unavailable"] += 1
            stats["failed"] += 1
            continue
        seen.add(file_id)
        if candidates is not None:
            candidates.extend(dict(record, projectId=project_id, slug=slug, fileId=file_id)
                              for record in records if record.get("projectId", project_id) == project_id)
        stats["checked"] += 1
        if signal == "partial scan":
            stats["partial"] += 1
        elif signal:
            results.append(f"- [{slug}](https://www.curseforge.com/wow/addons/{slug}/files/{file_id}) · {signal} · manual review required")
    return results, stats, seen


def inspect_zip(payload, folder, product="wowf"):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        index = zip_index(archive)

        def read(path):
            info = index.get(path.casefold())
            check(info and info.filename == path, f"Check the packaged {path} path")
            check(
                info.file_size <= MAX_TEXT and info.compress_type in (0, 8),
                "Check ZIP size or compression",
            )
            return archive.read(info).decode("utf-8-sig")

        client = CLIENTS[product]
        toc = [line.strip() for line in read(client_toc(index, folder, product)).splitlines()]
        versions = [
            line.partition(":")[2].strip() for line in toc if line.lower().startswith("## version:")
        ]
        check(
            len(versions) == 1 and re.fullmatch(directory.VERSION, versions[0]),
            "Check the TOC version",
        )
        interfaces = [line.partition(":")[2] for line in toc
                      if re.match(r"##\s*Interface\s*:", line, re.IGNORECASE)]
        check(len(interfaces) == 1 and client.interface in {v.strip() for v in interfaces[0].split(",")},
              f"Check {client.name} support (Interface {client.interface})")
        check(
            toc.count("GazetteProvider.lua") == 1,
            "Review the TOC provider entry or custom integration",
        )
        lua = read(folder + "/GazetteProvider.lua")
        check(
            "AddonGazette" in lua
            and re.search(r"\.Register\s*\(|pcall\s*\(\s*[\w.]+\.Register\s*,", lua)
            and "AddonGazettePendingV1" in lua,
            "Check registration and pending queue support",
        )
        return versions[0]


def verify_zip(path, folder, product="wowf"):
    """Report evidence for a new listing without accessing any remote service."""
    check(re.fullmatch(r"!*\w[\w-]*", folder, re.ASCII) and len(folder) <= 128, "Invalid folder")
    with path.open("rb") as source:
        payload = source.read(MAX_ZIP + 1)
    check(len(payload) <= MAX_ZIP, "ZIP exceeds the download limit")
    version = inspect_zip(payload, folder, product)
    print(f"{folder} {version} · {CLIENTS[product].name} provider found")
    print("sha256:" + hashlib.sha256(payload).hexdigest())


def valid_cached_record(record):
    """Cache only ZIP evidence. Resolve release identifiers afresh from GitHub."""
    required = {"folder", "provider", "version", "clients", "checkedOn", "digest"}
    optional = {"name", "author", "category", "description", "projectId"}
    return (
        isinstance(record, dict)
        and required <= record.keys() <= required | optional
        and all(isinstance(v, str) for k, v in record.items() if k not in ("clients", "projectId"))
        and re.fullmatch(r"sha256:[0-9a-f]{64}", record["digest"])
        and isinstance(record["clients"], list) and record["clients"]
        and all(isinstance(p, str) and p in CLIENTS for p in record["clients"])
        and ("projectId" not in record or valid_id(record["projectId"]))
    )


class ReleaseReview:
    """A bounded cache of static findings, independent of the current search sample."""

    def __init__(self, report, errors, cache=True):
        self.report, self.errors = report, errors
        self.path = OUTPUT / "github-seen.json" if cache else None
        self.attempts = self.checked = 0
        self.hits = []
        self.candidates = []
        self.seen = {}
        if self.path and self.path.is_file():
            try:
                previous = json.loads(self.path.read_text())
                if not isinstance(previous, dict):
                    raise ValueError
                for key, value in previous.items():
                    if not re.fullmatch(r"[a-f0-9]{64}", key):
                        continue
                    # Old "provider found" strings lack evidence. Download those once more.
                    if value in ("marker only", "no signal", "partial scan") or (
                        isinstance(value, list) and value and all(map(valid_cached_record, value))
                    ):
                        self.seen[key] = value
            except (OSError, ValueError):
                report.append("- Invalid GitHub cache. Rechecking packages.")

    def inspect(self, repo, release, asset, title):
        if type(asset["id"]) is not int or type(asset["size"]) is not int:
            raise github_discovery.GitHubError("invalid ZIP metadata")
        label = f"{title} · asset {asset['id']}"
        if asset["size"] > MAX_ZIP:
            self.report.append(f"{label} · skipped (over 32 MiB)")
            return
        key = github_discovery.asset_key(repo, asset)
        previous = self.seen.pop(key, None)
        records = previous if isinstance(previous, list) else []
        signal = "provider found" if records else previous
        cached = signal is not None and not any(
            asset.get("digest") and p["digest"] != asset["digest"] for p in records
        )
        if not cached:
            if self.attempts >= 32:
                self.report.append(f"{label} · deferred (download limit)")
                return
            self.attempts += 1
            try:
                data = github_discovery.download(repo, release, asset, MAX_ZIP)
                signal, records = scan_zip(data, CLIENTS)
                signal = signal or "no signal"
            except (github_discovery.GitHubError, *UNAVAILABLE, Review, zipfile.BadZipFile,
                    RuntimeError, EOFError, zlib.error) as exc:
                reason = str(exc) if isinstance(exc, github_discovery.GitHubError) else "unreadable ZIP"
                self.errors.append(f"{repo} asset {asset['id']} failed ({reason}). Will retry.")
                return
        self.seen[key] = records or ("partial scan" if signal == "provider found" else signal)
        if not release["prerelease"] and not release.get("draft"):
            for record in records:
                github = dict(repository=repo, tag=release["tag_name"], asset=asset["name"], digest=record["digest"])
                self.candidates.append(dict(record, github=github))
        self.checked += 1
        line = f"{label} · {signal}" + (" (cached)" if cached else "")
        if signal in ("no signal", "partial scan"):
            self.report.append(line)
        else:
            self.hits.append(line)

    def finish(self):
        self.report.extend(["", f"### ZIP signals for manual review · {len(self.hits)}", *self.hits])
        self.report.append(f"\n{self.checked} GitHub ZIPs covered, {self.attempts} downloads attempted. "
                           "A marker alone does not establish a working provider. "
                           "Partial scans skipped one or more files due to size limits.")
        if self.path:
            recent = dict(list(self.seen.items())[-2000:])
            self.path.write_text(json.dumps(recent) + "\n")


def github_releases(watch, results, report, errors, deadline=None, *, coverage=None):
    """Review watched repos first. Rotate a bounded sample of additional leads daily."""
    review = ReleaseReview(report, errors, cache=coverage is None)
    extra = sorted(results)
    if len(extra) > 12:
        start = datetime.now(timezone.utc).date().toordinal() * 12 % len(extra)
        report.append(f"- Sampling 12 of {len(extra)} additional leads today.")
        extra = (extra + extra)[start:start + 12]

    for repo in sorted(watch) + extra:
        if deadline and time.monotonic() >= deadline:
            errors.append("GitHub release review exceeded the time budget.")
            break
        try:
            releases = github_discovery.latest_releases(repo)
            if releases is None:
                if repo in watch:
                    errors.append(f"{repo} is no longer an eligible public repository.")
                continue
            sources = "watch" if repo in watch else ", ".join(sorted(results[repo]))
            prefix = f"- [{repo}](https://github.com/{repo}) · {sources}"
            if not releases:
                report.append(f"{prefix} · no public release yet")
            for release in releases:
                channel = "preview" if release["prerelease"] else "stable"
                title = f"{prefix} · {channel} {github_discovery.release_link(repo, release)}"
                assets = [a for a in release["assets"] if a["state"] == "uploaded"
                          and a["name"].lower().endswith(".zip")]
                if not assets:
                    report.append(f"{title} · no published ZIP")
                for asset in assets:
                    if deadline and time.monotonic() >= deadline:
                        raise github_discovery.GitHubError("time budget exceeded")
                    review.inspect(repo, release, asset, title)
        except (github_discovery.GitHubError, KeyError, TypeError, AttributeError) as exc:
            reason = str(exc) if isinstance(exc, github_discovery.GitHubError) else "invalid release metadata"
            errors.append(f"GitHub releases for {repo} failed ({reason}).")
    review.finish()
    if coverage is not None:
        coverage.append(f"{review.checked} GitHub ZIPs covered · {review.attempts} downloads attempted · "
                        f"{len(review.hits)} signals.")
    return review.candidates


def expire_local_cache(today):
    """Expire local caches as a batch. Reuse never extends the original window."""
    stamp = OUTPUT / "cache-start.txt"
    try:
        if 0 <= (today - date.fromisoformat(stamp.read_text().strip())).days < 14:
            return
    except (OSError, ValueError):
        pass
    for name in ("github-seen.json", "curseforge-seen.json"):
        (OUTPUT / name).unlink(missing_ok=True)
    stamp.write_text(today.isoformat() + "\n")


def run_discovery(projects, search, search_curseforge, *, public=False):
    today = datetime.now(timezone.utc).date().isoformat()
    report = [f"## Addon Gazette directory discovery · {today}", ""]
    report.append("Review new candidates manually before listing them.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # The always-run summary step must never publish an earlier local report,
    # even when this invocation fails while reading its configuration.
    for name in ("notifications.json", "report.md"):
        (OUTPUT / name).unlink(missing_ok=True)
    if not public:
        expire_local_cache(date.fromisoformat(today))
        (OUTPUT / "issue-previews.md").unlink(missing_ok=True)
        (OUTPUT / "candidates.json").unlink(missing_ok=True)
    excluded = discovery_drafts.exclusions()
    if projects is None:
        projects = directory.load()
    coverage = []
    errors = []
    deferred = []
    candidates = []
    # Leave time for the job to summarize failures and upload artifacts.
    deadline = time.monotonic() + 12 * 60
    if search:
        report.extend(["", "### GitHub discovery"])
        known = github_discovery.known_repositories(projects)
        known.update(v[5:] for v in excluded if v.startswith("repo:"))
        try:
            watch = github_discovery.watchlist(known)
        except (github_discovery.GitHubError, KeyError, TypeError, ValueError, OSError):
            watch = set()
            errors.append("Could not resolve the GitHub project watch.")
        results = github_discovery.search(known | watch, report, errors, deadline, deferred=deferred,
                                          coverage=coverage)
        report.extend(["", f"### Releases · {len(watch)} watched + public search leads"])
        candidates.extend(github_releases(watch, results, report, errors, deadline,
                                         coverage=coverage if public else None))
    if search_curseforge:
        state = OUTPUT / "curseforge-seen.json"
        try:
            previous = json.loads(state.read_text()) if not public and state.exists() else []
            if not isinstance(previous, list):
                raise ValueError
        except (OSError, ValueError):
            report.append("- Invalid CurseForge cache. Rechecking packages.")
            previous = []
        seen = {value for value in previous if type(value) is int and value > 0}
        key = os.environ.get("CURSEFORGE_API_KEY", "").strip()
        report.extend(["", "### CurseForge discovery · up to 30 recently updated Forever projects"])
        if not key:
            report.append("Optional source disabled. CURSEFORGE_API_KEY is not configured.")
            coverage.append("Optional CurseForge search disabled.")
            if not search:
                errors.append("No active source. Enable --discover or configure the CurseForge developer key.")
        else:
            try:
                results, stats, seen = discover_curseforge(projects, key, seen, deadline, candidates, excluded)
                report.append(
                    f"Checked {stats['checked']} new packages. Skipped {stats['seen']} "
                    f"previously seen or listed and {stats['unavailable']} unavailable packages. "
                    f"Partial scans: {stats['partial']}."
                )
                coverage.append(f"{stats['checked']} CurseForge packages checked.")
                report.extend(results)
                if stats["failed"]:
                    errors.append(f"CurseForge failed to inspect {stats['failed']} available ZIP(s). Will retry.")
            except TimeoutError:
                errors.append("CurseForge review timed out. Kept prior file IDs.")
            except UNAVAILABLE:
                errors.append("CurseForge API unavailable. Kept prior file IDs.")
        # A seen ID alone cannot replay a failed delivery. Retain positive ZIPs for reinspection.
        seen.difference_update(p["fileId"] for p in candidates if "fileId" in p)
        if not public:
            state.write_text(json.dumps(sorted(seen, reverse=True)[:2000]) + "\n")
    eligible = []
    for candidate in candidates:
        try:
            discovery_drafts.validate(candidate)
        except ValueError:
            # Unsupported names and paths still have a ZIP signal in the report.
            report.append(f"- Manual review only · unsupported directory metadata · `{candidate['digest']}`")
        else:
            if public or not discovery_drafts.keys(candidate) & excluded:
                eligible.append(candidate)
    if public:
        # Construct a new report from counts, never redact an existing report.
        report = [report[0], "", *coverage, f"{len(errors)} source errors."]
        if not errors and not deferred:
            conflicts = []
            reviews = discovery_issues.prepare(eligible, projects, conflicts, excluded)
            discovery_issues.save_notices(OUTPUT / "notifications.json", map(discovery_issues.notice, reviews))
            report.append(f"{len(reviews)} review candidates · {len(conflicts)} conflicts.")
    else:
        (OUTPUT / "candidates.json").write_text(json.dumps(eligible) + "\n", encoding="utf-8")
    if deferred:
        warning = ("Search budget exceeded." if public else " ".join(deferred)) + " Notifications deferred until a complete scan."
        print(f"::warning::{warning}")
        report.insert(2, f"**Preview only.** {warning}\n")
    if errors:
        report.insert(2, "**Incomplete discovery. Run locally to inspect the failed sources.**\n")
        if not public:
            report.extend(["", "### Errors", *("- " + error for error in errors)])
    summary = "\n".join(report) + "\n"
    (OUTPUT / "report.md").write_text(summary, encoding="utf-8")
    print(summary)
    if errors:
        raise SystemExit(1)
    if output := os.getenv("GITHUB_OUTPUT"):
        with Path(output).open("a", encoding="utf-8") as file:
            file.write(f"scan_complete={str(not deferred).lower()}\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-zip", type=Path, help="inspect one local game ZIP offline")
    parser.add_argument("--folder", help="technical addon folder in the game ZIP")
    parser.add_argument("--client", choices=CLIENTS, help="product to inspect (default wowf)")
    parser.add_argument("--public", action="store_true", help="Emit only aggregate coverage and pseudonymous review keys")
    parser.add_argument("--discover", action="store_true", help="search for new integrations on GitHub")
    parser.add_argument("--curseforge-discover", action="store_true", help="sample unlisted Forever projects")
    args = parser.parse_args(argv)
    if os.getenv("GITHUB_ACTIONS") == "true":
        args.public = True
    if args.verify_zip or args.folder or args.client:
        if not (args.verify_zip and args.folder) or args.discover or args.curseforge_discover:
            parser.error("Use --verify-zip and --folder together, separately from discovery.")
        try:
            verify_zip(args.verify_zip, args.folder, args.client or "wowf")
        except (Review, OSError, zipfile.BadZipFile, RuntimeError, ValueError, EOFError, zlib.error) as exc:
            parser.error(str(exc))
    elif args.discover or args.curseforge_discover:
        try:
            run_discovery(None, args.discover, args.curseforge_discover, public=args.public)
        except Exception:
            if args.public:
                raise SystemExit("Discovery failed. Check source access and exclusion settings privately.") from None
            raise
    else:
        parser.error("Choose --verify-zip, --discover or --curseforge-discover.")


if __name__ == "__main__":
    main()
