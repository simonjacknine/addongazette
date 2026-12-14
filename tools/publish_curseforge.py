"""Verify the published GitHub ZIP and deliver it once to WoW Forever."""

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import time
import uuid
import zipfile
from http.client import HTTPException, HTTPSConnection

REPOSITORY = "simonjacknine/addongazette"
REPOSITORY_ID = "1477102888"
PROJECT_ID = "1870178"
FOREVER_VERSION = "1.60.1"
FOREVER_INTERFACE = "16001"
MANUAL_RELEASES = {"v1.0.0", "v1.1.0"}
MAX_SIZE = 32 * 1024 * 1024


class PublishError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise PublishError(message)


def github(path, *args, binary=False):
    if binary:
        args = (*args, "-H", "Accept: application/octet-stream")
    result = subprocess.run(
        ["gh", "api", f"repos/{REPOSITORY}/{path}", *args],
        capture_output=True,
        timeout=90,
        check=False,
    )
    require(result.returncode == 0, f"GitHub request failed for {path}.")
    return result.stdout if binary else json.loads(result.stdout)


def curseforge(path, data=None, content_type=None):
    # Never redirect an authenticated request, print a response body or retry an upload.
    headers = {"X-Api-Token": os.environ["CF_API_TOKEN"], "User-Agent": "AddonGazette-publisher"}
    if content_type:
        headers["Content-Type"] = content_type
    conn = HTTPSConnection("wow.curseforge.com", timeout=120)
    try:
        conn.request("GET" if data is None else "POST", "/api" + path, data, headers)
        response = conn.getresponse()
        require(200 <= response.status < 300, f"CurseForge {path} returned HTTP {response.status}.")
        return json.loads(response.read())
    except (HTTPException, OSError, ValueError) as exc:
        raise PublishError(f"CurseForge {path} failed. Check the project before retrying.") from exc
    finally:
        conn.close()


def forever_id():
    versions = [v for v in curseforge("/game/versions") if v["name"] == FOREVER_VERSION]
    if len(versions) > 1:
        types = {
            row["id"]
            for row in curseforge("/game/version-types")
            if "forever" in f"{row.get('slug')} {row.get('name')}".lower()
        }
        versions = [v for v in versions if v.get("gameVersionTypeID") in types]
    require(len(versions) == 1, f"Missing or ambiguous WoW Forever version {FOREVER_VERSION}.")
    version_id = versions[0]["id"]
    require(type(version_id) is int and version_id > 0, "Invalid CurseForge version ID.")
    return version_id


def release_asset(tag, filename, release_id):
    # Some tools finish attaching the ZIP just after publishing the release.
    for attempt in range(13):
        release = github(f"releases/tags/{tag}")
        require(
            release["tag_name"] == tag
            and release["draft"] is False
            and release["prerelease"] is False,
            "Expected a published stable release for this tag.",
        )
        if release_id:
            require(str(release["id"]) == release_id, "The release changed since publication.")
        notes = (release.get("body") or "").strip()
        require(notes, "Add player-facing notes to the GitHub release.")
        assets = [
            a for a in release["assets"] if a["name"] == filename and a["state"] == "uploaded"
        ]
        if len(assets) == 1:
            return assets[0], notes
        if attempt < 12:
            time.sleep(5)
    raise PublishError(f"Attach exactly one {filename} to the release.")


def verify_zip(data, asset, version, tree):
    require(len(data) == asset["size"], "Incorrect ZIP size.")
    digest = "sha256:" + hashlib.sha256(data).hexdigest()
    require(digest == asset.get("digest"), "GitHub asset SHA-256 mismatch or missing digest.")
    require(not tree["truncated"], "GitHub returned an incomplete source tree.")
    # Mirror tools/build.py without executing any code from the release tag or ZIP.
    expected = {}
    for entry in tree["tree"]:
        path = entry["path"]
        if path == "LICENSE":
            path = "AddonGazette/LICENSE"
        elif not (path.startswith("AddonGazette/") and path.endswith((".lua", ".toc", ".tga"))):
            continue
        require(
            entry["mode"] in ("100644", "100755"), "Expected regular files in the release tree."
        )
        expected[path] = entry["sha"]

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(
            sorted(archive.namelist()) == sorted(expected), "ZIP file list differs from the tag."
        )
        require(sum(i.file_size for i in archive.infolist()) <= MAX_SIZE, "Oversized ZIP contents.")
        for item in archive.infolist():
            name = item.filename
            require(not stat.S_ISLNK(item.external_attr >> 16), "Unexpected ZIP symlink.")
            content = archive.read(item)
            # Windows builds can have CRLF in text files. Images must match byte for byte.
            if not name.endswith(".tga"):
                content = content.replace(b"\r\n", b"\n")
            blob = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
            require(blob == expected[name], f"ZIP file differs from the release commit: {name}")
        toc = archive.read("AddonGazette/AddonGazette.toc").decode("utf-8-sig").splitlines()

    for field, value in (("Version", version), ("Interface", FOREVER_INTERFACE)):
        values = [line.partition(":")[2].strip() for line in toc if line.startswith(f"## {field}:")]
        require(values == [value], f"Expected TOC {field} {value}.")
    scripts = [
        line.strip().replace("\\", "/") for line in toc if line.strip() and not line.startswith("#")
    ]
    require(scripts.count("GazetteProvider.lua") == 1, "Missing or duplicate Gazette provider.")
    require(
        all("AddonGazette/" + name in expected for name in scripts), "Missing TOC entry in ZIP."
    )
    return digest


def multipart(metadata, filename, data):
    boundary = "gazette-" + uuid.uuid4().hex
    header = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="metadata"\r\n'
        "Content-Type: application/json\r\n\r\n"
        f"{json.dumps(metadata, ensure_ascii=False)}\r\n"
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: application/zip\r\n\r\n"
    )
    return (
        header.encode() + data + f"\r\n--{boundary}--\r\n".encode(),
        f"multipart/form-data; boundary={boundary}",
    )


def reserve(tag, sha):
    # GitHub atomically rejects an existing ref. Keep it even if the response to the upload is lost.
    ref = f"refs/tags/curseforge/{tag}/Forever"
    try:
        github("git/refs", "--method", "POST", "-f", f"ref={ref}", "-f", f"sha={sha}")
    except PublishError as exc:
        raise PublishError(
            f"Cannot reserve {ref}. Check for an earlier upload. No file sent."
        ) from exc


def report(message):
    print(message, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            summary.write(message + "\n\n")


def run(tag, publish=False):
    match = re.fullmatch(r"v([0-9]+\.[0-9]+\.[0-9]+)(?:-hotfix)?", tag)
    require(match, "Expected vMAJOR.MINOR.PATCH with an optional -hotfix suffix.")
    env = os.environ
    # Match the case-insensitive comparison in the GitHub Actions job condition.
    enabled = env.get("CURSEFORGE_ENABLED", "").lower() == "true"
    if publish:
        require(tag not in MANUAL_RELEASES, "This version is managed manually on CurseForge.")
        require(enabled, "Publishing requires CURSEFORGE_ENABLED=true.")
        require(
            env.get("GITHUB_REPOSITORY") == REPOSITORY
            and env.get("GITHUB_REPOSITORY_ID") == REPOSITORY_ID
            and env.get("GITHUB_EVENT_NAME") == "release"
            and env.get("GITHUB_REF") == f"refs/tags/{tag}"
            and env.get("RELEASE_ID"),
            "Only the original repository's release event may publish.",
        )
    require(
        env.get("CURSEFORGE_PROJECT_ID") == PROJECT_ID,
        f"Set CURSEFORGE_PROJECT_ID to {PROJECT_ID}.",
    )
    require(env.get("CF_API_TOKEN"), "Set the CF_API_TOKEN upload secret.")

    filename = f"AddonGazette-{tag[1:]}.zip"
    asset, notes = release_asset(tag, filename, env.get("RELEASE_ID") if publish else None)
    sha = github(f"commits/refs/tags/{tag}")["sha"]
    if publish:
        require(sha == env.get("GITHUB_SHA"), "The release tag moved since publication.")
    require(0 < asset["size"] <= MAX_SIZE, "Invalid GitHub asset size.")
    data = github(f"releases/assets/{asset['id']}", binary=True)
    digest = verify_zip(data, asset, match[1], github(f"git/trees/{sha}?recursive=1"))
    version_id = forever_id()
    report(f"Verified `{filename}` against `{sha}` and `{digest}`.")
    report(f"CurseForge project {PROJECT_ID} · WoW Forever {FOREVER_VERSION} (ID {version_id}).")
    if not publish:
        report(f"Dry run only. No reservation or upload. Automatic publishing enabled: {enabled}.")
        return

    metadata = {
        "displayName": f"Addon Gazette {tag[1:]}",
        "changelog": notes,
        "changelogType": "markdown",
        "gameVersions": [version_id],
        "releaseType": "release",
    }
    body, content_type = multipart(metadata, filename, data)
    reserve(tag, sha)
    result = curseforge(f"/projects/{PROJECT_ID}/upload-file", body, content_type)
    file_id = result.get("id") if isinstance(result, dict) else None
    require(
        type(file_id) is int and file_id > 0,
        "No file ID returned. Check CurseForge before retrying.",
    )
    report(f"CurseForge accepted **{filename}** with file ID **{file_id}**.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    try:
        run(args.tag, args.publish)
    except (
        PublishError,
        subprocess.TimeoutExpired,
        KeyError,
        ValueError,
        zipfile.BadZipFile,
    ) as exc:
        sys.exit(f"ERROR: {exc}")
