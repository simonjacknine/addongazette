# Addon Gazette directory

[Browse addons](https://simonjacknine.github.io/addongazette/addons/) · [List your addon](https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml) · [Provider Studio](https://simonjacknine.github.io/addongazette/)

Select your WoW client to see addons with a verified Gazette integration for that client.
You can combine the client with a search and category. Each project appears once.
**Downloads** shows the most downloaded addons first. Select **A–Z** to browse
by name. Switching between the two keeps your filters.

The [reader supports five clients](../README.md#install). A missing listing means we
have yet to confirm an integration for those filters.

**Install Addon Gazette** opens [the reader on CurseForge](https://www.curseforge.com/wow/addons/addon-gazette).
You'll find it at the top and on the card you reach from a project's badge.
The download icon on the Next! card downloads Next! itself. If you already have Next!,
enable both addons, type `/gazette` and select the star next to Next! in the catalog.

## List your addon

1. Publish a build that includes your [provider](QUICKSTART.md). Enable both addons in game and run `/gazette check MyAddon` with the actual folder name. Look for `ready` and your version.
2. [Submit two public links](https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml) for the CurseForge project and a release that includes the integration. A CurseForge file or a GitHub release with a game ZIP works. Mention the clients to check, any separate files per client and any custom provider path in the notes. One shared ZIP is enough if it contains the integration for all requested clients.
3. After review, open [Provider Studio → Provider Verified badge](https://simonjacknine.github.io/addongazette/#publish).
   Select your project. Use **Copy PNG URL** to insert the image, **Copy record link**
   to link it to your Directory entry and **Copy checked versions** to show the builds covered.
   **Copy README Markdown** includes all three. The record URL stays the same when your project name changes.
   For a smaller badge, use **Details → Copy README badge** on your directory card.

To send players directly to Addon Gazette on CurseForge, [copy the player link or banner](https://simonjacknine.github.io/addongazette/#publish).
You can use it as soon as your integration ships. Reserve **Provider Verified** for reviewed builds.

**Submit once per addon.** Future releases need no new submission. Handwritten providers are welcome. Use the same form to report a rename, a broken integration or a request to archive the listing. Keep API keys and private links out of the issue. The directory uses public release information. It collects no player or installation data.

## Get the form link in your workflow

In Provider Studio, choose [Existing workflow](https://simonjacknine.github.io/addongazette/#existing),
[BigWigs](https://simonjacknine.github.io/addongazette/#bigwigs) or
[New workflow](https://simonjacknine.github.io/addongazette/#workflow). Open
**Advanced settings → List your addon after publishing** and enter your numeric
CurseForge project ID. For an existing [workflow](GENERATION.md), add the last
two inputs below to a successful `validate`, `generate` or `verify-zip` step.
Replace the sample ID with your own.

```yaml
- uses: simonjacknine/addongazette@stable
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
addon without Gazette. In CurseForge, open **Default Relations → Add related
project**, search for `1870178` and choose **Optional Dependency**.

In [BigWigs mode](BIGWIGS.md), the Gazette Action adds the optional relation
to the working copy of the metadata by default. For manual builds you can
also include it in your own `.pkgmeta`.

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

**Verified since 1.0.1** means we confirmed Gazette support in version **1.0.1**. With a client selected, the version refers to that client. With all clients selected, the card shows the first check for the project. Support may have started earlier. We do not retest each update. **Details** shows each client's version, date and release sources along with a command to check your installed copy.

The download icon links to `https://www.curseforge.com/wow/addons/<slug>/download/`. Its tooltip and screen reader label name the addon. The client filter narrows the listing. CurseForge chooses the file. If an author publishes on GitHub first, CurseForge may still offer an older build. Check the version and game client on the project page if the addon is missing from Gazette.

For the initial three projects we inspected the GitHub game ZIPs, checked their SHA-256 digests and compared filenames, versions and flavor with their CurseForge file pages. That comparison alone does not establish byte equality. A TOC marker, an Action reference or an optional dependency is a discovery hint. Confirm the provider itself before listing an addon.

## Maintain the list

Inspect the public game ZIP once per requested client. Omitting `--client` keeps the original WoW Forever check.

```sh
python3 tools/audit_directory.py --verify-zip MyAddon.zip --folder MyAddon --client wow
```

| Client name in the directory | `--client` | TOC suffix |
| --- | --- | --- |
| Retail | `wow` | Mainline |
| Classic Era / Hardcore | `wow_classic_era` | Vanilla or Classic |
| Burning Crusade Classic Anniversary | `wow_anniversary` | TBC or BCC |
| Mists of Pandaria Classic | `wow_classic` | Mists |
| WoW Forever | `wowf` | Camelot |

The offline check prefers the client TOC (for example `MyAddon_Mainline.toc` or `MyAddon-Mainline.toc`) and falls back to `MyAddon.toc`. Conflicting aliases require review. It checks the [current client interface](../tools/clients.py), the provider entry, registration and pending queue and reports the version and SHA-256 digest. It never executes addon Lua. Review the registration path and custom layouts manually. Confirm each client from the actual package before listing it.

- Edit [addons.json](../site/addons/addons.json). Reuse the numeric `projectId` across renames. Record the current slug, exact technical folder, category, short description and first verified client name in `flavor`.
- Set `version` and `checkedOn` to the version and UTC date of the first successful review. Record the original CurseForge `fileId`, a `github` block with repository, tag, game ZIP name and SHA-256 digest, or both. These fields document the original review. Leave them unchanged when new releases ship. Only the project slug determines the download URL.
- Add other verified clients to `additionalChecks` on the same project. Each entry has a nonempty `flavors` array of client names, `version`, `checkedOn` and its own `fileId` or `github` evidence. Group clients only when the same release evidence covers them. Each client may appear once across all checks, including the original `flavor`. See Next! in the source file for an example.
- Only use the project's original artwork from CurseForge or GitHub when available for redistribution. Save the original bytes as `site/addons/images/PROJECT_ID.png` (or the matching JPEG or WebP extension) and record `image.source` and `image.sha256`. Place any required license notice alongside it as `PROJECT_ID.LICENSE.txt`. The build publishes both files together. Omit `image` entirely if unavailable.
- Use `verified` for a confirmed integration, `review` for unresolved discrepancies or `archived` for dropped support. Only verified entries receive download links, badges and a place in the count and CurseForge list. Existing links use `#addon-PROJECT_ID`.
- Run `python3 tools/build.py` and review `dist/pages/addons/`. The [provider checks](../.github/workflows/providers.yml) publish the rebuilt Studio and directory from approved changes on `main`. Use the [author section](CURSEFORGE.md) for Gazette’s CurseForge description. For the project list, copy the [generated Markdown](https://simonjacknine.github.io/addongazette/addons/CurseForge.md) or use the permanent directory link.

### Directory totals

Each verified addon shows its lifetime CurseForge downloads across all versions and clients, including downloads before Gazette support. The client filter changes which addons you see, while the numbers always cover the entire project. Ties are sorted by name. Projects without a count appear last in download order.

The header counts verified projects. **About these numbers** below the results shows their combined downloads. Each project ID counts once. Filters change the result count while both totals stay global. These figures cannot tell us how many players installed Gazette.

[Provider checks](../.github/workflows/providers.yml) refreshes the counts on pushes to `main` and daily at 05:17 UTC. The build reads each project's `downloads.total` from [CFWidget](https://cfwidget.com/#api) and publishes a [dated snapshot](https://simonjacknine.github.io/addongazette/addons/downloads.json). The date records when we retrieved the data. CFWidget may cache the underlying counts. Visitors make no requests to CFWidget.

The offline build uses [downloads.json](../site/addons/downloads.json). To refresh that snapshot locally, run `python3 tools/directory_downloads.py` before `python3 tools/build.py`. If a request fails, the workflow uses the last complete snapshot that covers all verified projects. If none covers the current list, the directory still shows available counts and withholds the combined total.

### Daily discovery

[Directory discovery](../.github/workflows/directory.yml) searches for **unlisted addons** daily at 06:27 UTC, on demand and after changes to the workflow or discovery script on `main`. It skips known CurseForge project IDs and recorded GitHub repositories, including archived entries. New versions trigger no directory checks or changes to existing listings.

Run `python3 tools/audit_directory.py --discover --curseforge-discover` with Python 3.10+ and authenticated GitHub CLI access. Results go to `dist/directory-review/`. The `directory-review` artifact contains a candidate report and the file ID cache. Maintainers review each candidate before publication.

- Code search samples the first 100 results per query for the pending queue, TOC metadata and Action usage. Private projects, forks, tests, examples and known repositories are filtered out. Unindexed and generated code may be missed.
- With the optional Actions secret `CURSEFORGE_API_KEY` for the [CurseForge REST API](https://docs.curseforge.com/rest-api/), the job samples up to 30 recently updated WoW Forever projects. Use a developer API key separate from the author's upload token. For unlisted projects, the job inspects the latest stable Forever ZIP when downloads are permitted. A marker or TOC-loaded provider is a lead for manual review.
- The cache retains up to 2,000 inspected candidate file IDs. Unavailable archives remain eligible for a later attempt. GitHub discovery works independently of the CurseForge API.
