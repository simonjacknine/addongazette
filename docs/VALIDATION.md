# Check your provider before publishing

The `gazette validate` command loads a **standalone Lua file** in a disposable
Lua 5.1 environment. It uses the same provider validation, parser and archive
code as the addon. It never writes to the game or SavedVariables.

To turn Markdown or release messages into a checked provider, see
[automatic generation](GENERATION.md). Generation, preview and migration also need Node.js.

For [BigWigs projects](BIGWIGS.md), `validate --packager bigwigs` also
prepares the checkout for packaging. For a read-only check on a built ZIP,
use `verify-zip --packager bigwigs` against a trusted source provider.
This mode needs Lupa. Regular `verify-zip` compares staged bytes only.

## Local check

From a checkout of [Addon Gazette](https://github.com/simonjacknine/addongazette),
install Python 3.10 or later and run the following in a POSIX shell.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
export PATH="$PWD/tools:$PWD/.venv/bin:$PATH"
gazette validate examples/Basic/GazetteProvider.lua --toc examples/Basic/Basic.toc
```

You can now change to your own addon folder and run the short command.
On Windows use `.venv\Scripts\python.exe tools\gazette validate path\to\GazetteProvider.lua`
from the Gazette checkout after installing Lupa in the virtual environment.

```sh
gazette validate GazetteProvider.lua
gazette validate GazetteProvider.lua --toc MyAddon.toc --locale deDE
gazette validate GazetteProvider.lua --previous previous/GazetteProvider.lua
```

| Option | What it checks |
| --- | --- |
| `--toc MyAddon.toc` | File exists and lists the provider exactly once at the right relative path. A declared version must match exactly. Use the packaged TOC after replacing version tokens. |
| `--name MyAddon` | Technical folder name. Defaults to the TOC stem or `MyAddon`. |
| `--locale deDE` | Simulate `GetLocale()`. Default is `enUS`. Run once for each translation and fallback. |
| `--previous path.lua` | Compare the previous published provider for the same locale. Reject modified content, removals and newly inserted IDs below the previous highest ID. A one-way change to withdrawn status is allowed. |
| `--allow-trim` | With `--previous`, allow removal of an old prefix strictly below the lowest included ID. All checks on retained IDs still apply. |

A zero exit status means both load orders produced identical archives and
profiles. The validator checks the complete first import and compares
incremental results at the first, middle and penultimate available IDs and
the prior published ID where applicable. A field error such as
`releases[2].changes[1].type` identifies an array position. See
[limits](API.md#batch-limits) and [troubleshooting](TROUBLESHOOTING.md).

## Scope

Run this only on trusted project files. Validation executes provider code.
It limits execution time, Lua memory and available globals. These limits
help with mistakes and do not provide isolation against hostile code.
A provider receives its addon name, an empty namespace, a small standard
library, `GetLocale` and enabled-addon checks. A file that depends on other
modules or the WoW UI needs a self-contained fixture or the
[game checks](API.md#testing). Keep the validator outside your game ZIP.

## GitHub Action

Copy [provider-check.yml](provider-check.yml) to
`.github/workflows/provider-check.yml` in your addon repository. Change
`MyAddon.toc` and the provider path to match your checkout. The sample
runs on pushes to main, version tags and manual triggers. It pins the
validator to a tested commit. It uses a Linux runner with Python 3.12,
read-only repository access and no secrets.

Already have a release workflow? Add this step after checkout and Python
setup, before building or uploading the addon. A failed check stops the job.

```yaml
- uses: simonjacknine/addongazette@6815144e241fde07be829bc0d62f126590acf9f9
  with:
    provider: GazetteProvider.lua
    toc: MyAddon.toc
    locale: enUS
```

In the default `validate` mode all inputs are optional. The provider defaults to `GazetteProvider.lua`,
the locale to `enUS`. Omit `toc` to skip manifest checks. Supply
`addon-name` for a folder name that differs from the manifest stem.
Set `previous` to a trusted prior Lua file available in the checkout to
check published IDs. Set `allow-trim: 'true'` only when deliberately
removing the oldest entries. To check several translations, run the step for each
locale. See the [action definition](../action.yml) and
[Gazette's own workflow](../.github/workflows/providers.yml).

Use a separate read-only verification job for contributors. Avoid running
untrusted provider files in a privileged workflow or with release secrets.
