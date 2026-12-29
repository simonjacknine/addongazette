# Use Addon Gazette with BigWigs Packager

[Get the two BigWigs steps](https://simonjacknine.github.io/addongazette/#bigwigs) · [Download the full workflow](provider-bigwigs.yml) · [Action inputs](../action.yml) · [Provider API v1.1](API.md)

**Add two Gazette steps to your existing BigWigs job.** Prepare the provider
before packaging, then verify every ZIP before upload. Run BigWigs with
`-d` so it builds without publishing. Gazette is optional for players.

Packaging a standard ZIP instead? [Extend an existing workflow](https://simonjacknine.github.io/addongazette/#existing)
or [create a new workflow](https://simonjacknine.github.io/addongazette/#workflow).

The examples use `simonjacknine/addongazette@stable` and pin BigWigs Packager
**2.7.0** separately. If your project already uses `BigWigsMods/packager@v2`,
keep it. [Choose one Gazette reference](GENERATION.md#choose-an-action-version)
for generation, validation, release notes and ZIP checks. Existing Gazette
pins keep working. Switching to automatic updates is optional.

## Add Gazette to a release job

1. List the provider **once** in each supported source TOC. Keep the current
   version field. A minimal example using the BigWigs token is shown below.
2. Check out the exact release tag in a fresh, trusted Git workspace.
   Use `fetch-depth: 0` for tag history. Run from the repository root
   on Linux with Python 3.12 and Node.js 24 for generation.
3. Choose **generate** for a new provider or **validate** for a provider
   you already maintain. Put this step before your BigWigs build.
4. Add [the ZIP check](#build-and-verify) after BigWigs. [Upload only verified ZIPs](#choose-when-to-publish)
   through your separate uploader. The [full example](provider-bigwigs.yml)
   saves the checked ZIPs and release notes as GitHub Actions artifacts.

```toc
## Version: @project-version@
## X-AddonGazette: 1
GazetteProvider.lua
```

The `X-AddonGazette` marker is optional. If the generated file only exists
in CI, use this **instead of** the plain provider line for a development
checkout that should also load in WoW.

```toc
#@non-debug@
# GazetteProvider.lua
#@end-non-debug@
```

Gazette evaluates BigWigs debug, do-not-package and alpha blocks in memory.
Keep the provider outside `no-lib-strip` blocks. All shipped flavors need
the same version and an unconditional provider line in their final TOCs.

### Generate from a changelog

```yaml
- name: Generate and validate patch notes
  uses: simonjacknine/addongazette@stable
  with:
    mode: generate
    source: changelog
    changelog: 'CHANGELOG.md'
    packager: bigwigs
    addon-name: 'MyAddon'
    optional-dependency: 'true'
    content-locale: enUS
```

The [Keep a Changelog 1.1.0 template](../examples/CHANGELOG.md) is optional.
This example also accepts [mixed lists and custom sections](GENERATION.md#changelog-format).
Use `format-check: strict` on the generation step to stop on style warnings.
A single file can supply the history in WoW and the current release notes
for GitHub. See [generation](GENERATION.md) for translations, locale aliases,
annotated tags, release events and other sources. A GitHub release must
already exist to serve as the source for that build.

### Keep a checked-in provider

In Studio choose **Checked-in GazetteProvider.lua** or use the
[validation workflow](provider-bigwigs-checked-in.yml). It runs on tags
without a slash, including short versions. No ID ledger or write access
is needed. To add just the preparation step to your job, use this snippet.

```yaml
- uses: simonjacknine/addongazette@stable
  with:
    mode: validate
    packager: bigwigs
    addon-name: MyAddon
    locale: enUS
```

Commit the provider and TOCs in your own repository first. Validation uses
the API v1.1 receiver and leaves your Lua code intact. To switch from a
published provider to generation, [migrate the existing IDs](GENERATION.md#migrate-a-provider)
before your first automated release.

### Build and verify

```yaml
- uses: BigWigsMods/packager@01e8631a69c69d7654c788d152630d5fed9e3812 # v2.7.0
  with:
    args: -d
- name: Verify the provider and TOC in the ZIP
  id: gazette_check
  uses: simonjacknine/addongazette@stable
  with:
    mode: verify-zip
    packager: bigwigs
    addon-name: 'MyAddon'
    optional-dependency: 'true'
    locale: enUS
    archive: '.release/*.zip'
```

Use the installed folder name for `addon-name`. Gazette can also infer the
name from `package-as` or unambiguous TOCs. For custom layouts, set `toc`
and `provider` to repository-relative paths in both Gazette steps. The
provider defaults to `GazetteProvider.lua` beside the TOC. If you use
BigWigs `-m`, pass the same file via `pkgmeta` in both steps. Match your
existing flavor flags and output directory. Keep unrelated ZIPs out of
the glob, including old archives on self-hosted runners.

When your only TOC is `MyAddon_Mainline.toc`, BigWigs needs
`package-as: MyAddon`. Gazette adds this to the working metadata if
the name is unambiguous. For a nested source directory, configure
`move-folders` so that the installed addon is at the top level. For
example, a checkout with `Source/MyAddon.toc` can use these directives.

```yaml
package-as: MyAddon
move-folders:
  MyAddon/Source: MyAddon
```

Commit these directives first if BigWigs must create the input changelog
before Gazette runs. Place comments on separate lines in metadata lists.
BigWigs can interpret inline comments as part of a slug or file pattern.

For each matched file, Gazette checks the exact provider bytes and every
matching packaged manifest, including flavor-only TOCs such as
`MyAddon_Camelot.toc`. Normal and NoLib ZIPs are inspected independently.
Gazette validates the **trusted checkout** provider, including its current
version, without extracting or running Lua from the ZIP. Missing matches,
ambiguous entries, wrong versions or a missing provider fail the step.
The `archive-digests` output maps each verified path to its SHA-256 in JSON.

Gazette also checks for the TOCs of additional top-level addons detected
from `move-folders`. Require extra folders explicitly when needed by adding
this input to the verification step. Each folder needs a matching TOC.

```yaml
required-folders: |
  MyAddon_Options
  MyAddon_Data
```

## What changes in the checkout

Use a disposable build checkout. `generate` writes the provider. BigWigs
skips untracked files, so Gazette adds **only** a newly untracked generated
provider to the local Git index, even if ignored by Git. The source TOCs
stay untouched. Neither the provider nor metadata edits are committed or
pushed by the preparation step. An explicitly configured remote ID ledger
has its own write permissions.

Both `generate` and `validate` prepare `.pkgmeta`, falling back to
`pkgmeta.yaml` or creating `.pkgmeta` when neither exists. They merge
the following entries into existing block lists without duplicating them.

```yaml
plain-copy:
  - GazetteProvider.lua
optional-dependencies:
  - addon-gazette
```

`plain-copy` preserves provider bytes and literal tokens. Check your
`ignore` rules if the provider is excluded. Gazette rejects conflicting
relations, ambiguous metadata and unsupported forms of the lists it edits.

**Optional by default.** BigWigs uses the CurseForge slug `addon-gazette`
when uploading. This helps players discover Gazette without bundling it,
forcing installation or adding a required WoW dependency. To opt out,
set `optional-dependency: 'false'` in the Gazette steps or use
`--no-optional-dependency` on the CLI. Existing relations are preserved.
The `plain-copy` safeguard stays active. Other uploaders can consume the
[Action's relation output](DIRECTORY.md). Directory submission is separate
and voluntary. The Action never opens a listing issue.

Use `preview`, `generate --dry-run` or `verify-zip` for read-only checks.
For local use, install the [development prerequisites](DEVELOPMENT.md#verification)
and run the tools from your addon's checkout, for example on tag `v1.2.3`.

```sh
gazette() { /path/to/addongazette/.venv/bin/python /path/to/addongazette/tools/gazette "$@"; }
gazette preview --packager bigwigs --tag v1.2.3
gazette generate --packager bigwigs --tag v1.2.3
bash /path/to/packager/release.sh -d
gazette verify-zip '.release/*.zip' --packager bigwigs --tag v1.2.3 --locale enUS --locale deDE
```

## Versions and stable release IDs

Gazette resolves `@project-version@` in memory. A tag of `v1.2.3` keeps
the leading `v` in the generated provider if BigWigs will put it in the TOC.
The matching changelog heading is `[1.2.3]` and the numeric ID is `1002003`.
Fixed TOC versions work too. If the tag and the TOC both use dotted numeric
versions, they must agree apart from a leading `v`, even when validating
an existing provider. Avoid stripping a suffix that BigWigs keeps.
If several tags point at the same commit, trigger the job from the desired tag.

Use **Sequence** in Studio for tags such as `v431.1`, betas or backports.
In an existing workflow, these generation inputs select a dedicated ledger.

```yaml
id-strategy: sequence
state-branch: auto
init-state: 'true'
```

Use `init-state` **only once**, for a new history. Remove it after the first
successful write. `auto` expands to `gazette-state/MyAddon`. Studio writes
the explicit branch name and configures concurrency. This option needs
`contents: write` and checkout credentials. Use only on trusted refs and
serialize releases. For a local ledger use `--id-strategy sequence --state
.gazette/ids.json --init-state` on the first run, then persist and reuse
that file. See [ledger management](GENERATION.md) for recovery and migrations.

## Use the BigWigs commit changelog

If you use the **automatically generated** BigWigs Markdown log, choose
**BigWigs commit changelog** in Studio. Leave the file field empty to run
the preparatory build, or provide an existing Markdown file. The equivalent
local sequence for a fresh checkout with one release tag is below.

```sh
bash /path/to/packager/release.sh -d -z
gazette generate --packager bigwigs --source bigwigs --changelog .release/MyAddon/CHANGELOG.md
bash /path/to/packager/release.sh -d
gazette verify-zip '.release/*.zip' --packager bigwigs
```

The first pass generates the Markdown without ZIPs or uploads. Adjust the
path for your project and run a complete second build, especially if you
move folders. Gazette imports one release and its date. It checks the
version, skips navigation links and indented commit bodies, maps `feat`
to Added and `fix` to Fixed, and flags recognized breaking changes and
reverts as Important. Other subjects become Changed. Review the titles
for players. Use `source: changelog` for a curated Keep a Changelog file.

To reuse the selected section of that curated file in BigWigs, run
[release-notes](GENERATION.md#generate-github-release-notes) **before**
packaging, copy its output to `RELEASE.md` and confirm it is nonempty.
Set `manual-changelog` in your own metadata with `filename: RELEASE.md`
and `markup-type: markdown`. Avoid publishing the full draft history.

## Choose when to publish

The supplied workflow stops after validation and artifact storage.
For an existing release pipeline, keep your secrets in the upload step.
Use one uploader per destination. A verification step after a publishing
BigWigs call runs too late to stop that upload. A successful `-d` build
can gate a second BigWigs call, but the second call rebuilds the files.
For byte-for-byte assurance, publish the verified artifacts directly
with an uploader that accepts existing ZIPs.

### Experimental pre-upload check

The [local prototype patch](bigwigs-pre-upload.patch) targets a **separate
checkout** of BigWigs v2.7.0. It is not part of stock BigWigs or the
downloaded workflow. Apply it only to a disposable copy for testing.

```sh
git -C /path/to/packager apply /path/to/addongazette/docs/bigwigs-pre-upload.patch
BIGWIGS_PRE_UPLOAD=/absolute/path/check.sh bash /path/to/packager/release.sh -d
```

The patched script calls one trusted executable in the addon checkout
after ZIP creation, before uploads, including during `-d` tests. It passes
the new ZIP paths as individual arguments and only forwards `PATH` from
the environment. A nonzero exit stops deployment. No ZIP means no check
with `-z`. The process still has access to the runner's files. Review the
executable like any other release code. One possible `check.sh` for a
checkout with a unique tag follows.

```bash
#!/usr/bin/env bash
set -euo pipefail
for archive in "$@"; do
  /path/to/addongazette/.venv/bin/python /path/to/addongazette/tools/gazette \
    verify-zip "$archive" --packager bigwigs
done
```

[Run the integration tests](DEVELOPMENT.md#test-bigwigs-packaging-locally) ·
[BigWigs workflow](https://github.com/BigWigsMods/packager/wiki/GitHub-Actions-workflow) ·
[PackageMeta directives](https://github.com/BigWigsMods/packager/wiki/Preparing-the-PackageMeta-File)
