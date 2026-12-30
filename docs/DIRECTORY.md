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

**Submit once per addon.** Future releases need no new submission. Handwritten providers are welcome. Use the same form for public integration updates. For confidential corrections, removal or an objection to discovery, use [private contact](https://simonjacknine.github.io/addongazette/privacy.html#contact). Keep personal data, API keys and private links out of issues. The directory uses public release information. It collects no player or installation data.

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

The opt-in step writes a link to the job summary and `${{ steps.check.outputs.directory-url }}`. The project ID opens a stable CurseForge redirect. For a valid tag, the step suggests a release URL only when the GitHub event confirms the calling repository is public, there is no `repository` override and `allow-drafts` is off. Otherwise it only prefills the project ID and its link. Opening the form sends the prefilled values to GitHub. Check both links and submit after publishing. The action never posts issues or requests cross-repository write access.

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

The offline build uses [downloads.json](../site/addons/downloads.json). Whenever you add a verified project, run `python3 tools/directory_downloads.py` before `python3 tools/build.py` and commit the updated snapshot with the listing. The tests check that it covers every verified project before Pages refreshes the counts. If a request fails, the workflow uses the last complete snapshot that covers all verified projects. If none covers the current list, the directory still shows available counts, withholds the combined total and removes stale totals from the output.

### Daily discovery

[Directory discovery](../.github/workflows/directory.yml) runs daily at 06:27 UTC and when its inputs change on `main`. **No CurseForge key is required.** The read-only scanner never executes addon code. [Run the workflow manually](https://github.com/simonjacknine/addongazette/actions/workflows/directory.yml) to preview issues without posting them.

Run the same check locally with Python 3.10+ and an authenticated GitHub CLI.

```sh
python3 tools/audit_directory.py --discover --curseforge-discover
python3 tools/discovery_issues.py
```

Find the issue number or the 12-character reference from the notification in
`dist/directory-review/issue-previews.md`. This local checklist includes the proposed
entry and release evidence, even when notification has already succeeded. Public
search results rotate. If a candidate is missing, repeat the private review with
the same source access and check the matching release before listing.

Keep this directory private. It also contains `report.md`, `candidates.json`
and up to 2,000 cached findings for each source. A local scan expires the whole
cache after 14 days from initialization, with no extension on reuse. Remove the
review directory after review or a removal request. No cleanup runs while the
tools are idle.

#### Review issues and notifications

Only a successful scheduled or push scan of the current `main` in
`simonjacknine/addongazette` can start the separate `issues: write` job. A
candidate needs a public stable release ZIP with a TOC that directly loads Lua
containing both provider registration and the pending queue.

- GitHub Actions reports aggregate coverage and counts. Each run starts fresh.
  Only when the writer needs to notify someone does the scanner pass a
  `directory-review` artifact containing SHA-256 fingerprints of project keys and
  matching aliases. It expires after one day. Fingerprints can be matched against
  known values. Treat them as pseudonymous. The public workflow keeps release
  evidence and personal details out of its artifacts, logs and summaries.
- The writer assigns a generic issue to `simonjacknine` in this repository or
  adds a generic mention to a matching open request. GitHub delivers notifications
  according to the account’s [notification settings](https://github.com/settings/notifications).
  Keep project details private until reviewed.
- Closed matches, known projects and previously notified projects are skipped.
  Preserve the hidden matching markers. These fingerprints can persist in
  public issues and comments. The writer also recognizes older markers.
  Each complete run checks the issue history again and sends up to ten notices.
- A local draft starts with `status: review`. [CFWidget](https://cfwidget.com/#api)
  can supply public details for an exact TOC project ID. Missing fields stay
  `null`. Check the ZIP with the [offline verifier](#maintain-the-list) before
  approving an entry. Discovery never publishes listings.

#### Excluding projects from discovery

For an accepted [private request](https://simonjacknine.github.io/addongazette/privacy.html#contact),
remove any active watch ID and add the minimum necessary identifiers to the
`DIRECTORY_EXCLUSIONS` Actions **secret** on the main repository. Use one key per
line and include both source identifiers if available. The same environment
variable applies to private local scans. Keep the private list outside Git and
out of shell history. These are fictitious examples.

```text
repo:example/example-addon
cf:123456
slug:example-addon
folder:ExampleAddon
```

Repository names and CurseForge IDs or slugs can prevent package checks at
the source. Other identifiers only become available during inspection. These
suppress the matching review, including related entries from another source.
Malformed keys stop the scan. Verify the exclusion in a preview. Remove any
public listing and its generated data separately, review older public records
and delete private review copies. Revisit stored keys when discovery ends or
the requester changes their preference.

#### How candidates are found

- **GitHub.** The job searches public commits and pull requests from the past 30 days, READMEs and indexed code. It samples up to 100 results per query, excludes private repositories, forks, archived repositories and known projects, and combines matching sources. Code hits in tests, demos, fixtures and examples are ignored. Up to 12 additional repositories are sampled each day, rotating through larger result sets.
- **Release watch.** [The watchlist](../tools/directory_watch.json) stores public GitHub repository IDs and an exclusive UTC end date. IDs can be resolved publicly. Resolve the current repository name in memory and skip private, archived, forked, known and expired projects. Remove entries when a watch ends. Matching against the directory also excludes known folders after package inspection.
- **Game ZIPs.** The job checks the most recently published stable release and any newer latest preview among the first 30 releases. Drafts are excluded. It checks uploaded ZIP assets for all five clients, giving each client's specific TOC precedence. It verifies file size and GitHub's SHA-256 digest when supplied. XML-only registration, indirect loading and custom adapters may require manual checks.
- **Optional CurseForge sample.** Set `CURSEFORGE_API_KEY` only if you have a [developer API key](https://docs.curseforge.com/rest-api/). Keep the author upload token separate. The job samples up to 30 recently updated WoW Forever projects and checks permitted stable downloads. Without the key, GitHub still runs. Projects published solely on CurseForge may go undetected.

#### Coverage and failures

If GitHub explicitly denies the built-in Actions token access to the code index, the summary flags reduced coverage. Commits, PRs, READMEs and release checks continue. To enable the index, supply an optional read-only `DIRECTORY_GITHUB_TOKEN` with public code search access. No write permission is needed.

Code search gets up to four minutes within the 12-minute scan budget. It stops while at least three minutes remain for release and package checks, provided earlier queries left that much time. If the code index stays rate-limited or runs out of time, the summary shows **Preview only**. The job still checks releases and reports coverage. It sends no notifications on that run. The next complete scan rechecks issue history before sending anything.

Other active source failures, incomplete API responses and failed package checks fail the job after collecting other results. The public summary reports counts only. Rerun the scan privately for detailed diagnostics. The scanner honors GitHub’s rate-limit headers within the available time. If no delay is supplied, search retries after 65 seconds and then 130 seconds when time permits. Other transient errors get one retry. If a failure persists, check the source privately and rerun. Running only `--curseforge-discover` with no key fails because there is no active source.

The job attempts up to 32 new GitHub downloads per run. Each ZIP is limited to 32 MiB and 4,000 entries. The scanner reads up to 8 MiB per file and 64 MiB total. The local report marks partial scans, oversized packages and deferred downloads. Replaced assets are checked again even when the tag is unchanged. Failed checks are retried on later runs.
