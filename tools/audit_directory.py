"""Read-only checks of public releases. Never extract archives or run addon code."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
import zlib
from datetime import datetime, timezone
from http.client import HTTPException, HTTPSConnection
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

if __package__:
    from . import directory
else:
    import directory

OUTPUT = directory.SOURCE.parents[1] / "dist/directory-review"
MAX_ZIP = 32 * 1024 * 1024
MAX_TEXT = 8 * 1024 * 1024
AGENT = "AddonGazette-directory/1.0"
UNAVAILABLE = (OSError, HTTPException, subprocess.SubprocessError, KeyError, ValueError, TypeError)


class Review(Exception):
    """A permanent discrepancy needs a maintainer decision."""


def check(condition, reason):
    if not condition:
        raise Review(reason)


def github(endpoint):
    result = subprocess.run(
        ["gh", "api", "--method", "GET", endpoint], capture_output=True, timeout=30, check=True
    )
    return json.loads(result.stdout)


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


def curseforge_files(project_id, key):
    return curseforge_get(f"/v1/mods/{project_id}/files?pageSize=50", key)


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


def curseforge_zip_signal(payload):
    """Review only Lua directly listed in a Forever TOC. Never execute it."""
    marker = False
    budget = MAX_TEXT
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        entries = archive.infolist()
        if len(entries) > 4000 or len({i.filename for i in entries}) != len(entries):
            raise Review("ZIP has too many or duplicate entries")
        index = {i.filename: i for i in entries}

        def read(name):
            nonlocal budget
            info = index.get(name)
            if info is None or info.file_size > min(budget, 1024 * 1024):
                return ""
            budget -= info.file_size
            return archive.read(info).decode("utf-8-sig", errors="replace")

        for name in index:
            if name.count("/") != 1 or not name.lower().endswith(".toc"):
                continue
            toc = read(name)
            if not re.search(r"^##\s*Interface\s*:[^\r\n]*\b16001\b", toc, re.I | re.M):
                continue
            marker = marker or bool(re.search(r"^##\s*X-AddonGazette\s*:", toc, re.I | re.M))
            folder = name.split("/")[0]
            paths = [line.strip().replace("\\", "/") for line in toc.splitlines()]
            # Check the usual filename first, but include other TOC-listed Lua.
            paths.sort(key=lambda path: "gazette" not in path.lower())
            for path in paths:
                if path.startswith(("#", "/")) or ".." in path.split("/") or not path.lower().endswith(".lua"):
                    continue
                lua = read(folder + "/" + path)
                if "AddonGazettePendingV1" in lua and re.search(
                    r"\.Register\s*\(|pcall\s*\(\s*[\w.]+\.Register\s*,", lua
                ):
                    return "provider found"
    return "marker only" if marker else None


def discover_curseforge(projects, key, seen):
    known = {(p["projectId"], p["fileId"]) for p in projects if "fileId" in p}
    results = []
    stats = dict(checked=0, seen=0, unavailable=0)
    seen = set(seen)
    for project in curseforge_recent(key):
        project_id, slug = project["id"], project["slug"]
        if slug == "addon-gazette" or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            continue
        choices = [
            file for file in project.get("latestFiles", [])
            if file["modId"] == project_id and file["isAvailable"] and file["releaseType"] == 1
            and any(re.fullmatch(r"1\.60\.\d+", v) for v in file["gameVersions"])
        ]
        if not choices:
            continue
        file = max(choices, key=lambda f: (f["fileDate"], f["id"]))
        file_id = file["id"]
        if (project_id, file_id) in known or file_id in seen:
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
            signal = curseforge_zip_signal(payload)
        except (OSError, Review, zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error):
            stats["unavailable"] += 1
            continue
        seen.add(file_id)
        stats["checked"] += 1
        if signal:
            results.append(f"- [{slug}](https://www.curseforge.com/wow/addons/{slug}/files/{file_id}) · {signal}; manual review required")
    return results, stats, seen


def file_match(files, project_id, name, sha1):
    """A filename alone is insufficient to advance an existing download link."""
    releases = [
        f
        for f in files
        if f["modId"] == project_id
        and f["isAvailable"]
        and f["releaseType"] == 1
        and any(re.fullmatch(r"1\.60\.\d+", v) for v in f["gameVersions"])
    ]
    check(releases, "No stable WoW Forever file in the latest CurseForge results")
    latest = max(releases, key=lambda f: f["fileDate"])
    check(
        latest["fileName"] == name
        and any(h["algo"] == 1 and h["value"].lower() == sha1 for h in latest["hashes"]),
        "Check the latest CurseForge filename and SHA-1 against the GitHub ZIP",
    )
    return latest


def fetch(url, limit):
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as response:
        if response.status != 200 or not response.url.startswith("https://"):
            raise OSError("Could not check a public URL")
        return response.read(limit)


def inspect_zip(payload, folder):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:

        def read(name):
            path = folder + "/" + name
            matches = [
                i
                for i in archive.infolist()
                if i.filename.replace("\\", "/").casefold() == path.casefold()
            ]
            check(
                len(matches) == 1 and matches[0].filename == path, f"Check the packaged {name} path"
            )
            info = matches[0]
            check(
                info.file_size <= MAX_TEXT and info.compress_type in (0, 8),
                "Check ZIP size or compression",
            )
            return archive.read(info).decode("utf-8-sig")

        toc = [line.strip() for line in read(folder + ".toc").splitlines()]
        versions = [
            line.partition(":")[2].strip() for line in toc if line.lower().startswith("## version:")
        ]
        check(
            len(versions) == 1 and re.fullmatch(directory.VERSION, versions[0]),
            "Check the TOC version",
        )
        check(
            any(re.match(r"##\s*Interface:\s*.*\b16001\b", line, re.IGNORECASE) for line in toc),
            "Check WoW Forever support",
        )
        check(
            toc.count("GazetteProvider.lua") == 1,
            "Review the TOC provider entry or custom integration",
        )
        lua = read("GazetteProvider.lua")
        check(
            "AddonGazette" in lua
            and re.search(r"\.Register\s*\(|pcall\s*\(\s*[\w.]+\.Register\s*,", lua)
            and "AddonGazettePendingV1" in lua,
            "Check registration and pending queue support",
        )
        return versions[0]


def release_data(project, release):
    repo = project["github"]["repository"]
    check(
        release["draft"] is False and release["prerelease"] is False,
        "Wait for a public stable release",
    )
    assets = [a for a in release["assets"] if a["name"].lower().endswith(".zip")]
    check(len(assets) == 1, "Choose the correct game ZIP manually")
    asset = assets[0]
    check(0 < asset["size"] <= MAX_ZIP, "Review ZIP size")
    info = {
        "repository": repo,
        "tag": release["tag_name"],
        "asset": asset["name"],
        "digest": asset["digest"],
    }
    try:
        directory.validate([{**project, "github": info}])
    except ValueError as exc:
        raise Review("Check the tag, asset name or SHA-256 metadata") from exc
    if info["tag"] == project["github"]["tag"]:
        check(info == project["github"], "Asset changed under a previously checked tag")
    data = fetch(directory.github_download(info), MAX_ZIP + 1)
    check(
        len(data) == asset["size"]
        and "sha256:" + hashlib.sha256(data).hexdigest() == info["digest"],
        "GitHub release digest or size mismatch",
    )
    try:
        version = inspect_zip(data, project["folder"])
    except (zipfile.BadZipFile, RuntimeError, ValueError, EOFError, zlib.error, OSError) as exc:
        raise Review("Check ZIP contents and UTF-8 encoding") from exc
    return info, version, hashlib.sha1(data).hexdigest()


def failure(exc):
    # Summaries are public. Keep request headers, tokens and response bodies out.
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__


def link_check(url):
    try:
        fetch(url, 1)
    except HTTPError as exc:
        if exc.code in (404, 410):
            raise Review("CurseForge file no longer found. Check the listing") from exc
        return failure(exc)
    except (OSError, HTTPException) as exc:
        return failure(exc)
    return None


def audit(project, today, key):
    if project["status"] != "verified":
        return project, "Skipped · " + directory.STATUS[project["status"]]
    file_url = directory.curseforge(project) + "/files/"
    if "github" not in project:
        problem = link_check(file_url + str(project["fileId"]))
        outcome = f"link unavailable ({problem})" if problem else "link reachable"
        return project, f"CurseForge {outcome} · manual provider check required"
    repo = project["github"]["repository"]
    try:
        release = github(f"repos/{repo}/releases/latest")
        info, version, digest = release_data(project, release)
    except UNAVAILABLE as exc:
        if "fileId" not in project:
            return project, f"GitHub check unavailable ({failure(exc)})"
        problem = link_check(file_url + str(project["fileId"]))
        outcome = f"unavailable ({problem})" if problem else "reachable"
        return project, f"GitHub check unavailable ({failure(exc)}) · CurseForge link {outcome}"
    current = info == project["github"]
    file_id = project.get("fileId")
    if current:
        check(version == project["version"], "TOC and listed versions differ")
    pending = f"GitHub ZIP v{version} checked · awaiting CurseForge file match"
    relation = ""
    if key:
        try:
            files = curseforge_files(project["projectId"], key)
            file = file_match(files, project["projectId"], info["asset"], digest)
        except Review as exc:
            # A missing match does not invalidate a verified GitHub-only download.
            if current and file_id is None:
                return dict(project, checkedOn=today), f"{pending} ({exc})"
            raise
        except UNAVAILABLE as exc:
            return (
                project,
                f"GitHub ZIP v{version} checked · CurseForge API unavailable ({failure(exc)})",
            )
        file_id = file["id"]
        gazette = os.environ.get("GAZETTE_CURSEFORGE_ID", "")
        if gazette.isdecimal():
            linked = any(
                d["modId"] == int(gazette) and d["relationType"] == 2 for d in file["dependencies"]
            )
            relation = " · optional dependency " + ("listed" if linked else "missing")
    else:
        if not current:
            raise Review(
                f"GitHub ZIP v{version} checked. Confirm its new CurseForge file ID manually"
            )
        if file_id is None:
            return dict(project, checkedOn=today), pending
        problem = link_check(file_url + str(file_id))
        if problem:
            return project, (
                f"GitHub ZIP v{version} checked · CurseForge link unavailable ({problem}). "
                "Check the link manually or configure the REST API key."
            )
    proposed = dict(project, github=info, version=version, fileId=file_id, checkedOn=today)
    directory.validate([proposed])
    status = "Checked" if current and file_id == project.get("fileId") else "Proposed update"
    proof = "CurseForge SHA-1" if key else "CurseForge file link"
    return proposed, f"{status} · GitHub ZIP v{version} and {proof}" + relation


def discover(projects):
    known = {"simonjacknine/addongazette"}
    known.update(p["github"]["repository"].lower() for p in projects if "github" in p)
    found = set()
    for term in (
        '"AddonGazettePendingV1" extension:lua',
        '"X-AddonGazette" extension:toc',
        '"simonjacknine/addongazette" extension:yml',
    ):
        params = urlencode({"q": term, "per_page": 100})
        for hit in github("search/code?" + params)["items"]:
            repo = hit["repository"]
            name = repo["full_name"]
            if (
                not repo["private"]
                and not repo["fork"]
                and not repo.get("archived")
                and re.fullmatch(directory.REPO, name)
                and name.lower() not in known
                and not re.search(
                    r"(^|/)(examples?|tests?|demo|fixtures?)/", hit["path"], re.IGNORECASE
                )
            ):
                found.add(name)
    return sorted(found, key=str.lower)


def run(projects, today, key, search):
    report = [f"## Addon Gazette directory · {today}", ""]
    if not key:
        report.extend(["No CurseForge API key. New file IDs need manual confirmation.", ""])
    proposed = []
    for project in projects:
        try:
            candidate, message = audit(project, today, key)
        except Review as exc:
            candidate, message = dict(project, status="review"), "Review · " + str(exc)
        except UNAVAILABLE:
            candidate, message = (
                project,
                "Check unavailable · kept previous evidence, retry this project",
            )
        proposed.append(candidate)
        report.append(f"- [{project['slug']}]({directory.curseforge(project)}) · {message}")
    if search:
        report.extend(["", "### Possible new integrations", ""])
        try:
            results = discover(projects)
            report.extend(
                [f"- [{repo}](https://github.com/{repo})" for repo in results]
                or ["No new candidates in the sampled code results."]
            )
        except UNAVAILABLE:
            report.append("GitHub code search unavailable. Retry with an authenticated gh session.")
    report.extend(
        ["", "Review the proposed addons.json before merging. No projects were published.", ""]
    )
    return directory.validate(proposed), "\n".join(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--discover", action="store_true", help="search for potential integrations on GitHub"
    )
    parser.add_argument("--curseforge-discover", action="store_true", help="sample recently updated Forever projects")
    args = parser.parse_args()
    proposals, summary = run(
        directory.load(),
        datetime.now(timezone.utc).date().isoformat(),
        os.environ.get("CURSEFORGE_API_KEY"),
        args.discover,
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "addons.json").write_text(
        json.dumps({"projects": proposals}, ensure_ascii=False, indent=2) + "\n"
    )
    if args.curseforge_discover:
        state = OUTPUT / "curseforge-seen.json"
        previous = json.loads(state.read_text()) if state.exists() else []
        seen = {value for value in previous if type(value) is int and value > 0}
        key = os.environ.get("CURSEFORGE_API_KEY")
        lines = ["", "### CurseForge discovery · up to 30 recently updated Forever projects"]
        if not key:
            lines.append("Skipped: CURSEFORGE_API_KEY is not configured.")
        else:
            try:
                results, stats, seen = discover_curseforge(directory.load(), key, seen)
                lines.append(f"New packages checked: {stats['checked']}; previously seen or listed: {stats['seen']}; unavailable or unsupported: {stats['unavailable']}.")
                lines.extend(results or ["No new signals in the checked sample."])
            except UNAVAILABLE:
                lines.append("CurseForge API unavailable; kept prior file IDs.")
        state.write_text(json.dumps(sorted(seen, reverse=True)[:2000]) + "\n")
        summary += "\n".join(lines) + "\n"
    (OUTPUT / "report.md").write_text(summary)
    print(summary)
