# Generate patch notes at release time

**Reader 1.5.4 · Provider API v1.1** · [Action inputs](../action.yml)

**[Existing workflow](https://simonjacknine.github.io/addongazette/#existing) · Add two steps**
to your GitHub Actions release job. [Generate before packaging and verify before upload](#add-to-an-existing-build).

- [BigWigs Packager](https://simonjacknine.github.io/addongazette/#bigwigs) · Keep your version token and [check normal and NoLib ZIPs before publishing](BIGWIGS.md).
- [New workflow](https://simonjacknine.github.io/addongazette/#workflow) builds a standard ZIP. [Set it up once](#set-up-once) or [download the template](provider-generate.yml).

The Markdown importer accepts simple lists, categories and a mix of both.
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) is an optional
template. Its six headings map to [API v1.1 change types](API.md#structured-changes).

Start with [the editable template](../examples/CHANGELOG.md). Write for players,
put the latest version first, date each release, group related changes and
link versions to their comparisons. State whether you use semantic versioning.
Keep writing your existing release notes. The build turns them into a standalone
`GazetteProvider.lua` with the API v1.1 adapter, text fallbacks and MIT notice.
Gazette remains optional for players. The generator runs outside WoW.

**Already shipped a provider?** [Import the previous IDs first](#migrate-a-provider).
Changing the ID of an old release can duplicate it or hide a later update.

[Format checks](#check-the-format) · [Release notes](#generate-github-release-notes) · [Export](#export-markdown) · [Regional aliases](#regional-aliases) · [Drafts and hotfix tags](#drafts-and-hotfix-tags) · [Release and CurseForge workflows](#release-and-curseforge-workflows)

## Choose an Action version

New [Studio workflows](https://simonjacknine.github.io/addongazette/#workflow)
and the examples use the same reference for each Gazette step.

```yaml
- uses: simonjacknine/addongazette@stable
```

| Reference | What the next build uses |
| --- | --- |
| `@stable` (default) | The newest compatible, tested public release. This can include a new major version after compatibility checks. |
| `@v1` | Compatible updates within the 1.x line only. |
| `@v1.4.2` | That specific release until you change it. |
| `@2863392d383ed35a11b04737b9b8bbe2c6c6c49d` | The exact v1.4.2 commit. Choose a reviewed full SHA for reproducible builds or a SHA-only organization policy. |
| `@main` | Development code, including changes awaiting release. |

The moving tags serve the release files without Gazette’s own `.github/`
configuration. Their commit message links to the original release commit.
Use a full release SHA if your workflow requires that exact source tree.

**Already integrated?** You can keep your current workflow. Existing files in
other repositories never change when Gazette publishes an update. For automatic
updates, replace only the part after `simonjacknine/addongazette@` with `stable`
in every Gazette step, including verification and release notes. Keep your
triggers, BigWigs reference, uploaders, permissions, ID ledger and provider
files. Switching references does not require migration or new release IDs.

Test the change on a build without uploads. If you are upgrading from before
v1.4.0, review the [optional CurseForge relation](DIRECTORY.md#optional-curseforge-dependency).
Set `optional-dependency: 'false'` to skip automatic additions. If you need
to reproduce a particular build, restore the previous full SHA in all steps.

The Action version is independent of your addon's release number, the WoW
reader and the [Lua provider API](API.md). [How Gazette verifies updates](DEVELOPMENT.md#action-compatibility)

## Set up once

The [standard ZIP workflow](https://simonjacknine.github.io/addongazette/#workflow)
uses your repository as its source. You can skip the Studio editor and
addon profile. These steps use `CHANGELOG.md`. You can also use
[annotated tags or published GitHub releases](#other-release-sources).

1. Put your game files in `MyAddon/` and your `CHANGELOG.md` at the repository root.
   Substitute your technical addon name throughout. Only files ready to ship
   belong in this folder.
2. List `GazetteProvider.lua` once in `MyAddon/MyAddon.toc`. Use a final version
   or the token shown below. Leave the Lua file for the build to create.
3. In [New workflow](https://simonjacknine.github.io/addongazette/#workflow), enter your addon folder and the changelog path
   relative to the repository root. Change the content language under **Advanced settings** if needed.
   Choose **Download workflow** to get the YAML file.
   Save it as `.github/workflows/provider-generate.yml`. The [default file](provider-generate.yml)
   uses `MyAddon` and `enUS`.
4. Push a release tag such as `v1.10.0` with a matching changelog section.
   Download the verified game ZIP and the separate `MyAddon-release-notes` artifact. The workflow
   has read-only repository access. Publishing to your distribution channels
   stays in your hands.
5. [Inspect the ZIP](https://simonjacknine.github.io/addongazette/#check) and confirm
   registration in WoW with `/gazette check MyAddon`. After publication, [prepare
   your project link](https://simonjacknine.github.io/addongazette/#publish).

The sample below targets [all five live clients](../README.md#install).
Use only your addon's tested Interface values. For separate packages, validate
each final TOC and ZIP.

```text
## Interface: 11509, 20506, 50504, 16001, 120107
## Title: My Addon
## Version: @project-version@
GazetteProvider.lua
```

```markdown
# Changelog

## [Unreleased]
### Added
- Work in progress

## [1.10.0] - 2026-12-12
headline: Quest tracking on the map
### Added
- Track quests on the map.
### Fixed
- Saved filters survive a reload.

## [1.9.9] - 2026-12-01
### Added
- First public release.
```

The workflow copies the addon to a staging directory. It expands the token
there, generates and checks the provider, packages that directory, then
compares the ZIP against the staged files. A tool that packages only tracked
Git files may skip the generated provider. Run the ZIP check before upload.

## Add to an existing build

[Get both steps for your addon](https://simonjacknine.github.io/addongazette/#existing).
Keep your trigger, packager and uploader. In the same GitHub Actions job, check
out a trusted version tag with a matching changelog entry. Use a Linux runner
with Python 3.12 and Node.js 24. List `GazetteProvider.lua` once in the TOC.

**1. Generate before packaging.** Once your build has staged the final TOC
with its version filled in, add this step under `steps`. Use your own paths
relative to the repository root.

```yaml
- name: Generate and validate patch notes
  uses: simonjacknine/addongazette@stable
  with:
    mode: generate
    source: changelog
    changelog: 'CHANGELOG.md'
    toc: 'dist/MyAddon/MyAddon.toc'
    content-locale: enUS
```

**2. Verify before uploading.** Let your existing packager include the generated
`GazetteProvider.lua` beside the TOC. Insert this step after packaging to
compare both files in the ZIP byte for byte with the staged copies.

```yaml
- name: Verify the provider and TOC in the ZIP
  id: gazette_check
  uses: simonjacknine/addongazette@stable
  with:
    mode: verify-zip
    toc: 'dist/MyAddon/MyAddon.toc'
    archive: 'dist/MyAddon.zip'
```

Test with uploads disabled first. Publish only the ZIP that passed verification.
Custom CurseForge uploaders can use [the optional relation](DIRECTORY.md#optional-curseforge-dependency)
from `${{ steps.gazette_check.outputs.curseforge-relation }}`.

The target defaults to the triggering Git tag, then the TOC version, then
the newest entry. On branch builds you can supply `tag` explicitly. For
annotated tags or published GitHub releases as the source, use the
[full workflow](https://simonjacknine.github.io/addongazette/#workflow)
to include the required checkout or event settings.

| Mode | Result |
| --- | --- |
| `validate` (default) | [Check a trusted Lua file](VALIDATION.md) with the existing validation inputs. |
| `lint` | [Check changelog formatting](#check-the-format) without generating Lua. |
| `release-notes` | [Write the selected tag's Markdown](#generate-github-release-notes) and return `release-notes-path`. |
| `preview` | Validate a candidate in temporary storage. GitHub drafts show a result without note text. Other previews show a Lua excerpt in the job summary. The provider file and ID ledger stay untouched. |
| `generate` | Validate every supplied language and both load orders, then write the provider. |
| `migrate` | [Export a trusted provider](#migrate-a-provider) after explicit confirmation. |
| `verify-zip` | Require one exact copy of each staged file at the expected game path. Run after generation or validation. |

The `generate` and `preview` modes export `release-id`, `version`, `release-count`,
[`draft`](#drafts-and-hotfix-tags) and `provider-path`. The path is empty in
preview. Add `id: gazette` to the generation
step to read the installed ID from `${{ steps.gazette.outputs.release-id }}`.
Override `provider` for a nested file and `addon-name` if the folder differs
from the TOC stem.
The same overrides apply during ZIP verification. Pass untrusted values
through step environment variables and quote them in shell commands.

## List a published addon

[Prepare a one-time directory submission](DIRECTORY.md#get-the-form-link-in-your-workflow)
with `directory-registration` and `curseforge-project-id`. Once listed, you can
remove both inputs and keep verifying your own builds. The action can also
[prepare an optional relation](DIRECTORY.md#optional-curseforge-dependency)
for your existing CurseForge uploader.

The form always includes your public CurseForge project ID. The release
link is suggested only when the GitHub event confirms a public caller
repository and the step uses neither a `repository` override nor
`allow-drafts: true`. Otherwise, fill in the public release link after
publishing. Review the URL before opening the form.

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

`generate --dry-run` is equivalent to `preview`. The CLI writes diagnostics
to standard error. It writes preview Lua to standard output except for
unpublished GitHub drafts. Use `--output` to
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

With `source: changelog`, start each release with a level-two version heading.
Studio, the CLI and the GitHub Action use the same flexible importer by default.

Mixed lists and custom sections are available from v1.4.2. If you are
upgrading from an earlier release, [choose a compatible Action version](#choose-an-action-version)
for all Gazette steps. Existing Lua providers keep the same API.

```markdown
## 1.2.3
- Updated the map.
### Added
- Track nearby quests.
### Map tools
- Zoom with the mouse wheel.
```

In game this produces three entries in source order.

| Type | Text |
| --- | --- |
| Changed | Updated the map. |
| Added | Track nearby quests. |
| Changed | Map tools · Zoom with the mouse wheel. |

Plain releases keep their `lines`. When the first category has content,
each opening note becomes a `changed` entry. Each item under a custom heading
also uses `changed` and includes the heading as a prefix. **These notes are
visible to players**, including sections named `For addon authors`. Leave
internal notes outside the imported file. The prefix counts toward the
2,048-byte limit. The limit of 192 items applies to the whole release.

### Recognized Markdown

| Input | Result |
| --- | --- |
| `## [1.10.0] - 2026-12-12` or `## 1.10.0` | One release with an optional calendar date |
| `headline: New map filters` | Gazette extension. Optional title before the first category or change. Use one line of 1–240 UTF-8 bytes per release. |
| `### Added` / `### Changed` / `### Deprecated` | `added` / `changed` / `deprecated` |
| `### Removed` / `### Fixed` / `### Security` | `removed` / `fixed` / `security` |
| `## [1.9.9] - 2026-12-01 [YANKED]` | Withdrawn historical release |
| `### Important` | `important` (Gazette extension, for actions players should take) |
| Plain bullet list or paragraphs | `lines` with no assigned categories |

Use the English category names across all translations.
The shared [parser](../site/changelog.js) also accepts common German equivalents,
joins wrapped lines, keeps link labels, and strips simple bold and inline
code markers. It skips fenced code, standalone HTML comment blocks, reference
definitions, `Unreleased` and `Draft` sections. A target excludes later
versions. Dates describe releases and never decide which build is installed.

All modes reject empty releases, missing targets, duplicate versions,
invalid dates and violations of [API limits](API.md#batch-limits).
The importer reads the full history before applying `history-limit`.
For a one-time import, choose [Import changelog](https://simonjacknine.github.io/addongazette/#import)
in Studio. The editor derives IDs from `X.Y.Z` versions. Use **Save project**
to keep your IDs and profile in a JSON file. Resume with **Open project**.

### Withdraw a release

Append ` [YANKED]` to the version heading in **every language**. Keep the
original notes and IDs and add a newer, usable release. Selecting a withdrawn
version fails, including when it is the latest version. Gazette keeps the
[withdrawn record](API.md#withdrawn-releases) in history. A persistent ledger
allows this one-way status change and rejects attempts to undo it. If the
history limit drops older notes, the provider still sends withdrawn IDs to
existing archives. Keep the affected releases in the source or ledger.

## Check the format

In [Import changelog](https://simonjacknine.github.io/addongazette/#import), paste your file
or choose **Use template**. **Check format** shows warnings without changing your project.
Select **Strict Keep a Changelog checks** to block imports with warnings.
You can also [copy the file](../examples/CHANGELOG.md). Replace its example
links with your repository's comparison URLs.

```sh
gazette lint --changelog CHANGELOG.md
gazette lint --strict
gazette preview --format-check warn --tag v1.10.0 --toc MyAddon/MyAddon.toc
```

The check reports the file and line for missing dates, unusual headings,
empty categories, plain lists, misplaced or missing `[Unreleased]` and
out-of-order releases. This is a practical style check for the Gazette
importer. It does not validate SemVer rules or visit comparison links.
For non-numeric versions use `--id-strategy sequence` with the CLI.

For `source: changelog`, set the Action input `format-check` or the CLI flag
`--format-check` on `preview` and `generate`.

| Setting | Behavior |
| --- | --- |
| `off` (default) | Import flexibly without style warnings. |
| `warn` | Produce the same provider and report style issues with file and line numbers. |
| `strict` | Stop on style warnings, including mixed lists, custom categories and missing dates. |

Use Action `mode: lint` to check a file on its own. It reports warnings by
default and accepts `format-check: strict`.

## Generate GitHub release notes

```sh
gazette release-notes --tag v1.10.0 --output release-notes.md
```

The command extracts the matching version's body, including Markdown,
code samples and referenced link definitions. It skips HTML comment blocks,
drafts and other versions, and renders `headline:` in bold. A missing or
withdrawn target fails. Without `--output` the command writes to stdout.
Use `--tag-suffix=-hotfix` for a numeric section and a hotfix tag.

The Action's `mode: release-notes` returns the file path in
`steps.notes.outputs.release-notes-path` when the step ID is `notes`.
Pass this file to your release step in the same job, or download the
separate notes artifact from the [tag workflow](provider-generate.yml).
The templates leave publication to the author.

## Export Markdown

Choose **Export Markdown** in Studio. A complete unchanged Markdown import
retains the original source. After edits the exporter reuses unchanged
sections and formats changed entries from their structured data. It checks
the result by parsing it again. Keep the project JSON to preserve IDs and
profile settings. Both Markdown and project JSON can include private drafts
from a full import. Only published records go into Lua. A targeted or trimmed
import exports the retained history.

To recover one language from a **trusted** standalone Lua file, run

```sh
gazette export MyAddon/GazetteProvider.lua --name MyAddon --locale deDE --output CHANGELOG.de.md
```

This runs the provider in the validator. It preserves representable dates,
headlines, withdrawal status and typed changes. Rich Lua styles and original
links that the provider no longer contains cannot be reconstructed. Keep the
ledger or use [migration](#migrate-a-provider) for non-numeric IDs.
The export and release-notes commands refuse to overwrite existing files.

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

Run [the CLI](VALIDATION.md#local-check) and Node.js 20+ from your repository
root. The first command only identifies the file and exits with a confirmation
hint. The second runs the **trusted Lua file** in the validator. Review the
provider first. Avoid running it on untrusted pull requests.

```sh
gazette migrate
gazette migrate --confirm-migration
```

Gazette looks for one `GazetteProvider.lua` at the root or one folder below.
Use `--toc MyAddon/MyAddon.toc` to select an addon. For a provider without
a matching TOC, use `--provider path/GazetteProvider.lua --name MyAddon`.
The default language is `enUS`. Override it with `--content-locale`.
Migration probes `enUS`, `enGB`, `deDE`, `esES`, `esMX`, `frFR`, `itIT`, `koKR`,
`ptBR`, `ptPT`, `ruRU`, `zhCN` and `zhTW`. Supply extra `--migration-locale xxXX`
options for other clients. Review the inferred translations and redirects.

The new `gazette-migration/` folder contains the following files.

| File | Purpose |
| --- | --- |
| `CHANGELOG.md`, `CHANGELOG.deDE.md` and other detected languages | Editable release history with headings and categories |
| `.gazette/MyAddon.json` | Published IDs, exact records, language profiles and checksums |
| `MyAddon/GazetteProvider.lua` | Generated provider checked against the original in both load orders |
| `.github/workflows/provider-generate.yml` | Read-only packaging workflow with the detected languages and regional aliases |

Review the Gazette reference in the exported workflow. The current CLI
defaults to `@stable`. An older generator, including the one shipped in
v1.4.2, can export a fixed SHA. Keep it or opt in to [automatic updates](#choose-an-action-version).

Review the folder before merging it into the repository. Include the two
hidden directories. Existing output folders are protected. Use
`--migration-dir another-folder` to export again. The template assumes
`MyAddon/MyAddon.toc` and tags such as `v1.1.5`. Adapt paths for flat projects.
For future releases, update the changelogs and final TOC, run the exact
`gazette generate` command printed by migration, and commit the provider and
ledger before tagging. For tokenized TOCs run it on a copy with the final version.
The workflow checks both files to prevent a disposable runner from allocating
unrecorded IDs.

To run migration once in a **trusted** GitHub job, use the same setup as for
generation and pass the following inputs. The `migration-dir` output identifies
the result. When uploading the folder as an artifact, include hidden files
from this new folder only. The Action never commits the migration.

```yaml
- uses: simonjacknine/addongazette@stable
  id: migrate
  with:
    mode: migrate
    toc: MyAddon/MyAddon.toc
    confirm-migration: true
    migration-dir: gazette-migration
```

**Existing changelogs and ledger** — If you already have both, keep your
current ledger. To seed a ledger manually from existing Markdown and a
previous provider, follow these steps.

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

For imported `legacy` entries the ledger retains the published data, including
styles or Markdown that the editable list cannot represent exactly. A warning
identifies ignored edits by ID and language. Publish corrections under a new
version. New migrations record a digest of the parsed Markdown. Older ledgers
compare supplied fields against the snapshot without rewriting the ledger.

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

## Regional aliases

Map a client to an existing content language. Spanish clients can share one
file while Gazette reports the actual language `esES`.

```yaml
content-locale: enUS
translations: |
  esES=CHANGELOG.es.md
  ptBR=CHANGELOG.pt.md
locale-aliases: |
  esMX=esES
  enGB=enUS
  ptPT=ptBR
```

Use `--translation esES=CHANGELOG.es.md --locale-alias esMX=esES` locally.
Repeat the options for additional mappings. Destinations must be supplied
languages. Duplicate clients, aliases that replace actual translations and
alias chains fail. The generator checks both load orders for each alias.
Aliases leave the ledger language set and IDs unchanged. Keep supplying
them on each build. Find these fields under **Advanced settings** in Provider Studio.

If a client would miss a regional translation and receive an unrelated
default, Gazette suggests a mapping for the Spanish, Portuguese and English
pairs above. It leaves the choice of wording to the author.

## Drafts and hotfix tags

GitHub drafts require explicit approval for each import. Use a trusted
release JSON response or event with a boolean `draft` field and a nonempty
body. A published release continues to work without the option.

```yaml
mode: preview
source: github
release-file: release.json
tag: v1.1.5-hotfix
tag-suffix: '-hotfix'
allow-drafts: true
toc: dist/MyAddon/MyAddon.toc
```

```sh
gazette preview --source github --release-file release.json --tag v1.1.5-hotfix \
  --tag-suffix=-hotfix --allow-drafts --toc dist/MyAddon/MyAddon.toc
```

GitHub and Git lookups still use the **exact original tag**. The optional
suffix removes one literal ending from the tag and Markdown version headings
for matching against the numeric TOC. A normal `v1.1.5` tag also works.
Two headings that reduce to the same version are rejected. This is a
packaging convention. Both tags name the same release ID. To deliver a new
fix to existing readers, publish a new version such as `1.1.6`.

Without a file, `--allow-drafts` searches the repository's visible releases
for exactly one matching tag. The GitHub token must be able to read drafts.
If the runner has limited access, supply a trusted JSON export instead.
Keep that file outside your repository and package. A release marked
`draft: false` follows the usual preview and generation rules even with
`allow-drafts: true`.

**While the release is a draft**

- Use `preview` or `generate --dry-run` to validate it. Gazette withholds
  draft text in terminal output and job summaries, including parser and
  provider validation diagnostics. Build metadata such as version,
  release count and provisional ID can still appear.
- To test the actual provider, run `generate` locally in a disposable
  staging directory or use the Action in a private repository. The Action
  refuses draft generation when the caller is public, internal or unconfirmed.
  In a private build, the provider and ZIP **contain the unpublished text**.
  Keep uploads, caches and artifact sharing off. Use trusted runners and
  delete the staging directory after testing. BigWigs uses Git intent-to-add
  for a new draft provider to package the working copy without staging its text.
- Draft builds can read a ledger but never create, update or push one.
  The ID remains provisional. Use a clean workspace and regenerate after
  publication to record the final ID and text. Repeat `--init-state` if
  this is the first published build.

These safeguards rely on GitHub's boolean `draft` flag. Treat arbitrary
Markdown, tag annotations, translations and commit subjects as publishable
input. Other workflow steps can read the working directory.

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
| `bigwigs` | [One BigWigs-generated Markdown changelog](BIGWIGS.md#use-the-bigwigs-commit-changelog) from `changelog`. Use the 1.4.0 Action or later. |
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
Empty bodies fail. [Drafts require opt-in](#drafts-and-hotfix-tags).
A tag push can precede release publication.

The GitHub importer recognizes headings such as “What's new” and “Release
notes”, including emoji prefixes. Standard categories keep their types.
Custom headings are retained as prefixes on `important` entries. Common web
sections such as installation, contributors and downloads are skipped.
Preview the result, especially with a custom release template. The
[`changelog` importer](#changelog-format) uses `changed` for custom sections.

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

## Release and CurseForge workflows

Copy [provider-release.yml](provider-release.yml) and
[provider-curseforge.yml](provider-curseforge.yml) into `.github/workflows/`.
Call them from the trusted workflow that already handles your releases.
The example assumes a version tag, an addon folder named `MyAddon` and
`CHANGELOG.md` at the repository root.

```yaml
jobs:
  package:
    uses: ./.github/workflows/provider-release.yml
    with:
      addon: MyAddon
      tag: ${{ github.ref_name }}
      tag-suffix: '-hotfix'
  check-curseforge:
    needs: package
    if: needs.package.outputs.sha256 != ''
    uses: ./.github/workflows/provider-curseforge.yml
    with:
      addon: MyAddon
      sha256: ${{ needs.package.outputs.sha256 }}
```

The packaging job reads the caller's checkout. Run it at the intended tag.
It expands `@project-version@`, validates the provider, packages and checks
the ZIP, then uploads `MyAddon-package` and `MyAddon-gazette-reference` as
workflow artifacts. Choose `source: github` for GitHub release notes. The
optional `state` input selects a committed sequence ledger. Pass translations
and aliases as above. These templates target numeric TOC versions.

**Already using GitHub drafts?** Switch public draft builds to `mode: preview`.
For private draft testing, update any copied [release workflow](provider-release.yml).
Changing the Action reference alone leaves your own upload steps in place.
In `generate` and `preview`, the `draft` output is `'true'` for GitHub drafts
and `'false'` otherwise. When drafts are enabled, require
`steps.generate.outputs.draft == 'false'` before sharing files. The template
checks the draft ZIP locally on the runner and skips the digest and artifact
uploads. Skip dependent upload jobs when the digest is empty. Run the workflow
again after publication to build the final package.

The second job downloads both artifacts from the same run, checks the entire
ZIP against the build's SHA-256 and compares its TOC and Lua bytes with the
staged reference. Set `needs: check-curseforge` on your existing upload job
and use `MyAddon.zip` from `MyAddon-package` unchanged. Keep publishing
credentials in the upload job. The templates only build and verify artifacts.
If you already produce your own ZIP, [add the verification step](#add-to-an-existing-build)
immediately before uploading it.
