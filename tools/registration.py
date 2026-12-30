"""Prepare opt-in Action outputs locally. Submitting the issue stays with the author."""
import json
import os
import re
import sys
from urllib.parse import quote, urlencode

FORM = "https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml"


def repository_visibility(env):
    """Only trust a complete GitHub event for the repository running the workflow."""
    repo = env.get("GITHUB_REPOSITORY", "")
    if not repo or repo.lower() != env.get("GAZETTE_CALLER", "").lower():
        return None
    visibility = env.get("GAZETTE_VISIBILITY")
    if (visibility, env.get("GAZETTE_PRIVATE")) in (("public", "false"), ("private", "true")):
        return visibility
    return None


def outputs(env):
    result = {}
    enabled = env.get("GAZETTE_DIRECTORY", "false").lower()
    if enabled not in ("true", "false"):
        raise ValueError("directory-registration must be true or false")
    if enabled == "true":
        if env["GAZETTE_MODE"] not in ("generate", "verify-zip", "validate"):
            raise ValueError("Use directory-registration with generate, validate or verify-zip")
        project = env.get("GAZETTE_PROJECT_ID", "")
        if not re.fullmatch(r"[1-9][0-9]{0,9}", project):
            raise ValueError("Set curseforge-project-id to the numeric ID of your addon")
        fields = {"title": f"[Directory] CurseForge #{project}",
                  "project": f"https://www.curseforge.com/projects/{project}"}
        repo = env.get("GITHUB_REPOSITORY", "")
        tag = env.get("GAZETTE_TAG")
        if not tag and env.get("GITHUB_REF_TYPE") == "tag":
            tag = env.get("GITHUB_REF_NAME")
        if (
            repository_visibility(env) == "public"
            and not env.get("GAZETTE_REPO")
            and env.get("GAZETTE_ALLOW_DRAFTS", "false") == "false"
            and re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII)
            and tag and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./+-]{0,127}", tag)
            and ".." not in tag
        ):
            fields["release"] = f"https://github.com/{repo}/releases/tag/{quote(tag, safe='')}"
        result["directory-url"] = FORM + "&" + urlencode(fields)
    slug = env.get("GAZETTE_SLUG", "")
    dependency = env.get("GAZETTE_DEPENDENCY", "true")
    if dependency not in ("true", "false"):
        raise ValueError("optional-dependency must be true or false")
    if dependency == "false" or env.get("GAZETTE_NAME", "").lower() == "addongazette":
        return result
    if env.get("GAZETTE_MODE") in ("generate", "validate", "verify-zip"):
        slug = slug or "addon-gazette"
    if slug:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 128:
            raise ValueError("Use the published Addon Gazette CurseForge slug")
        result["curseforge-relation"] = json.dumps(
            {"slug": slug, "type": "optionalDependency"}, separators=(",", ":")
        )
    return result


if __name__ == "__main__":
    try:
        values = outputs(os.environ)
    except ValueError as exc:
        sys.exit(str(exc))
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        for name, value in values.items():
            print(f"{name}={value}", file=output)
    if "directory-url" in values and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print(f"### [List your addon in Addon Gazette]({values['directory-url']})\n\n"
                  "Check both public links after publishing. Submit once per addon. "
                  "Already listed? Skip this form for future releases. "
                  "No issue has been opened.", file=summary)
