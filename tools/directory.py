"""Build the static directory and its public exports from reviewed project records."""

import hashlib
import json
import re
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote

if __package__:
    from . import directory_downloads
    from .registration import FORM
else:
    import directory_downloads
    from registration import FORM

SOURCE = Path(__file__).resolve().parents[1] / "site" / "addons"
PUBLIC = "https://simonjacknine.github.io/addongazette/addons/"
STATUS = {"verified": "Verified", "review": "Needs review", "archived": "Archived"}
VERSION = r"[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}"
REPO = r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*"


def require(condition, message):
    if not condition:
        raise ValueError(f"Directory: {message}")


def validate(projects):
    """Only allow known fields and public identifiers. Derive URLs at render time."""
    require(isinstance(projects, list), "expected a projects array")
    required = {
        "projectId",
        "slug",
        "name",
        "folder",
        "category",
        "description",
        "flavor",
        "status",
        "version",
        "checkedOn",
    }
    seen = set()
    for item in projects:
        require(
            isinstance(item, dict) and set(item) - {"github", "image", "fileId"} == required,
            "invalid project fields",
        )
        require("fileId" in item or "github" in item, "missing release evidence")
        for key in item.keys() & {"projectId", "fileId"}:
            require(type(item[key]) is int and 0 < item[key] <= 2147483647, f"invalid {key}")
        for key in ("name", "description", "category"):
            text = item[key]
            require(
                isinstance(text, str)
                and text
                and text == text.strip()
                and text.isprintable()
                and len(text) <= {"name": 80, "description": 180, "category": 32}[key],
                f"invalid {key}",
            )
        for key, pattern in (
            ("slug", r"[a-z0-9]+(?:-[a-z0-9]+)*"),
            ("folder", r"!*[a-zA-Z0-9_][a-zA-Z0-9_-]{0,127}"),
            ("version", VERSION),
            ("checkedOn", r"\d{4}-\d{2}-\d{2}"),
        ):
            require(
                isinstance(item[key], str) and re.fullmatch(pattern, item[key]), f"invalid {key}"
            )
        date.fromisoformat(item["checkedOn"])
        require(isinstance(item["status"], str) and item["status"] in STATUS, "invalid status")
        if "image" in item:
            image = item["image"]
            require(
                isinstance(image, dict)
                and image.keys() == {"source", "sha256"}
                and isinstance(image["sha256"], str)
                and re.fullmatch(r"[a-f0-9]{64}", image["sha256"]),
                "invalid image fields",
            )
            source = image["source"]
            require(
                isinstance(source, str)
                and ".." not in source
                and re.fullmatch(
                    r"https://(?:media\.forgecdn\.net/avatars/(?:thumbnails/)?[0-9/]+|"
                    r"raw\.githubusercontent\.com/[a-zA-Z0-9_./-]+)\.(?:png|jpe?g|webp)",
                    source,
                ),
                "expected an original CurseForge or GitHub image URL",
            )
        require(item["flavor"] == "WoW Forever", "unsupported Gazette flavor")
        require(len(item["folder"]) <= 128, "invalid folder length")
        require(
            item["folder"].lower()
            not in (
                "addongazette",
                "gazetteexamplebasic",
                "gazetteexampleexistingchangelog",
                "gazetteexamplelocalized",
                "gazetteexamplemarkdown",
                "gazetteexamplestructured",
            ),
            "exclude Gazette and bundled examples",
        )
        for key in ("projectId", "slug", "folder"):
            value = (key, str(item[key]).casefold())
            require(value not in seen, f"duplicate {key}")
            seen.add(value)
        if "github" in item:
            github = item["github"]
            patterns = {
                "repository": REPO,
                "tag": r"[A-Za-z0-9][A-Za-z0-9_./+-]{0,127}",
                "asset": r"[A-Za-z0-9_!][A-Za-z0-9_.!+-]{0,159}\.zip",
                "digest": r"sha256:[0-9a-f]{64}",
            }
            require(
                isinstance(github, dict) and github.keys() == patterns.keys(),
                "invalid GitHub fields",
            )
            for key, pattern in patterns.items():
                require(
                    isinstance(github[key], str)
                    and ".." not in github[key]
                    and re.fullmatch(pattern, github[key]),
                    f"invalid GitHub {key}",
                )
            require(github["repository"].lower() != "simonjacknine/addongazette", "exclude Gazette")
    return sorted(projects, key=lambda p: (p["name"].casefold(), p["projectId"]))


def load():
    return validate(json.loads((SOURCE / "addons.json").read_text(encoding="utf-8"))["projects"])


def curseforge(item):
    return "https://www.curseforge.com/wow/addons/" + item["slug"]


def download(item):
    """CurseForge selects the file. The original review never pins a player's download."""
    return curseforge(item) + "/download/"


def markdown(projects):
    def plain(text):
        return re.sub(r"([\\`*{}\[\]()_|>~])", r"\\\1", escape(text, quote=False))

    lines = [
        "## Addons with Addon Gazette support",
        "",
        (
            "On **WoW Forever**, install an addon below alongside Gazette. Open `/gazette` "
            "and select its star in the catalog to follow its patch notes."
        ),
        "",
    ]
    for item in projects:
        lines.append(
            f"- [{plain(item['name'])}]({curseforge(item)}) — {plain(item['description'])} "
            f"Verified since {plain(item['version'])} · [Download]({download(item)})"
        )
    lines.extend(["", f"[Browse the addon directory]({PUBLIC}) · [List your addon]({FORM})", ""])
    return "\n".join(lines)


def badge(label):
    width = max(80, 14 + 7 * len(label))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{109 + width}" height="22" role="img" aria-label="Addon Gazette · {label}">
  <rect width="100%" height="22" rx="4" fill="#122c30"/>
  <path d="M109 0h{width - 4}q4 0 4 4v14q0 4-4 4H109" fill="#6edbc3"/>
  <path d="M13 7Q10 5 6 6v10q4-1 7 1 3-2 7-1V6q-4-1-7 1v10" fill="none" stroke="#ffda95" stroke-width="1.25"/>
  <g font-family="Verdana,Arial,sans-serif" font-size="11">
    <text x="25" y="15" fill="#fff4db">Addon Gazette</text>
    <text x="{109 + width / 2}" text-anchor="middle" y="15" fill="#082c28">{label}</text>
  </g>
</svg>
"""


def image_path(item):
    return "images/" + str(item["projectId"]) + Path(item["image"]["source"]).suffix


def display_date(value):
    checked = date.fromisoformat(value)
    month = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][
        checked.month - 1
    ]
    return f"{checked.day} {month} {checked.year}"


def download_metric(verified, out):
    snapshot = directory_downloads.read_snapshot(SOURCE / "downloads.json")
    total = directory_downloads.total(snapshot, [p["projectId"] for p in verified])
    if total is None:
        return "Downloads unavailable"
    (out / "downloads.json").write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    checked = display_date(snapshot["checkedOn"])
    return (
        f'<span title="All-time CurseForge downloads across all versions of these addons. '
        f'Checked {checked} UTC."><strong>{total:,}</strong> download{"s" if total != 1 else ""}</span>'
    )


def card(template, item):
    data = {k: escape(str(v)) for k, v in item.items() if k not in ("github", "image")}
    data.update(statusText=STATUS[item["status"]], project=curseforge(item))
    data["date"] = display_date(item["checkedOn"])
    data["symbol"] = {
        "Utility": "tools", "Professions": "anvil", "Maps": "map", "Unit Frames": "group",
        "Achievements": "medal", "Economy": "coins",
    }.get(item["category"], "tiles")
    # Keep the plugin family visible even when the name or description is clipped.
    data["title"] = data["name"].removesuffix(" (DaylightUI Plugin)")
    data["family"] = " · DaylightUI" if data["title"] != data["name"] else ""
    data["summary"] = data["description"]
    if data["family"]:
        data["summary"] = data["summary"].removesuffix(" Requires DaylightUI.")
    data["image"] = (
        (f'<img src="{image_path(item)}" alt="" width="60" height="60" loading="lazy">')
        if "image" in item
        else ""
    )
    evidence = []
    if "fileId" in item:
        evidence.append(f'<a href="{data["project"]}/files/{data["fileId"]}">CurseForge file</a>')
    if github := item.get("github"):
        url = f"https://github.com/{github['repository']}/releases/tag/{quote(github['tag'], safe='')}"
        evidence.append(f'<a href="{url}">GitHub release</a>')
    data["evidence"] = " · ".join(evidence)
    data["download"] = data["badge"] = ""
    if item["status"] == "verified":
        data["statusText"] = f'Verified since {data["version"]}'
        data["download"] = (
            f'<a class="download" href="{download(item)}" '
            f'aria-label="Download {data["name"]} on CurseForge">'
            '<svg aria-hidden="true"><use href="#download-icon"/></svg>Download</a>'
        )
        snippet = f"[![Addon Gazette]({PUBLIC}badge.svg)]({PUBLIC}#addon-{data['projectId']})"
        data["badge"] = (
            f'<button type="button" class="copy-badge" data-copy="{snippet}" hidden>Copy README badge</button>'
        )
    return template.substitute(data)


def render(out):
    projects = load()
    verified = [p for p in projects if p["status"] == "verified"]
    count = len(verified)
    out.mkdir(parents=True, exist_ok=True)
    for item in projects:
        if "image" in item:
            path = image_path(item)
            raw = (SOURCE / path).read_bytes()
            require(
                hashlib.sha256(raw).hexdigest() == item["image"]["sha256"], "image digest mismatch"
            )
            (out / path).parent.mkdir(exist_ok=True)
            (out / path).write_bytes(raw)
            notice = Path(path).with_suffix(".LICENSE.txt")
            if (SOURCE / notice).is_file():
                (out / notice).write_bytes((SOURCE / notice).read_bytes())
    (out / "addons.json").write_text(
        json.dumps({"projects": projects}, ensure_ascii=False, indent=2) + "\n"
    )
    (out / "CurseForge.md").write_text(markdown(verified))
    (out / "badge.svg").write_text(badge("supported"))
    (out / "count.svg").write_text(badge(f"{count} addon" + ("" if count == 1 else "s")))
    template = Template((SOURCE / "card.html").read_text())
    categories = sorted({p["category"] for p in projects})
    values = {
        "cards": "\n".join(card(template, p) for p in projects),
        "icons": (SOURCE / "icons.svg").read_text(),
        "categories": "".join(f"<option>{escape(c)}</option>" for c in categories),
        "form": FORM,
        "count": count,
        "downloads": download_metric(verified, out),
        "plural": "" if count == 1 else "s",
        "statusHidden": "hidden" if count == len(projects) else "",
    }
    return Template((SOURCE / "index.html").read_text()).substitute(values)
