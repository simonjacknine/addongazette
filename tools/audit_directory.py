"""Find unlisted integrations or inspect one local game ZIP without executing addon code."""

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
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from . import directory
else:
    import directory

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
    """Review only Lua directly listed in a Forever TOC. Never execute it."""
    marker = False
    budget = MAX_TEXT
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        check(len(archive.infolist()) <= 4000, "ZIP has too many entries")
        index = zip_index(archive)

        def read(name):
            nonlocal budget
            info = index.get(name.casefold())
            if info is None or info.filename != name or info.file_size > min(budget, 1024 * 1024):
                return ""
            budget -= info.file_size
            return archive.read(info).decode("utf-8-sig", errors="replace")

        folders = dict.fromkeys(
            item.filename.partition("/")[0] for item in index.values()
            if item.filename.count("/") == 1 and item.filename.lower().endswith(".toc")
        )
        for folder in folders:
            toc = read(client_toc(index, folder, "wowf"))
            if not re.search(r"^##\s*Interface\s*:[^\r\n]*\b16001\b", toc, re.I | re.M):
                continue
            marker = marker or bool(re.search(r"^##\s*X-AddonGazette\s*:", toc, re.I | re.M))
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
    known = {p["projectId"] for p in projects}
    results = []
    stats = dict(checked=0, seen=0, unavailable=0)
    seen = set(seen)
    for project in curseforge_recent(key):
        project_id, slug = project["id"], project["slug"]
        if project_id in known:
            stats["seen"] += 1
            continue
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
            signal = curseforge_zip_signal(payload)
        except (OSError, Review, zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error):
            stats["unavailable"] += 1
            continue
        seen.add(file_id)
        stats["checked"] += 1
        if signal:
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


def discover(projects):
    known = {"simonjacknine/addongazette"}
    known.update(record["github"]["repository"].lower() for p in projects
                 for _, record in directory.checks(p) if "github" in record)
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


def run_discovery(projects, search, search_curseforge):
    today = datetime.now(timezone.utc).date().isoformat()
    report = [f"## Addon Gazette directory discovery · {today}", ""]
    report.append("Review new candidates manually before listing them.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if search:
        report.extend(["", "### GitHub discovery"])
        try:
            results = discover(projects)
            report.extend(
                [f"- [{repo}](https://github.com/{repo})" for repo in results]
                or ["No new candidates in the sampled code results."]
            )
        except UNAVAILABLE:
            report.append("GitHub code search unavailable. Retry with an authenticated gh session.")
    if search_curseforge:
        state = OUTPUT / "curseforge-seen.json"
        previous = json.loads(state.read_text()) if state.exists() else []
        seen = {value for value in previous if type(value) is int and value > 0}
        key = os.environ.get("CURSEFORGE_API_KEY")
        report.extend(["", "### CurseForge discovery · up to 30 recently updated Forever projects"])
        if not key:
            report.append("Skipped because CURSEFORGE_API_KEY is not configured.")
        else:
            try:
                results, stats, seen = discover_curseforge(projects, key, seen)
                report.append(
                    f"Checked {stats['checked']} new packages. Skipped {stats['seen']} "
                    f"previously seen or listed and {stats['unavailable']} unavailable packages."
                )
                report.extend(results or ["No new signals in the checked sample."])
            except UNAVAILABLE:
                report.append("CurseForge API unavailable. Kept prior file IDs.")
        state.write_text(json.dumps(sorted(seen, reverse=True)[:2000]) + "\n")
    summary = "\n".join(report) + "\n"
    (OUTPUT / "report.md").write_text(summary, encoding="utf-8")
    print(summary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-zip", type=Path, help="inspect one local game ZIP offline")
    parser.add_argument("--folder", help="technical addon folder in the game ZIP")
    parser.add_argument("--client", choices=CLIENTS, help="product to inspect (default wowf)")
    parser.add_argument("--discover", action="store_true", help="search for new integrations on GitHub")
    parser.add_argument("--curseforge-discover", action="store_true", help="sample unlisted Forever projects")
    args = parser.parse_args(argv)
    if args.verify_zip or args.folder or args.client:
        if not (args.verify_zip and args.folder) or args.discover or args.curseforge_discover:
            parser.error("Use --verify-zip and --folder together, separately from discovery.")
        try:
            verify_zip(args.verify_zip, args.folder, args.client or "wowf")
        except (Review, OSError, zipfile.BadZipFile, RuntimeError, ValueError, EOFError, zlib.error) as exc:
            parser.error(str(exc))
    elif args.discover or args.curseforge_discover:
        run_discovery(directory.load(), args.discover, args.curseforge_discover)
    else:
        parser.error("Choose --verify-zip, --discover or --curseforge-discover.")


if __name__ == "__main__":
    main()
