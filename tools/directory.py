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
    from .clients import CLIENTS
    from .registration import FORM
else:
    import directory_downloads
    from clients import CLIENTS
    from registration import FORM

SOURCE = Path(__file__).resolve().parents[1] / "site" / "addons"
PUBLIC = "https://simonjacknine.github.io/addongazette/addons/"
READER = "https://www.curseforge.com/wow/addons/addon-gazette"
INSTALL = (f'<a class="install" href="{READER}">'
           '<svg aria-hidden="true"><use href="#download-icon"/></svg>Install Addon Gazette</a>')
CLIENT_BY_NAME = {client.name: client for client in CLIENTS}
STATUS = {"verified": "Verified", "review": "Needs review", "archived": "Archived"}
VERSION = r"[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}"
REPO = r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*"


def require(condition, message):
    if not condition:
        raise ValueError(f"Directory: {message}")


def checks(item):
    """Preserve the original review. One additional ZIP can cover multiple clients."""
    yield [item["flavor"]], item
    for extra in item.get("additionalChecks", []):
        yield extra["flavors"], extra


def validate_checks(item):
    if "additionalChecks" in item:
        extra = item["additionalChecks"]
        require(isinstance(extra, list) and extra, "expected additional client checks")
        for record in extra:
            require(
                isinstance(record, dict)
                and record.keys() - {"github", "fileId"} == {"flavors", "version", "checkedOn"},
                "invalid client check fields",
            )
    seen = set()
    for flavors, record in checks(item):
        require(isinstance(flavors, list) and flavors, "expected clients for each check")
        for name in flavors:
            require(isinstance(name, str) and name in CLIENT_BY_NAME, "unsupported Gazette flavor")
            require(name not in seen, "duplicate client check")
            seen.add(name)
        validate_release(record)


def validate_release(item):
    require("fileId" in item or "github" in item, "missing release evidence")
    if "fileId" in item:
        require(type(item["fileId"]) is int and 0 < item["fileId"] <= 2147483647, "invalid fileId")
    for key, pattern in (("version", VERSION), ("checkedOn", r"\d{4}-\d{2}-\d{2}")):
        require(isinstance(item[key], str) and re.fullmatch(pattern, item[key]), f"invalid {key}")
    date.fromisoformat(item["checkedOn"])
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
            isinstance(item, dict) and set(item) - {"github", "image", "fileId", "additionalChecks"} == required,
            "invalid project fields",
        )
        validate_checks(item)
        project_id = item["projectId"]
        require(type(project_id) is int and 0 < project_id <= 2147483647, "invalid projectId")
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
        ):
            require(
                isinstance(item[key], str) and re.fullmatch(pattern, item[key]), f"invalid {key}"
            )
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
            f"[Install Addon Gazette]({READER}) alongside a listed addon for your client. Open `/gazette` "
            "and select its star in the catalog to follow its patch notes."
        ),
        "",
    ]
    for item in projects:
        clients = " · ".join(
            f"Verified since {plain(record['version'])} for {', '.join(names)}"
            for names, record in checks(item)
        )
        lines.append(
            f"- [{plain(item['name'])}]({curseforge(item)}) — {plain(item['description'])} "
            f"{clients} · [Download {plain(item['name'])}]({download(item)})"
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


def download_metric(snapshot, total, out):
    if total is None:
        (out / "downloads.json").unlink(missing_ok=True)
        return ("Downloads unavailable for one or more verified addons. "
                "Individual counts cover all versions and clients, including downloads before Gazette support.")
    (out / "downloads.json").write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    checked = display_date(snapshot["checkedOn"])
    return (
        f'<strong>{total:,}</strong> lifetime CurseForge download{"s" if total != 1 else ""} '
        f'across all versions and clients of the listed verified addons, including downloads before Gazette support. '
        f'This total cannot tell us how many players use Gazette. Checked {checked} UTC.'
    )


def evidence_html(project, flavors, record):
    links = []
    if "fileId" in record:
        links.append(f'<a href="{project}/files/{record["fileId"]}">CurseForge file</a>')
    if github := record.get("github"):
        url = f"https://github.com/{github['repository']}/releases/tag/{quote(github['tag'], safe='')}"
        links.append(f'<a href="{url}">GitHub release</a>')
    checked = record["checkedOn"]
    return (
        f'<p><strong>{escape(", ".join(flavors))}</strong><br>'
        f'First checked on <time datetime="{checked}">{display_date(checked)}</time> '
        f'with version {escape(record["version"])}.<br>{" · ".join(links)}</p>'
    )


def card(template, item, downloads):
    data = {k: escape(str(v)) for k, v in item.items() if isinstance(v, (str, int))}
    data.update(statusText=STATUS[item["status"]], project=curseforge(item))
    versions = {CLIENT_BY_NAME[name].product: record["version"]
                for names, record in checks(item) for name in names}
    data["products"] = escape(json.dumps(versions))
    data["clients"] = " · ".join(escape(name) for names, _ in checks(item) for name in names)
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
    data["evidence"] = "".join(evidence_html(data["project"], names, record)
                               for names, record in checks(item))
    data["download"] = data["downloadCount"] = data["badge"] = data["reader"] = ""
    if item["status"] == "verified":
        data["statusText"] = f'Verified since {data["version"]}'
        if downloads is not None:
            data["downloadCount"] = (
                f'<p class="download-count"><data value="{downloads}">{downloads:,}</data> '
                f'CurseForge download{"s" if downloads != 1 else ""}</p>'
            )
        data["reader"] = (
            f'<div class="reader">{INSTALL}'
            f'<p>Enable both addons, type <code>/gazette</code> and follow {data["title"]}.</p></div>'
        )
        download_label = f'Download {data["name"]} on CurseForge'
        data["download"] = (
            f'<a class="download" href="{download(item)}" '
            f'aria-label="{download_label}" title="{download_label}">'
            '<svg aria-hidden="true"><use href="#download-icon"/></svg></a>'
        )
        snippet = f"[![Addon Gazette]({PUBLIC}badge.svg)]({PUBLIC}#addon-{data['projectId']})"
        data["badge"] = (
            f'<button type="button" class="copy-badge" data-copy="{snippet}" hidden>Copy README badge</button>'
            f'<a class="studio" href="../index.html?project={data["projectId"]}#publish">Get the verified badge</a>'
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
    snapshot = directory_downloads.read_snapshot(SOURCE / "downloads.json")
    counts, total = directory_downloads.summarize(snapshot, (p["projectId"] for p in verified))
    # load() is alphabetical. A stable sort preserves that order for ties and missing counts.
    ranked = sorted(projects, key=lambda p: counts.get(p["projectId"], -1), reverse=True)
    values = {
        "cards": "\n".join(card(template, p, counts.get(p["projectId"])) for p in ranked),
        "icons": (SOURCE / "icons.svg").read_text(),
        "categories": "".join(f"<option>{escape(c)}</option>" for c in categories),
        "clients": "".join(f'<option value="{client.product}">{escape(client.name)}</option>'
                           for client in CLIENTS),
        "install": INSTALL,
        "form": FORM,
        "count": count,
        "downloads": download_metric(snapshot, total, out),
        "plural": "" if count == 1 else "s",
        "statusHidden": "hidden" if count == len(projects) else "",
    }
    return Template((SOURCE / "index.html").read_text()).substitute(values)
