"""Turn static release evidence into review drafts. Never modify the public directory."""

import json
import os
import re
from dataclasses import dataclass
from urllib.parse import quote

if __package__:
    from . import directory, discovery_project
else:
    import directory
    import discovery_project

REPOSITORY = "simonjacknine/addongazette"
HOME = f"https://github.com/{REPOSITORY}"
CLIENTS = {c.product: c.name for c in directory.CLIENTS}
FIELDS = {"name": 80, "author": 80, "category": 32, "description": 180}
REQUIRED = {"folder", "clients", "provider", "version", "digest", "checkedOn"}
OPTIONAL = {"github", "projectId", "slug", "fileId", *FIELDS}


def clean(value, size):
    """Treat public TOC text as untrusted, even in previews and issue titles."""
    value = re.sub(r"\|c[0-9a-f]{8}|\|r", "", value, flags=re.I)
    value = " ".join(value.split())
    if (not value or not value.isprintable() or len(value) > size
            or re.search(r"[@#`<>\\\[\]{}]|://|www\.|\|", value, re.I)):
        return None
    return value


def validate(record):
    if (not isinstance(record, dict) or not REQUIRED <= record.keys() <= REQUIRED | OPTIONAL
            or not all(isinstance(record[k], str) for k in (REQUIRED - {"clients"}) | (FIELDS.keys() & record.keys()))
            or not isinstance(record["clients"], list) or not record["clients"]
            or not all(isinstance(c, str) and c in CLIENTS for c in record["clients"])
            or not re.fullmatch(r"!*[a-zA-Z0-9_][a-zA-Z0-9_-]*", record["folder"])
            or len(record["folder"]) > 128
            or not re.fullmatch(r"[a-zA-Z0-9_!./+ -]{1,250}\.lua", record["provider"], re.I)
            or any(part in {"", ".", ".."} for part in record["provider"].split("/"))
            or not re.fullmatch("sha256:[a-f0-9]{64}", record["digest"])):
        raise ValueError("Invalid discovery evidence")
    if "projectId" in record and (type(record["projectId"]) is not int or not 0 < record["projectId"] <= 2147483647):
        raise ValueError("Invalid project ID")
    if "slug" in record and (not isinstance(record["slug"], str) or len(record["slug"]) > 128
                             or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", record["slug"])):
        raise ValueError("Invalid slug")
    if "fileId" in record and not {"slug", "projectId"} <= record.keys():
        raise ValueError("Missing CurseForge project")
    # Placeholder versions (e.g. @project-version@) stay null in the draft.
    directory.validate_release(dict(record, version="unknown"))
    if "github" in record and record["github"]["digest"] != record["digest"]:
        raise ValueError("Inconsistent GitHub digest")


def keys(record):
    return {f"{key}:{str(record[field]).lower()}" for key, field in (
        ("folder", "folder"), ("cf", "projectId"), ("slug", "slug")
    ) if field in record}


def exclusions():
    """Private, one project key per line. A malformed opt-out must stop a scan."""
    entries = {item.strip().lower() for item in os.getenv("DIRECTORY_EXCLUSIONS", "").splitlines()
               if item.strip()}
    if not all(re.fullmatch(rf"repo:{directory.REPO}|cf:[1-9][0-9]*|slug:[a-z0-9-]+|folder:!*[a-z0-9_-]+", k)
               for k in entries):
        raise ValueError("Invalid directory exclusion. Check the private project keys.")
    return entries


def group(records, projects, enrich=False, warnings=None, excluded=frozenset()):
    """Join assets and sources transitively. A repository can ship several addons."""
    known = {"cf:1870178", "slug:addon-gazette", "folder:addongazette"}
    for project in projects:
        known.update(keys(project))
    groups = []
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("github", {}), dict):
            raise ValueError("Invalid discovery record")
        if str(record.get("github", {}).get("repository", "")).lower() == REPOSITORY:
            continue
        validate(record)
        if record["folder"].lower().startswith("gazetteexample"):
            continue
        ids = keys(record)
        joined = [record]
        for previous, items in groups.copy():
            if ids & previous:
                ids.update(previous)
                joined.extend(items)
                groups.remove((previous, items))
        groups.append((ids, joined))

    result, conflicts = [], []
    lookups = 0
    for ids, items in groups:
        repos = {"repo:" + r["github"]["repository"].lower() for r in items if "github" in r}
        if ids & known or (ids | repos) & excluded:
            continue
        if any(len({r[f] for r in items if f in r}) > 1 for f in ("projectId", "slug")):
            if warnings is None:
                raise ValueError("Conflicting CurseForge identities. Inspect candidates.json.")
            conflicts.append(f"- `{items[0]['folder']}` · conflicting CurseForge identities, review `candidates.json`")
            continue
        if enrich and lookups < 20 and not any("slug" in r for r in items):
            project_id = next((r["projectId"] for r in items if "projectId" in r), None)
            if project_id:
                lookups += 1
                details = discovery_project.lookup(project_id)
                if details:
                    items[0].update(details)
                    validate(items[0])
                    ids.update(keys(items[0]))
                    if ids & known:
                        continue
        result.append(items)
    # A resolved slug can join two groups, match a known project or reveal an exclusion.
    if enrich and lookups:
        return group(records, projects, warnings=warnings, excluded=excluded)
    if warnings is not None:
        warnings.extend(conflicts)
    return result


@dataclass
class Draft:
    entry: dict
    identities: set
    repositories: set
    body: str

    @property
    def title(self):
        return f"[Discovery] New Addon Gazette integration detected – {self.entry['name']}"


def draft(items):
    """Select one piece of evidence per client, keeping byte-identical links together."""
    def first(key):
        return next((r[key] for r in items if r.get(key)), None)

    folders = sorted({r["folder"] for r in items}, key=str.lower)
    folder = folders[0]
    identities = set().union(*(keys(r) for r in items))
    repos = {r["github"]["repository"].lower() for r in items if "github" in r}
    details = {field: clean(first(field) or "", limit) for field, limit in FIELDS.items()}
    author = details.pop("author")
    details["name"] = details["name"] or folder
    entry = dict(projectId=first("projectId"), slug=first("slug"), folder=folder if len(folders) == 1 else None,
                 **details, status="review")
    if not author and first("github"):
        author = first("github")["repository"].split("/")[0] + " (repository owner)"

    checks, evidence, seen = [], [], set()
    for r in sorted(items, key=lambda x: ("github" not in x, x["digest"], x["provider"])):
        products = [p for p in CLIENTS if p in r["clients"] and p not in seen]
        if not products:
            continue
        seen.update(products)
        flavors = [CLIENTS[p] for p in products]
        version = r["version"] if re.fullmatch(directory.VERSION, r["version"]) else None
        check = {"version": version, "checkedOn": r["checkedOn"]}
        links = []
        same = [other for other in items if other["digest"] == r["digest"]]
        for key in ("github", "fileId"):
            if value := next((other[key] for other in same if key in other), None):
                check[key] = value
        if gh := check.get("github"):
            url = f"https://github.com/{gh['repository']}/releases/tag/{quote(gh['tag'], safe='')}"
            links.append(f"[{gh['repository']} · `{gh['asset']}`]({url})")
        if file_id := check.get("fileId"):
            links.append(f"[CurseForge file {file_id}]({directory.curseforge(entry)}/files/{file_id})")
        evidence.extend([
            f"- **{', '.join(flavors)}** · `{version or 'version unknown'}` · {r['checkedOn']} · " + " · ".join(links),
            f"  - `{r['folder']}/{r['provider']}` · `{r['digest']}`",
        ])
        if "flavor" not in entry:
            entry.update(flavor=flavors.pop(0), **check)
        if flavors:
            checks.append(dict(flavors=flavors, **check))
    if checks:
        entry["additionalChecks"] = checks
    missing = [k for k, v in entry.items() if v is None]
    if any(c["version"] is None for c in checks):
        missing.append("additionalChecks.version")
    if not missing:
        directory.validate([entry])

    project = "CurseForge project unknown"
    if entry["slug"]:
        project = f"[CurseForge]({directory.curseforge(entry)})"
    elif entry["projectId"]:
        project = f"[CurseForge project {entry['projectId']}](https://www.curseforge.com/projects/{entry['projectId']})"
    body = [
        f"### `{entry['name']}` · {project}",
        "",
        f"Author or owner · `{author or 'unknown'}`",
        "",
        "A stable game ZIP loads Lua through its TOC with both a registration call and "
        "`AddonGazettePendingV1`. In-game behavior still needs review.",
        "",
        *evidence,
        "",
        f"### [Directory entry]({HOME}/blob/main/site/addons/addons.json) · draft",
        "",
    ]
    if missing:
        body.extend(["Complete the null fields before validation · " + ", ".join(f"`{k}`" for k in missing), ""])
    commands = " and ".join(f"`/gazette check {name}`" for name in folders)
    body.extend([
        "```json", json.dumps(entry, indent=2, ensure_ascii=False), "```", "",
        "### Review", "",
        f"- [ ] Confirm the project, author and [verify the ZIP]({HOME}/blob/main/docs/DIRECTORY.md#maintain-the-list) for each client.",
        f"- [ ] Check the actual notes with {commands} and confirm the version.",
        "- [ ] Review the metadata, complete any missing fields and set `status` to `verified` only after approval.",
        "- [ ] Update `site/addons/addons.json`, run `python3 tools/build.py` and review the directory card.",
    ])
    return Draft(entry, identities, repos, "\n".join(body))
