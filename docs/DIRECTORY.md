# Addon Gazette directory

[Browse WoW Forever addons](https://simonjacknine.github.io/addongazette/addons/) · [List your addon](https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml) · [Provider Studio](https://simonjacknine.github.io/addongazette/)

We check each WoW Forever integration once, when the addon joins the directory.
**Verified since** shows the version we first checked. **Download** opens the
current download on CurseForge. The [reader supports five clients](../README.md#install).
Check the addon's project page for its supported clients.

## List your addon

1. Publish a WoW Forever build that includes your [provider](QUICKSTART.md). Enable both addons in game and run `/gazette check MyAddon` with the actual folder name. Look for `ready` and your version.
2. [Submit two public links](https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml) for the CurseForge project and a release that includes the integration. A CurseForge file or a GitHub release with a game ZIP works. Mention any custom provider path in the notes.
3. After review, open **Details → Copy README badge** on your card. The badge links straight to your entry, even if the project name changes.

**Submit once per addon.** Future releases need no new submission. Handwritten providers are welcome. Use the same form to report a rename, a broken integration or a request to archive the listing. Keep API keys and private links out of the issue. The directory uses public release information. It collects no player or installation data.

## Get the form link in your workflow

In Provider Studio, open **GitHub workflow → List your addon after publishing** and enter your numeric CurseForge project ID. For an existing [workflow](GENERATION.md), add the last two inputs below to a successful `validate`, `generate` or `verify-zip` step. Replace the sample ID with your own.

```yaml
- uses: simonjacknine/addongazette@66d47ca7fdfa7018fd8f6d12f82c2a7e8090f971
  id: check
  with:
    mode: verify-zip
    archive: dist/MyAddon.zip
    toc: dist/MyAddon/MyAddon.toc
    gazette-curseforge-slug: addon-gazette
    directory-registration: 'true'
    curseforge-project-id: '123456'
```

The opt-in step writes a link to the job summary and `${{ steps.check.outputs.directory-url }}`. The project ID opens a stable CurseForge redirect. For tag builds, the step can suggest a GitHub release URL. Check both links and submit after publishing. The action never posts issues or requests cross-repository write access.

Once listed, you can remove the two directory inputs. Keep your usual provider and package checks in your own release workflow.

## Optional CurseForge dependency

[Addon Gazette](https://www.curseforge.com/wow/addons/addon-gazette) uses
project ID `1870178` and slug `addon-gazette`. Players can keep using your
addon without Gazette. In [BigWigs mode](BIGWIGS.md), the 1.4.0 Action
adds the optional relation to the working copy of the metadata by default.
For manual builds you can also include it in your own `.pkgmeta`.

```yaml
optional-dependencies:
  - addon-gazette
```

With a custom uploader, use the 1.4.0 Action or later. It returns
`curseforge-relation` by default on `generate`, `validate` and `verify-zip`.
Earlier revisions require `gazette-curseforge-slug: addon-gazette`.
Use `optional-dependency: 'false'` to suppress the output and any automatic
addition. This preserves manually configured relations. The directory
submission link remains opt-in.

```yaml
env:
  GAZETTE_RELATION: ${{ steps.check.outputs.curseforge-relation }}
```

Merge the entry into the complete metadata for the file before sending it to the [CurseForge Upload API](https://support.curseforge.com/support/solutions/articles/9000197321-curseforge-upload-api).

```python
import json
import os

if raw := os.getenv("GAZETTE_RELATION"):
    relation = json.loads(raw)
    projects = metadata.setdefault("relations", {}).setdefault("projects", [])
    if not any(item.get("slug") == relation["slug"] for item in projects):
        projects.append(relation)
```

For an existing file, preserve its current relations and include `fileID` when calling `update-file`. The Gazette action only prepares metadata. Your upload job controls credentials and publication.

## Verification

**Verified since 1.0.1** means we confirmed Gazette support in version **1.0.1** when adding the project. Support may have started earlier. We do not retest each update. **Details** shows the full name and description, the original check date, the release sources and a command to check your installed copy.

**Download** always uses `https://www.curseforge.com/wow/addons/<slug>/download/`. CurseForge chooses the file. If an author publishes on GitHub first, CurseForge may still offer an older build. Check the version and game client on the project page if the addon is missing from Gazette.

For the initial three projects we inspected the GitHub game ZIPs, checked their SHA-256 digests and compared filenames, versions and flavor with their CurseForge file pages. That comparison alone does not establish byte equality. A TOC marker, an Action reference or an optional dependency is a discovery hint. Confirm the provider itself before listing an addon.

## Maintain the list

For a new submission, download the public WoW Forever game ZIP and inspect it locally.

```sh
python3 tools/audit_directory.py --verify-zip MyAddon.zip --folder MyAddon
```

The offline check prefers `MyAddon_Camelot.toc` or `MyAddon-Camelot.toc`
for WoW Forever, then falls back to `MyAddon.toc`. Conflicting aliases
require review. It reads the effective TOC and `GazetteProvider.lua`, looks for interface 16001, registration and pending queue support, and reports the version and SHA-256 digest. It never executes addon Lua. Inspect the provider and registration path before accepting the entry. Review custom layouts manually.

- Edit [addons.json](../site/addons/addons.json). Reuse the numeric `projectId` across renames. Record the current slug, exact technical folder, category, short description and `WoW Forever` flavor.
- Set `version` and `checkedOn` to the version and UTC date of the first successful review. Record the original CurseForge `fileId`, a `github` block with repository, tag, game ZIP name and SHA-256 digest, or both. These fields document the original review. Leave them unchanged when new releases ship. Only the project slug determines the download URL.
- Only use the project's original artwork from CurseForge or GitHub when available for redistribution. Save the original bytes as `site/addons/images/PROJECT_ID.png` (or the matching JPEG or WebP extension) and record `image.source` and `image.sha256`. Place any required license notice alongside it as `PROJECT_ID.LICENSE.txt`. The build publishes both files together. Omit `image` entirely if unavailable.
- Use `verified` for a confirmed integration, `review` for unresolved discrepancies or `archived` for dropped support. Only verified entries receive download links, badges and a place in the count and CurseForge list. Existing links use `#addon-PROJECT_ID`.
- Run `python3 tools/build.py` and review `dist/pages/addons/`. The [provider checks](../.github/workflows/providers.yml) publish the rebuilt Studio and directory from approved changes on `main`. Copy the [generated Markdown](https://simonjacknine.github.io/addongazette/addons/CurseForge.md) into the CurseForge description or use the permanent directory link.

### Directory totals

The two badges count verified projects and their combined lifetime CurseForge downloads across all versions and game clients. Each project ID counts once. Searching or filtering changes only the result count. The total includes downloads from before an addon added Gazette support.

[Provider checks](../.github/workflows/providers.yml) refreshes the counts on pushes to `main` and daily at 05:17 UTC. The build reads each project's `downloads.total` from [CFWidget](https://cfwidget.com/#api) and publishes a [dated snapshot](https://simonjacknine.github.io/addongazette/addons/downloads.json). The date records when we retrieved the data. CFWidget may cache the underlying counts. Visitors make no requests to CFWidget.

The offline build uses [downloads.json](../site/addons/downloads.json). To refresh that snapshot locally, run `python3 tools/directory_downloads.py` before `python3 tools/build.py`. If a request fails, the workflow uses the last complete snapshot that covers all verified projects. If none covers the current list, the page displays **Downloads unavailable**.

### Daily discovery

[Directory discovery](../.github/workflows/directory.yml) searches for **unlisted addons** daily at 06:27 UTC, on demand and after changes to the workflow or discovery script on `main`. It skips known CurseForge project IDs and recorded GitHub repositories, including archived entries. New versions trigger no directory checks or changes to existing listings.

Run `python3 tools/audit_directory.py --discover --curseforge-discover` with Python 3.10+ and authenticated GitHub CLI access. Results go to `dist/directory-review/`. The `directory-review` artifact contains a candidate report and the file ID cache. Maintainers review each candidate before publication.

- Code search samples the first 100 results per query for the pending queue, TOC metadata and Action usage. Private projects, forks, tests, examples and known repositories are filtered out. Unindexed and generated code may be missed.
- With the optional Actions secret `CURSEFORGE_API_KEY` for the [CurseForge REST API](https://docs.curseforge.com/rest-api/), the job samples up to 30 recently updated WoW Forever projects. Use a developer API key separate from the author's upload token. For unlisted projects, the job inspects the latest stable Forever ZIP when downloads are permitted. A marker or TOC-loaded provider is a lead for manual review.
- The cache retains up to 2,000 inspected candidate file IDs. Unavailable archives remain eligible for a later attempt. GitHub discovery works independently of the CurseForge API.
