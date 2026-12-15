# Addon Gazette directory

[Browse WoW Forever addons](https://simonjacknine.github.io/addongazette/addons/) · [List your addon](https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml) · [Provider Studio](https://simonjacknine.github.io/addongazette/)

The [reader targets five clients](../README.md#install). Directory entries
currently document verified WoW Forever releases only. Check each addon's
own release page for other supported clients.

## List your addon

1. Publish a WoW Forever build that includes your [provider](QUICKSTART.md). Enable both addons in game and run `/gazette check MyAddon` with the actual folder name. Look for `ready` and your version.
2. [Submit two public links](https://github.com/simonjacknine/addongazette/issues/new?template=directory.yml) for the CurseForge project and a release that includes the integration. A CurseForge file or a GitHub release with a game ZIP works. Mention any custom provider path in the notes.
3. After review, open **Integration details → Copy README badge** on your card. The badge links straight to your entry, even if the project name changes.

Handwritten providers are welcome. Use the same form to report changes or request archival. Keep API keys and private links out of the issue. The directory uses public release information. It collects no player or installation data.

## Get the form link in your workflow

In Provider Studio, open **GitHub workflow → List your addon after publishing** and enter your numeric CurseForge project ID. For an existing [workflow](GENERATION.md), add the last two inputs below to a successful `validate`, `generate` or `verify-zip` step. Replace the sample ID with your own.

```yaml
- uses: simonjacknine/addongazette@66d47ca7fdfa7018fd8f6d12f82c2a7e8090f971
  id: check
  with:
    mode: verify-zip
    archive: dist/MyAddon.zip
    toc: dist/MyAddon/MyAddon.toc
    directory-registration: 'true'
    curseforge-project-id: '123456'
```

The opt-in step writes a link to the job summary and `${{ steps.check.outputs.directory-url }}`. The project ID opens a stable CurseForge redirect. For tag builds, the step can suggest a GitHub release URL. Check both links, replace the release URL if needed and submit once the build is public. The action never posts issues or requests cross-repository write access.

## Optional CurseForge dependency

Once Gazette has a public CurseForge project, add **Addon Gazette** as an **Optional Dependency** on your addon's compatible files. A project-wide default applies to all files, so use it only if all of them support Gazette. This also helps players find your addon under **Relations → Dependents**. Players can keep using your addon without Gazette.

If you automate uploads, set `gazette-curseforge-slug` on the check step to Gazette's published slug. It is separate from **your** numeric project ID. Pass the `curseforge-relation` output through an environment variable to your uploader.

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

A **Verified** card links to a specific release with evidence of a Gazette integration on WoW Forever. **Download** opens the checked CurseForge file or, while a matching file is pending, the exact game ZIP from GitHub. The date is the last check. Open **Integration details** for the public sources and a command to test your installed copy. Verification covers the listed release. It cannot guarantee that newer builds will work, or that a specific player has enabled the provider.

For the initial three projects we inspected the GitHub game ZIPs, checked their SHA-256 digests and compared filenames, versions and flavor with their CurseForge file pages. That comparison alone does not establish byte equality. A TOC marker, an Action reference or an optional dependency is a discovery hint. Confirm the provider itself before listing an addon.

## Maintain the list

- Review the published WoW Forever release. Check the TOC, provider and registration path, or manually confirm a custom integration. Never run untrusted addon code in a workflow.
- Edit [addons.json](../site/addons/addons.json). Reuse the numeric `projectId` across renames. Record the current slug, exact technical folder, category, short description, version and UTC date (`checkedOn`). Use `WoW Forever` for the Gazette flavor.
- Include the verified CurseForge `fileId`, a `github` block with repository, tag, game ZIP name and SHA-256 digest, or both. Omit `fileId` until the corresponding CurseForge file has been checked. Adding it switches the download to CurseForge.
- Only use the project's original artwork from CurseForge or GitHub when available for redistribution. Save the original bytes as `site/addons/images/PROJECT_ID.png` (or the matching JPEG or WebP extension) and record `image.source` and `image.sha256`. Place any required license notice alongside it as `PROJECT_ID.LICENSE.txt`. The build publishes both files together. Omit `image` entirely if unavailable.
- Use `verified` for a confirmed integration, `review` for unresolved discrepancies or `archived` for dropped support. Only verified entries receive download links, badges and a place in the count and CurseForge list. Existing links use `#addon-PROJECT_ID`.
- Run `python3 tools/build.py` and review `dist/pages/addons/`. The [provider checks](../.github/workflows/providers.yml) publish the rebuilt Studio and directory from approved changes on `main`. Copy the [generated Markdown](https://simonjacknine.github.io/addongazette/addons/CurseForge.md) into the CurseForge description or use the permanent directory link.

### Daily review

[Directory review](../.github/workflows/directory.yml) runs daily at 06:27 UTC, on demand, and after changes to the workflow or audit script land on main. The read-only job saves a report and a proposed `addons.json` as the `directory-review` artifact. Compare the proposal with the current source and merge the reviewed changes. Neither new candidates nor unverified downloads are automatically published.

To run the same checks locally with Python 3.10+ and authenticated GitHub CLI access, use `python3 tools/audit_directory.py --discover --curseforge-discover`. Results go to `dist/directory-review/`.

- The checker reads the latest stable GitHub ZIP in memory and looks for the TOC version, interface 16001, `GazetteProvider.lua`, registration and pending queue. Multiple ZIPs, changed assets under the same tag and custom layouts need review. The limits are 32 MiB for downloads and 8 MiB per inspected file.
- Without an API key the checker tests the listed CurseForge file link when present. For GitHub-only downloads it checks the pinned ZIP and reports the pending CurseForge match. A new release needs manual confirmation of its file ID. A transient failure leaves the last evidence intact.
- Optionally configure the Actions secret `CURSEFORGE_API_KEY` for the [CurseForge REST API](https://docs.curseforge.com/rest-api/). Use a developer API key, separate from the author's upload token. A proposed new download must match the latest stable Forever file among the first 50 results by filename and SHA-1. Set the repository variable `GAZETTE_CURSEFORGE_ID` to Gazette's project ID once known to check optional dependencies.
- Code search samples the first 100 results per query for the pending queue, TOC metadata and Action usage. Private projects, forks, tests, examples and known repositories are filtered out. Unindexed and generated code may be missed.

- The CurseForge discovery pilot samples up to 30 recently updated WoW Forever projects and examines their latest stable Forever ZIP when the API permits a download. It never executes addon Lua. A marker or TOC-loaded provider is a review signal, not in-game verification. Custom layouts can be missed.
- The latest successful workflow artifact carries up to 2,000 inspected file IDs forward. An unavailable archive is not recorded as checked. An absent key or unavailable API is reported explicitly; the regular audit still runs. No new candidates are written to the public directory by this job.
