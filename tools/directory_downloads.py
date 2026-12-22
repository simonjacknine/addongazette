"""Refresh the static directory counter without publishing a partial total."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from time import sleep


MAX_BYTES = 8 * 1024 * 1024


def read_snapshot(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None


def summarize(snapshot, ids):
    """Keep valid individual counts. Withhold the total if any requested project is missing."""
    try:
        day = snapshot["checkedOn"]
        counts = snapshot["projects"]
        if date.fromisoformat(day).isoformat() != day or not isinstance(counts, dict):
            return {}, None
    except (KeyError, TypeError, ValueError):
        return {}, None
    ids = set(ids)
    available = {i: n for i in ids if type(n := counts.get(str(i))) is int and n >= 0}
    complete = len(available) == len(ids)
    return available, sum(available.values()) if complete else None


def total(snapshot, ids):
    """Only report a total when all current verified IDs have valid counts."""
    return summarize(snapshot, map(str, ids))[1]


def request_project(project_id):
    conn = HTTPSConnection("api.cfwidget.com", timeout=10)
    try:
        conn.request("GET", f"/{project_id}", headers={"User-Agent": "AddonGazette-directory/1.0"})
        response = conn.getresponse()
        if response.status == 202:
            return None  # CFWidget queued a project that was missing from its cache.
        if response.status != 200:
            raise OSError("Project unavailable")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Oversized project response")
        return json.loads(raw)
    finally:
        conn.close()


def fetch(project_id):
    """CFWidget's project total covers all releases and game versions."""
    data = request_project(project_id)
    if data is None:
        sleep(3)
        data = request_project(project_id)
    if not isinstance(data, dict) or type(data.get("id")) is not int or data["id"] != project_id:
        raise ValueError("Unexpected project ID")
    count = data["downloads"]["total"]
    if type(count) is not int or count < 0:
        raise ValueError("Invalid project download count")
    return count


def main(argv=None):
    if __package__:
        from . import directory
    else:
        import directory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, help="Last published downloads.json")
    args = parser.parse_args(argv)
    target = directory.SOURCE / "downloads.json"
    ids = sorted({p["projectId"] for p in directory.load() if p["status"] == "verified"})
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            projects = dict(zip(map(str, ids), pool.map(fetch, ids)))
        snapshot = {"checkedOn": datetime.now(timezone.utc).date().isoformat(), "projects": projects}
    except (OSError, HTTPException, KeyError, TypeError, ValueError, RecursionError):
        seed = read_snapshot(target)
        snapshot = read_snapshot(args.previous) if args.previous else None
        if total(snapshot, ids) is None or (
            total(seed, ids) is not None and snapshot["checkedOn"] <= seed["checkedOn"]
        ):
            print("::warning::Incomplete CFWidget data. Keeping the bundled snapshot.", file=sys.stderr)
            return
        print("::warning::Incomplete CFWidget data. Keeping the last published snapshot.", file=sys.stderr)
        snapshot = {
            "checkedOn": snapshot["checkedOn"],
            "projects": {str(i): snapshot["projects"][str(i)] for i in ids},
        }
    target.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
