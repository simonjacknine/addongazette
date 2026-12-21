# Choose a provider

The [structured provider](../examples/Structured/GazetteProvider.lua) follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Each standard
heading becomes a [lowercase Lua change type](API.md#structured-changes).
These categories are optional. A plain provider can supply a list of strings in `lines`.

With a `CHANGELOG.md`, [add two steps to an existing GitHub Actions workflow](https://simonjacknine.github.io/addongazette/#existing),
use [BigWigs Packager](https://simonjacknine.github.io/addongazette/#bigwigs)
or [create a new workflow](https://simonjacknine.github.io/addongazette/#workflow).
For manual builds, [import the file](https://simonjacknine.github.io/addongazette/#import)
or [write notes directly](https://simonjacknine.github.io/addongazette/#write).

[Download all five runnable projects](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/GazetteExamples.zip) or copy just the Lua file you need. The ZIP contains five separate
addon folders. Extract them into `Interface/AddOns` in your
[client folder](../README.md#install), enable the
examples you want and reload. For instance, run `/gazette check GazetteExampleStructured`.

All five examples use the reader's client list. Keep your own addon's supported
Interface values when copying an example.

## Basic

Use [Basic](../examples/Basic/GazetteProvider.lua) for a single list of notes.
Follow the [quickstart](QUICKSTART.md). Only edit the data at the top.
The title falls back to your TOC title.

## Standard

- [Structured](../examples/Structured/GazetteProvider.lua) gives you a profile and change-type filters. Use `added`, `changed`, `deprecated`, `removed`, `fixed` and `security`. The optional `important` type highlights player alerts. Gazette translates the labels.
- [Markdown](../examples/Markdown/GazetteProvider.lua) accepts a local multiline string per release. See the [supported subset](API.md#markdown).

The shared adapter derives plain `lines` from change
texts, block texts or nonempty Markdown lines. It keeps explicit `lines`.
These fallbacks preserve text, with simpler presentation. Make sure both
the primary format and any legacy fallback meet the [limits](API.md#batch-limits).
Invalid primary data still fails validation.

## Advanced

- [Localized](../examples/Localized/GazetteProvider.lua) selects the player's language with an English fallback. Use the same ID and version for all translations. It opts into [translation refresh](API.md#localized-releases).
- [Existing changelog](../examples/ExistingChangelog/GazetteProvider.lua) maps a private Lua table to releases. Load the data file first. Set the installed ID explicitly to exclude newer drafts.
- For custom fetch logic, use the [API contract](API.md#the-fetch-callback).
  Keep the registration and queue handling from the starter. Direct registration
  returns a result immediately. For queued registrations, check the status
  after Gazette loads.

### Load-on-demand addons

List the provider in your own load-on-demand TOC after the data it reads.
You can include `## X-AddonGazette: 1` for early discovery. Before loading,
the card can show only the marker or archived data. Trigger the addon's
normal loading event and run `/gazette check MyAddon` again. The provider
registers immediately if Gazette is ready. Otherwise its queue entry is
picked up on Gazette startup. No forced load or hard dependency is needed.

## Before publishing

[Inspect the final ZIP](https://simonjacknine.github.io/addongazette/#check), then
try a fresh import in WoW and an update from an older archive. Confirm that your
catalog profile, search filters and history agree. Run the addon with Gazette
disabled too. Keep the MIT notice in copies of the provider.

[Share your integration](https://simonjacknine.github.io/addongazette/#publish) · [Migration](MIGRATION.md) · [Troubleshooting](TROUBLESHOOTING.md)
