"""Optional CFWidget metadata for a directory draft. No credentials or redirects."""

import json
import re
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from .directory_downloads import MAX_BYTES
else:
    from directory_downloads import MAX_BYTES


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise OSError("Unexpected CFWidget redirect")


def lookup(project_id: int) -> dict:
    """Only return public details for this exact WoW addon, or leave them for review."""
    if type(project_id) is not int or not 0 < project_id <= 2147483647:
        return {}
    request = Request(f"https://api.cfwidget.com/{project_id}",
                      headers={"User-Agent": "AddonGazette-directory/1.0"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=5) as response:
            if response.status != 200:  # Includes 202 when CFWidget queues a new project.
                return {}
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return {}
        data = json.loads(raw)
    except (OSError, HTTPException, ValueError, RecursionError):
        return {}

    if (not isinstance(data, dict) or type(data.get("id")) is not int or data["id"] != project_id
            or data.get("game") != "wow" or data.get("type") != "Addons"):
        return {}
    urls = data.get("urls")
    if not isinstance(urls, dict):
        return {}
    url = urls.get("curseforge") or urls.get("project")
    match = re.fullmatch(r"https://(?:www\.)?curseforge\.com/wow/addons/([a-z0-9]+(?:-[a-z0-9]+)*)/?",
                         url) if isinstance(url, str) else None
    if not match or len(match[1]) > 128:
        return {}

    details = {"slug": match[1]}
    categories = data.get("categories")
    category = categories[0] if isinstance(categories, list) and categories else None
    for field, value, limit in (("name", data.get("title"), 80), ("description", data.get("summary"), 180),
                                ("category", category, 32)):
        if (isinstance(value, str) and 0 < len(value) <= limit and value == value.strip()
                and value.isprintable() and not re.search(r"[@<>`]|\]\(|https?://", value, re.I)):
            details[field] = value
    members = data.get("members")
    if isinstance(members, list):
        for member in members:
            if isinstance(member, dict) and member.get("title") == "Owner":
                alias = member.get("username")
                if isinstance(alias, str) and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}", alias):
                    details["author"] = alias
                break
    return details
