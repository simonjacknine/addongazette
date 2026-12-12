# Generate patch notes at release time

**Addon Gazette 1.0.0 · API v1** · [Provider studio](https://simonjacknine.github.io/addongazette/) · [Ready-to-use workflow](provider-generate.yml) · [Action inputs](../action.yml)

Keep writing your existing release notes. The build turns them into a standalone
`GazetteProvider.lua` with the API v1 adapter, text fallbacks and MIT notice.
Gazette remains optional for players. The generator runs outside WoW.

**Already shipped a provider?** [Import the previous IDs first](#migrate-a-provider).
Changing the ID of an old release can duplicate it or hide a later update.

## Set up once

1. Put your game files in `MyAddon/` and your `CHANGELOG.md` at the repository root.
   Substitute your technical addon name throughout. Only files ready to ship
   belong in this folder.
2. List `GazetteProvider.lua` once in `MyAddon/MyAddon.toc`. Use a final version
   or the token shown below. Leave the Lua file for the build to create.
3. In [Provider studio](https://simonjacknine.github.io/addongazette/) select
   **GitHub workflow**, set the folder and language, then download the file.
   Save it as `.github/workflows/provider-generate.yml`. The [default file](provider-generate.yml)
   uses `MyAddon` and `enUS`.
4. Push a release tag such as `v1.10.0` with a matching changelog section.
   Find the verified game ZIP inside the workflow artifact. The workflow
   has read-only repository access. Publishing to your distribution channels
   stays in your hands.

```text
## Interface: 16001
## Title: My Addon
## Version: @project-version@
GazetteProvider.lua
```

```markdown
# Changelog

## [Unreleased]
- Work in progress

## [1.10.0] - 2026-12-12
### Added
- Track quests on the map.
### Fixed
- Saved filters survive a reload.

## 1.9.9
- First public release.
```

The workflow copies the addon to a staging directory. It expands the token
there, generates and checks the provider, packages that directory, then
compares the ZIP against the staged files. A tool that packages only tracked
Git files may skip the generated provider. Run the ZIP check before upload.

## Add to an existing build

With Python 3.12 and Node.js 24 available on a Linux runner, run this step
after preparing the final TOC and before packaging. Use your staging paths.
The target defaults to the triggering Git tag, then the TOC version, then
the newest entry. On branch builds you can supply `tag` explicitly.

```yaml
- name: Generate the patch notes
  id: gazette
  uses: simonjacknine/addongazette@f592def4ff6ef4ae81dc661616c2d2fd21907d62
  with:
    mode: generate
    changelog: CHANGELOG.md
    toc: dist/MyAddon/MyAddon.toc
    content-locale: enUS
```

After your packaging step, compare the exact TOC and Lua bytes in the ZIP.

```yaml
- uses: simonjacknine/addongazette@f592def4ff6ef4ae81dc661616c2d2fd21907d62
  with:
    mode: verify-zip
    archive: dist/MyAddon.zip
    toc: dist/MyAddon/MyAddon.toc
```

| Mode | Result |
| --- | --- |
| `validate` (default) | [Check a trusted Lua file](VALIDATION.md) with the existing validation inputs. |
| `preview` | Validate a candidate in temporary storage and show a Lua excerpt in the job summary. The output and ID ledger stay untouched. |
| `generate` | Validate every supplied language and both load orders, then write the provider. |
| `verify-zip` | Require one exact copy of each staged file at the expected game path. Run after generation or validation. |

The generation modes export `release-id`, `version`, `release-count` and
`provider-path`. The path is empty in preview. For example, read the installed
ID from `${{ steps.gazette.outputs.release-id }}`. Override `provider` for a
nested file and `addon-name` if the folder differs from the TOC stem.
The same overrides apply during ZIP verification. Pass untrusted values
through step environment variables and quote them in shell commands.

## Try it locally

Install [the CLI and Lupa](VALIDATION.md#local-check) and Node.js 20 or
later. The parser needs no npm packages. From your project, with a staged
TOC that already declares the final version, run the following.

```sh
gazette preview --tag v1.10.0 --toc dist/MyAddon/MyAddon.toc
gazette generate --tag v1.10.0 --toc dist/MyAddon/MyAddon.toc
(cd dist && zip -qr MyAddon.zip MyAddon)
gazette verify-zip dist/MyAddon.zip --toc dist/MyAddon/MyAddon.toc
```

`generate --dry-run` is equivalent to `preview`. The CLI writes preview Lua
to standard output and diagnostics to standard error. Use `--output` to
choose the Lua file. The default is next to the TOC, or in the current
directory without a TOC. A supplied manifest must list the provider once
and have one matching version. An optional leading `v` is accepted for
matching. The exact final TOC spelling becomes `currentVersion`.

Generation refuses to replace handwritten files, symlinks or files edited
after generation. It compares an existing generated file with the new
provider unless you supply `--previous path.lua`. For clean CI workspaces
supply that previous file or use a persistent ledger to detect historical
edits across builds. The numeric formula alone cannot detect changed text.

## Changelog format

| Input | Result |
| --- | --- |
| `## [1.10.0] - 2026-12-12` or `## 1.10.0` | One release with an optional calendar date |
| `### Added` / `### Changed` / `### Fixed` | `new` / `improved` / `fixed` |
| `### Deprecated` / `### Removed` / `### Security` | `important` with the original heading as a prefix |
| `### Important` | `important` |
| Plain bullet list or paragraphs | `lines` with no assigned categories |

The shared [parser](../site/changelog.js) accepts common German equivalents,
joins wrapped lines, keeps link labels, and strips simple bold and inline
code markers. It skips fenced code, standalone HTML comment blocks, reference
definitions, `Unreleased` and `Draft` sections. A target excludes later
versions. Dates describe releases and never decide which build is installed.

Use one style per release. Empty published sections, missing targets,
duplicate versions, invalid dates, unknown categories and mixed lists
stop generation with a source location. Keep entries within [API limits](API.md#batch-limits).
Use **Import changelog** in Studio for an offline numeric project. The editor
derives IDs from versions and lets you save the project as JSON. Its workflow
download reads repository inputs independently of editor changes.

## Choose a release ID strategy

| Strategy | When to use it | Example |
| --- | --- | --- |
| `numeric` (default) | A new, strictly increasing X.Y.Z series | `1.9.9 → 1009009`, `1.10.0 → 1010000` |
| `sequence` | Previews, arbitrary versions, backports published after newer branches, or an existing counter | `41 → 42`, rebuilding 42 keeps 42 |

Numeric IDs use `major × 1000000 + minor × 1000 + patch`. The maximum
components are 2146, 999 and 999. Zero IDs, leading zeros, prerelease
suffixes and build metadata are rejected. A numerically lower version
looks like a downgrade to the receiver. Use one publication order per
technical addon name.

Sequence builds need `--state` or `--state-branch`. List the newest
publication first. The default language controls the order. The ledger
keeps version, ID, normalized content and SHA-256 per language, including
records trimmed from a package. A numeric build may also use a ledger
to check published content. Changed published notes require a new version.
Use a fresh staging directory to reproduce an older release. Only history
through its original ID is included.

```sh
# First local build only
gazette generate --toc dist/MyAddon/MyAddon.toc --id-strategy sequence \
  --state .gazette/MyAddon.json --init-state

# Subsequent builds, using the same ledger
gazette generate --toc dist/MyAddon/MyAddon.toc --id-strategy sequence \
  --state .gazette/MyAddon.json
```

Keep the ledger outside the game ZIP. Back it up with your release records.
Restore the authoritative copy before a new build on a clean machine.
A missing ledger on subsequent builds, changed identity or damaged checksum
stops generation. A fresh runner filesystem or disposable cache is unsuitable
as the only copy.

## Share a ledger between GitHub runners

Use a dedicated branch for each addon on `origin`. This option writes
`gazette.json` to that branch. Anyone with repository read access can see
the recorded notes. Only a trusted release job needs `contents: write`
and stored checkout credentials. Give contributor jobs read-only access.
Serialize the whole publishing job, including the final upload.

```yaml
permissions:
  contents: write
concurrency:
  group: gazette-MyAddon
  cancel-in-progress: false
```

In the workflow example, change checkout to `persist-credentials: true`.
Add these values to the generation step's `with` block.

```yaml
id-strategy: sequence
state-branch: gazette-state/MyAddon
```

For the **first build only**, also set `init-state: 'true'`. A migration
also needs `previous`. Omit initialization on every subsequent build.
The Studio template targets numeric releases. For other tag formats adapt
the trigger and TOC version substitution in your existing build.

Generation reserves IDs after Lua validation and before writing the file.
The branch uses a normal fast-forward push. Stale writers stop. The local
file uses a lock and rechecks the previous contents. After a conflict,
reload the ledger and retry in publication order. After a packaging or
upload failure, retry the same version with the same notes and omit
initialization. An ID reservation does not prove a successful upload.
Never force-push or reset the ledger to work around an error.

## Migrate a provider

1. Save a trusted copy of the last shipped standalone provider. Include
   all previously published languages. If the file needs host globals,
   prepare a standalone fixture that returns the same data.
2. Stage the new TOC without the handwritten Lua file. Supply the previous
   file separately. Use the same technical folder name. Include the new
   release in the changelog.
3. Preview the migration, then generate with the same arguments.

```sh
gazette preview --toc dist/MyAddon/MyAddon.toc --id-strategy sequence \
  --previous previous/GazetteProvider.lua --state .gazette/MyAddon.json --init-state
gazette generate --toc dist/MyAddon/MyAddon.toc --id-strategy sequence \
  --previous previous/GazetteProvider.lua --state .gazette/MyAddon.json --init-state
```

The validator imports the old profile, release IDs, versions and normalized
content. For migrated versions this snapshot takes precedence over Markdown.
The next new version receives the previous highest ID plus one. Only the
history supplied by that provider can be recovered. Check any older trimmed
history separately. Compare the output per locale and run the [in-game
checks](API.md#testing). Keep the ledger and omit `--init-state` and the
migration file on future runs.

## Translations and history

Set `--content-locale enUS` for the default content. Add one
`--translation deDE=CHANGELOG.de.md` per additional language. The equivalent
Action inputs are shown below.

```yaml
content-locale: enUS
translations: |
  deDE=CHANGELOG.de.md
  frFR=CHANGELOG.fr.md
history-limit: auto
```

All selected versions must be present in each language. The generated file
chooses the matching WoW locale, falls back to the default language and
opts into [translation refresh](API.md#localized-releases). IDs are shared.
A ledger binds the addon, strategy, default language and translation set.
Keep those stable across builds.

The default `--history-limit auto` keeps the newest common suffix of at
most 256 releases and 512 KiB of content per language. Generation reports
how many old releases it dropped. Set `all` to fail on overflow or a number
from 1 to 256 to cap the count. An individual item over 2,048 UTF-8 bytes
or a release with more than 192 items is always an error. The input file
and generated provider limits are 8 MiB each.

Generation permits a missing old prefix when applying a history cap.
The standalone `validate --previous` check stays strict. Add `--allow-trim`
or the Action input `allow-trim: 'true'` to permit removal strictly below
the first included ID. Holes, changed records and inserted older IDs still fail.

## Other release sources

These sources import **one release per run**. Use a persistent ledger to
bundle earlier releases as well. Without a ledger, use a fresh staging
directory for each build. Supply the exact tag for Git and GitHub sources.
For translations, provide one Markdown body per language for the same
release. Choose a source explicitly. A missing source stops the build.

| CLI and Action `source` | Input |
| --- | --- |
| `changelog` | Default. Full Markdown history from `--changelog`, normally `CHANGELOG.md` |
| `notes` | A single Markdown body with optional category headings |
| `github` | Published release event or REST response via `--release-file`, or `gh api` with `--repository owner/repo` |
| `tag` | Message of the selected annotated Git tag, excluding signatures |
| `commits` | Opt-in Conventional Commits from an explicit `--from-tag` up to the target tag |

```sh
gazette preview --source notes --changelog notes.md --tag v1.10.0
gazette preview --source github --release-file release.json --tag v1.10.0
gazette preview --source github --repository owner/repo --tag v1.10.0
gazette preview --source tag --tag v1.10.0
gazette preview --source commits --from-tag v1.9.9 --tag v1.10.0
```

**GitHub releases.** On a `release` event of type `published`, pass
`release-file: ${{ github.event_path }}` and `tag: ${{ github.event.release.tag_name }}`.
The event file avoids an extra API request. For a lookup, authenticate
GitHub CLI and provide `GH_TOKEN` with read access in CI. The repository
defaults to `GITHUB_REPOSITORY`. The release tag must match exactly.
Drafts and empty bodies fail. A tag push can precede release publication.

**Git tags.** Fetch the history with `fetch-depth: 0` in checkout. Create
annotated tags with `git tag -a v1.10.0 --cleanup=whitespace -F notes.md`
to preserve Markdown headings. A lightweight tag has no release message
and is rejected. The generator strips signature text. Verify signatures
separately if your release process requires it.

**Conventional Commits.** The start tag must be an ancestor of the target.
Only the title descriptions of `feat`, `fix`, `perf`, `refactor` and `revert`
are eligible. Reverts, `!` and `BREAKING CHANGE` footers mark an eligible
change as important. Bodies, merges and other commit types are excluded.
The job fails on an empty range of supported changes. Review the preview
before publishing because even a filtered title can contain internal text.
