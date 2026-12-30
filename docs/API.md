# Addon Gazette 1.5.4 · Provider API v1.1

Publish patch notes with the addon you already ship. Gazette reads them locally
and gives players a searchable archive and an opt-in news feed.

The [1.5.4 reader](../README.md#install) targets Retail, Classic Era (including
Hardcore), Burning Crusade Classic Anniversary, Mists of Pandaria Classic and
WoW Forever. The same API accepts schemas `1` and `1.1` on all five clients.
Keep your addon's own Interface values. List `GazetteProvider.lua` exactly once
in each relevant TOC and test your addon with Gazette enabled and disabled.
Gazette stores data separately in each client installation.

**Provider API v1.1 follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) for structured patch notes.**
Each of the six standard headings maps to a distinct [change type](#structured-changes)
and in-game filter. For example, `### Security` becomes `type = "security"`.
Gazette adds numeric release IDs, optional headlines and the `important` type.

**Using a coding assistant?** [AI – Start here](AI_START.md) includes a copyable
prompt and steps for integrating and testing this API in your addon.

**Upgrading to API v1.1?** [Regenerate or replace the adapter](MIGRATION.md),
set `schemaVersion = 1.1` and check for the new features when you use them.
Keep your technical addon name and published IDs. This version adds
[six change types](#structured-changes) and [withdrawn releases](#withdrawn-releases).
The addon build number, provider API version and Keep a Changelog version
are independent.

[Quickstart](#quickstart) · [Registration](#registration) · [Archive](#release-ids-and-archive-behavior) · [Formats](#content-formats) · [Limits](#batch-limits) · [Profile](#addon-profile) · [Languages](#localized-releases) · [Validation](#validate-a-batch) · [Diagnostics](#diagnostics) · [Errors](#errors) · [Testing](#testing)

## Quickstart

**BigWigs Packager** can use the same registration code. [Prepare your
provider](BIGWIGS.md) with the original TOC, preserve the full version tag
and verify all shipped flavors. The default optional CurseForge relation
does not change loading order, the API schema or the player's installation requirements.

**Using GitHub Actions?** New workflows use `simonjacknine/addongazette@stable`.
[Action updates](GENERATION.md#choose-an-action-version) are independent of
the Lua schema. Existing providers retain their registration and release IDs.

**Starting from a CHANGELOG.md?** Import the [full file](../examples/CHANGELOG.md)
with [Studio or the generator](GENERATION.md#changelog-format) before packaging.
Keep a Changelog formatting is optional. The importer can combine plain notes
and custom sections into existing API v1.1 change types. Handwritten providers
can supply [plain text or other content formats](#content-formats) directly.
Studio and the generator omit `[Unreleased]` from Lua and preserve `[YANKED]` as
[`yanked = true`](#withdrawn-releases) on historical releases. The Lua
`markdown` field renders one release and would expose drafts if given the whole file.

**For automated builds** use [`gazette generate`](GENERATION.md) or
the [release workflow](provider-generate.yml). The generator uses this same
API v1.1 contract. [Keep published IDs](GENERATION.md#migrate-a-provider)
when adopting it for an existing provider.

[Provider studio](https://simonjacknine.github.io/addongazette/) generates
a complete provider in your browser. Import Markdown or enter your notes by
hand. [Save the project file](QUICKSTART.md#choose-a-starting-point)
for subsequent releases. For plain text, use the starter below.

1. [Download GazetteProvider.lua](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/Basic/GazetteProvider.lua) and copy it into your addon folder.
2. Add `GazetteProvider.lua` to the file list of your TOC. Replace the sample
   release at the top of the file. No dependency or account setup is required.
3. Enable both addons and reload. Run `/gazette check MyAddon` using your folder
   name. Check a phrase in Search, then select the star or **Subscribe** to see unread news.

For the next update, add just the second record. This replaces only the
`releases` table in the [starter](../examples/Basic/GazetteProvider.lua).

```lua
local releases = {
    { id = 1, version = "1.0.0", lines = { "Added saved quest filters." } },
    { id = 2, version = "1.1.0", lines = { "Added a zone filter." } },
}
```

The starter selects the highest published ID in either order. Exclude drafts.
Keep old records unchanged. Use one content format per release unless you
need fallbacks. See the [provider guide](PROVIDER_TEMPLATE.md) for options.
Optional TOC metadata `## X-AddonGazette: 1` advertises your addon before
it loads. Only registration imports its notes.

After publishing, you can [list your addon in the directory](DIRECTORY.md) once.
Future releases need no new submission. In-game registration stays local and
still runs whenever your addon loads.

## Registration

Use the technical addon folder name that WoW passes as the first file argument
(`local addonName = ...`). Use the same spelling and case on every load. The
receiver accepts names up to 128 bytes using letters, digits, underscore, and
hyphen, with optional leading exclamation marks.

```lua
local ok, code = AddonGazette.Register(addonName, provider)
```

Call `Register` with a dot. It returns `true` on success or `false, code`
on failure. Registration and any requested fetch are synchronous. Load the
provider after its local data is available. Load-on-demand addons can register
when their own files load.

| Provider field | Type | Contract |
| --- | --- | --- |
| `schemaVersion` | number | Required. Use `1.1`. |
| `currentReleaseId` | integer | Required. Installed release ID, from 1 to 2,147,483,647. |
| `currentVersion` | string | Required. Visible version, up to 80 bytes. When Gazette fetches a batch, the record whose `id` equals `currentReleaseId` must have exactly this `version` string. |
| `yankedIds` | table | Optional dense array of up to 256 unique, positive release IDs below the installed ID. See [withdrawals](#withdrawn-releases). |
| `getReleases` | function | Required. Returns a dense array of available releases. |
| `profile` | table | Optional. Catalog name, category, description, logo, author and locale. |

If Gazette loads first, use the receiver when available. If your addon loads
first, append the pair `{ addonName, provider }` to
`_G.AddonGazettePendingV1` as shown in the [starter](../examples/Basic/GazetteProvider.lua).
Gazette processes positions 1–256 at initialization, skipping empty slots. Queue entries have
no immediate return value. An optional TOC marker advertises participation
without installing a dependency or loading any addon.

The receiver exposes `apiVersion = 1` (major), `apiMinorVersion = 1` (minor)
and `schemaVersion = 1.1`. Existing major-version checks keep working in both
load orders. A custom adapter can check `api.apiVersion == 1` and
`(api.apiMinorVersion or 0) >= 1`. Use the flags below when you only need
one feature. Older receivers may omit `features`.

| Flag | First supported build | Capability |
| --- | --- | --- |
| `features.keepAChangelog` | 1.1.1 | Six independent change types with localized labels and filters |
| `features.yankedReleases` | 1.1.1 | Withdrawals in full batches and cached archives |
| `features.styledBlocks` | 0.1.2 | Formatted blocks |
| `features.markdown` | 0.1.3 | Markdown subset |
| `features.addonProfiles` | 0.1.4 | Catalog profile and logo |
| `features.structuredChanges` | 1.0.0 | Typed, searchable change entries with localized labels |
| `features.providerMetadata` | 1.0.0 | Optional `profile.author` and `profile.locale` |
| `features.releaseLocale` | 1.0.0 | Language metadata on individual releases |
| `features.localeRefresh` | 1.0.0 | Optional translation refresh with stable IDs |
| `features.validation` | 1.0.0 | Check a materialized batch with `AddonGazette.Validate` |
| `features.diagnostics` | 1.0.0 | `AddonGazette.GetStatus(addonName)` |
| `features.importSummary` | 1.0.0 | Version, import action, counts and warnings |
| `features.queueStatus` | 1.0.0 | `AddonGazette.GetQueueStatus()` |
| `features.detailedIssues` | 1.0.0 | Structured diagnostics with field paths |

The v1.1 starter requires Addon Gazette 1.1.1 or later. A text fallback
can supply a different presentation to a receiver that accepts your schema.
The v1.1 receiver also accepts published v1 providers. Their `new` and
`improved` entries map to `added` and `changed` in the archive.

## Release IDs and archive behavior

Use one increasing ID sequence per technical addon name. Reuse an ID for
the same release across clients. IDs can have gaps and must remain stable across updates, translations, and
downgrades. A version like `"2.1.0-beta2"` is display text. Gazette uses the
numeric ID to compare releases. Assign a new ID when you want players who
already imported a preview or release to receive revised notes.

### The fetch callback

The starter supplies this logic. Custom providers with future drafts must
set `installed` explicitly. Here `releases` is the same list as in the
[quickstart](#quickstart) and the installed version is the second record.

```lua
local installed = releases[2]
local provider = {
    schemaVersion = 1.1,
    currentReleaseId = installed.id,
    currentVersion = installed.version,
    getReleases = function(afterReleaseId)
        local result = {}
        for _, release in ipairs(releases) do
            if release.id <= installed.id
                and (afterReleaseId == nil or release.id > afterReleaseId) then
                result[#result + 1] = release
            end
        end
        return result
    end,
}
```

With a `nil` anchor, return all bundled releases through `currentReleaseId`.
With an anchor, return the bundled releases whose IDs are strictly greater
than `afterReleaseId` and at most `currentReleaseId`. The example returns
IDs 1 and 2 for `nil`, and ID 2 for anchor 1. Record order is flexible.

Gazette requests a batch on first import, on an upgrade past the highest
archived ID, to recover a missing installed release on downgrade, or for
an [opt-in language change](#localized-releases).
Every requested batch must include the record whose
`id` equals `currentReleaseId` exactly once, with a `version` string identical
to `currentVersion`, including case and any suffix. A missing record, a
version mismatch, an empty array, or a `nil` result yields `invalid_batch`.

Always support `getReleases(nil)`, even for existing users. On a downgrade
Gazette first checks the installed ID in the archive. If that entry was
removed or skipped, Gazette requests the normal full batch and validates
it against the installed version. It saves only the missing installed entry,
marks it as read and preserves all retained notes and their read states.
Other removed versions stay removed. This uses the existing API v1.1 signature.
The table below describes the default behavior with no translation refresh.

| Player state | Gazette behavior |
| --- | --- |
| First successful import | Calls `getReleases(nil)` and archives the supplied history. Only the installed release becomes unread. |
| Installed ID exceeds the archive anchor | Calls `getReleases(anchor)`. All newly imported records become unread. |
| Installed ID already archived | Skips the callback. Newer records stay in the archive and are omitted from Daily News until eligible again. |
| Installed ID below the anchor and missing | Calls `getReleases(nil)` and recovers just that ID as read. The anchor stays at its previous value. |
| Callback throws or returns invalid data | Keeps the previous archive and anchor. The catalog offers a retry for a failed import. |
| Addon is absent or has not registered this session | Stored history stays available for browsing and search. Daily News uses successfully registered addons. |

For example, an account has IDs 5 through 24 and installs ID 3. Gazette
requests `getReleases(nil)`. If the provider returns IDs 1 through 3, Gazette
keeps ID 3 alongside 5 through 24. Reloading at ID 3 needs no fetch. Upgrading
to 25 calls `getReleases(24)`. An invalid recovery batch leaves the archive
unchanged and can be retried from the catalog.

Subscriptions and read status are account-wide. A paused subscription
still has searchable patch notes.

### Reading, display and retention

- The catalog opens five releases at a time by default. Page size changes
  presentation only. **Version overview** shows up to two lines from the
  headline and first note. Players can expand several versions in place.
  A search result opens the matching release on its own.
- Daily News groups eligible unread releases from subscribed, registered
  providers in one scrollable list. The highest eligible unread ID leads
  each group. Its date determines group order. Earlier releases expand
  inline in descending ID order. Keep using the same API v1.1 callback.
- Opening, folding or scrolling leaves read state unchanged. Players can
  mark one release, a whole addon or all of Daily News as read. Bulk actions
  apply immediately and include collapsed entries. In version history,
  they cover all pages of that addon. If an import changes the selection
  before a click, Gazette refreshes the list and keeps those notes unread.
  Undo restores the releases changed by the last read action.
- News and date-sorted search prefer `YYYY-MM-DD` and also recognize
  `DD.MM.YYYY` and English dates such as `Dec 11, 2026`. They use the import
  day when the supplied date is missing or invalid. Older notes with neither
  date appear last. Ties use technical addon name, then descending ID.
- Manual cleanup requires a fresh confirmation if the exact set of releases
  changes. Automatic cleanup on registration defaults to off. Both protect
  the 20 newest IDs per addon, the installed ID, unread notes and the
  releases available for Undo.
- [Erase all Gazette data](TROUBLESHOOTING.md#erase-local-gazette-data)
  clears the entire account archive for this client, including protected
  releases, profiles, subscriptions, read state and settings. Live imports
  pause until the next UI reload or login. No automatic reload occurs.
- Demo subscriptions and read actions live in memory. Public registrations
  and diagnostics always use the live account archive. Both cleanup modes
  pause during the demo. Closing the demo clears its navigation and Undo.
- A UI reload starts a fresh registration session with the saved archive.
  When your updated provider loads and reports a higher ID, Gazette imports
  the new releases even if the player keeps the window closed. Reusing an
  ID for a different build does not create an unread update.
- Alerts are queued once per successful provider registration per session.
  Only originally queued IDs that are still unread, subscribed and unmuted
  can trigger alerts. Chat and sound remain available after a reload.
  Automatic opening requires a character login and waits for combat to end.

## Content formats

A release is a plain Lua table with these fields.

| Release field | Contract |
| --- | --- |
| `id` | Required. Positive integer up to 2,147,483,647. |
| `version` | Required. Display string up to 80 bytes. |
| `headline` | Optional. Short title up to 240 bytes. |
| `locale` | Optional language of this release, such as `deDE`. Overrides the default from the supplied profile. Use the actual language of a fallback translation. |
| `date` | Optional. Display string up to 48 bytes. ISO dates such as `2026-11-29` work well. |
| `yanked` | Optional boolean. Set to `true` for a withdrawn historical record. |
| `changes`, `blocks`, `markdown`, `lines` | Include at least one. Precedence in API v1.1 is `changes` → `blocks` → `markdown` → `lines`. |

Use UTF-8 text. Array containers are dense, one-based Lua tables without
metatables. A selected format must be valid even when a fallback is present.
Gazette treats provider-supplied WoW markup as literal text.

### Withdrawn releases

Keep the original ID, version, date and text. Mark the older release
`yanked = true` and include its ID in `provider.yankedIds`. The starter and
generator derive the list automatically. This lets a client with a cached
copy learn about the withdrawal even when `getReleases(afterReleaseId)`
only returns newer versions. For a trimmed changelog the generator still
sends the IDs of earlier withdrawals, up to 256 withdrawals in total.

Gazette labels the record in the archive and clears its unread flag after
successful registration. Withdrawn records stay read even after Undo.
Gazette never restores a cleaned-up entry just to mark
it withdrawn. A withdrawn release cannot be the installed release. Publish
a corrected build with a new, higher ID and leave the withdrawal in place.

### Structured changes

Use `changes` for uniform styling and filtering by change type. Each entry
is a plain table with a required lowercase `type` and a required `text`
string of 1–2,048 bytes. Use one line of plain text per entry. Order is
preserved. Gazette localizes the labels, while your addon supplies the
translated content. Search matches the plain text, version, headline and
addon name. The type filter limits body matches to lines of that type.

| Type | Meaning | Example |
| --- | --- | --- |
| `added` | A feature becomes available | Saved filters |
| `changed` | Existing behavior changes | Faster search |
| `deprecated` | A feature is scheduled for removal | Legacy import will retire next month |
| `removed` | A feature is gone | Removed the legacy importer |
| `fixed` | A problem is corrected | Restored scroll position |
| `security` | A security issue is addressed | Safer handling of shared settings |
| `important` | Gazette extension. Players need to know or act | Review a setting |

```lua
local release = {
    id = 12, version = "1.4.0", date = "2026-12-12",
    headline = "Quest list update",
    changes = {
        {type = "added", text = "Save your quest filters."},
        {type = "changed", text = "Search updates faster."},
        {type = "fixed", text = "The list remembers your scroll position."},
        {type = "important", text = "Review your zone setting."},
    },
    lines = {},
}
for i, change in ipairs(release.changes) do
    release.lines[i] = change.text
end
```

This snippet builds an individual release and derives a fallback without
duplicating the text. An unknown type, missing text or sparse array rejects
the whole requested batch with `invalid_batch`, even if valid `lines` are
present. Providers that need custom styles can keep using `blocks` alone.

### Plain text

Use `lines = { "First note", "Second note" }` for plain text or as a fallback
for structured content. Each element starts a new logical line. Long
lines wrap to fit the view. Every element must be a nonempty string up to
2,048 bytes. A newline (`\n`) or other control character inside an element
makes the selected batch invalid. Use separate array elements for line
breaks, or use Markdown when you want paragraphs separated by blank lines.

### Markdown

Use a Lua long string for the body of **one published release**. Gazette
renders the subset below. For a complete file with version headings, compare
links or drafts, use [the changelog importer](GENERATION.md#changelog-format).

| Syntax | Result |
| --- | --- |
| `# Heading` through `###### Heading` | A gold section heading. Heading levels share a style. |
| `- Item`, `* Item`, `+ Item` | A bullet item. |
| `1. Item` | A numbered item. The number is preserved as supplied. |
| Blank line | Starts a new paragraph. Single newlines within a paragraph become spaces. |
| `**Important**` | Gold emphasis inside a line or paragraph. |

Indentation does not create nested lists. Links, images, tables, raw HTML, and
single-asterisk italics have no dedicated renderer in this subset. CRLF and
LF are accepted, and tabs are normalized to spaces. For precise alignment,
font, color, or italic text, use formatted blocks.

### Formatted blocks

Use a block for a paragraph that requires an explicit style. The block
automatically wraps to the available width.

```lua
blocks = {
    {
        text = "Quest filters",
        align = "center",
        size = 20,
        color = "#FFD100",
        font = "quest",
        underline = true,
    },
    { text = "The new filters are available in the quest list." },
    {
        text = "Preview note",
        align = "right",
        italic = true,
        italicFont = "Media/Italic.ttf",
    },
}
```

| Block field | Contract |
| --- | --- |
| `text` | Required. A single nonempty string up to 2,048 bytes without newline or control characters. |
| `align` | `"left"` by default, `"center"`, or `"right"`. |
| `size` | Optional integer from 10 to 28. |
| `color` | Optional six-digit RGB code such as `"#FFD100"`. |
| `font` | `"game"` by default, `"quest"`, or `"chat"`. These are native WoW font presets. |
| `underline` | Optional boolean. A line is drawn beneath the block, below the last visual line when it wraps. |
| `italic` and `italicFont` | Set `italic = true` together with a relative path to a bundled italic TTF. Gazette uses the native preset if WoW cannot load the TTF. |

Style fields apply to the whole block. Font paths are relative to your addon
folder and limited to 160 bytes. Use forward slashes without a leading slash,
as in `Media/Italic.ttf`.

### Batch limits

| Limit | Maximum |
| --- | --- |
| Releases per requested batch | 256 |
| Changes, lines, blocks, or parsed Markdown elements per release | 192 |
| One change text, line, block, or parsed Markdown element | 2,048 bytes |
| Total selected content per fetch | 512 KiB |

The batch budget counts input Markdown bytes, or the text bytes in your
selected `changes`, `blocks` or `lines`. Unselected fallbacks do not count. Keep bundled history within these limits
for a first import as well as for incremental fetches. Gazette strips the
supported emphasis syntax from searchable Markdown text and stores the
language it received on import.

## Addon profile

Add this optional table alongside `schemaVersion` and `getReleases` in your
provider.

```lua
profile = {
    title = "Quest Tools",
    category = "quests",
    description = "Find quest targets and filter the quest list.",
    logo = "Media/GazetteLogo.tga",
    author = "Quest Tools Team",
    locale = "enUS",
}
```

| Profile field | Contract |
| --- | --- |
| `title` | Optional display name up to 96 bytes. Falls back to the TOC title, then to the technical addon name. |
| `category` | Optional. Use `"quests"`, `"combat"`, `"interface"`, `"utility"`, or `"other"`. Omission uses Other. |
| `description` | Optional tooltip text up to 240 bytes. Use one line of plain text. |
| `author` | Optional plain-text byline, up to 96 bytes. |
| `locale` | Optional language of the supplied content, two lowercase and two uppercase letters such as `enUS` or `deDE`. Select translated texts before registration. |
| `refreshLocale` | Optional boolean. Set to `true` with `locale` to refresh translations when that language changes. Defaults to off. |
| `logo` | Optional positive WoW FileDataID or relative `.tga`/`.blp` asset path up to 160 bytes. Bundle the asset in your addon and use forward slashes without a leading slash, as in `Media/GazetteLogo.tga`. |

Gazette displays logos at 48 × 48 UI units in the catalog and the news feed.
A square 64 × 64 source image is suitable. A missing or unloadable logo falls
back to the Gazette book. The catalog's **All** and **Subscribed** tabs are
player filters. Assign an actual category key to your provider.

Gazette saves the supplied profile on successful registration. By default,
a valid registration for the same addon name and release ID in the same
session returns `true` without fetching notes again. You can use it to
update the title and description for a new locale. Archived patch notes
retain the text imported earlier.

A valid registration for the same addon name with a different release ID
in that session returns `already_registered`. Reload the UI to register the
newly installed ID. Supplying a profile replaces its fields as a whole.
Omit `profile` to retain the stored profile.

## Localized releases

The [localized example](../examples/Localized/GazetteProvider.lua) selects
a language once, falls back to English and sets
`profile = {locale=locale, refreshLocale=true}`. Keep the same IDs and
version strings across translations. Your addon supplies every translation.
Gazette records the effective language alongside each new release and shows
it with the date. Optional per-release `locale` overrides the profile language
when a translation is missing. Older archives may have no language recorded.

- With the default settings a profile change updates the catalog. Retained
  notes keep their original language until removed.
- With `refreshLocale=true`, changing the supplied language requests
  `getReleases(nil)` even for an installed ID already in the archive. This
  also works when registering the same ID again in one session. An unknown
  archived language can trigger an initial refresh. Explicit fallback
  languages are remembered so they do not cause repeated fetches.
- A complete valid response updates retained IDs included in the batch.
  Their versions must match exactly. Omitted notes stay in their previous
  language. Previously removed records stay absent except for the normal
  recovery of a missing installed ID. Import dates, unread flags, Undo and
  the highest ID survive. A simultaneous upgrade adds only IDs above the
  previous highest as unread. The full response must fit the normal limits.
- A failed refresh leaves the previous profile and records untouched.
  Successful translation changes in the same session do not repeat alerts.

## Validate a batch

When the API is present, check a batch you already have in memory.
`Validate(addonName, provider, releases, afterReleaseId)` checks the same
header, profile, formats and size limits as a normal import. It accepts a
header without `getReleases` and never runs the callback. It neither reads
nor changes the archive, registration, status or read flags.

```lua
local api = _G.AddonGazette
if api and api.features and api.features.validation then
    local header = {schemaVersion=1.1, currentReleaseId=1, currentVersion="1.0.0"}
    local batch = {{id=1, version="1.0.0", lines={"Added a zone filter."}}}
    local ok, code, issue, detail = api.Validate("MyAddon", header, batch)
    if not ok then print(code, issue.path, issue.code, detail or "") end
end
```

Omit the last argument for a first import. For an update, supply a positive
integer ID below the installed ID and pass the associated incremental
batch. The result is `true` or `false, code, issue, detail`. The last value
is optional. For comparisons with a previously published file, callback
execution and loading order, use the [CLI](VALIDATION.md).

## Diagnostics

In game, run `/gazette check MyAddon` with the exact addon folder name.
It reads the live account even in the demo, without importing or opening a
window. A TOC marker alone can produce a catalog card and an unknown status.

Call `GetStatus` after Gazette has loaded. It returns a fresh table and
does not run the fetch callback. It is also useful after a queued
registration. Here is a Lua snippet to put in the provider addon when
testing, for example in a login handler.

```lua
local addonName = ...
local api = _G.AddonGazette
if api and api.features and api.features.diagnostics then
    local status = api.GetStatus(addonName)
    print(addonName, status.state, status.error or "", status.detail or "")
end
```

| Field | Values |
| --- | --- |
| `state` | `unknown` (no registration or archive), `archived` (saved notes only), `loading` (inside a synchronous fetch), `ready` or `error` |
| `current` | Installed release ID for this session, when known |
| `highest` | Highest archived ID, when present. May exceed `current` on a downgrade. |
| `error` | Registration error code when the provider is in the error state |
| `currentVersion`, `archivedVersion` | Reported version and stored version at the installed ID, when known |
| `lastAction`, `importedCount` | Last import decision (`imported`, `recovered`, `refreshed`, `cached`, `error`) and number of newly imported or recovered records. A profile-only update keeps the preceding import decision. |
| `currentLocale`, `archivedLocale` | Profile language supplied this session and actual archived language of the installed release, when known |
| `refreshedCount` | Count of retained records refreshed, separate from `importedCount` even during an upgrade |
| `warning` | `id_version_mismatch` when the version label changed on an archived ID |
| `lastError`, `lastIssue` | Most recent registration failure, including a rejected replacement of a ready provider. Cleared on success. |
| `issue` | Optional detached table with `code`, `path` and, where available, `releaseId`, `allowed`, `limit`, `actual` (bytes or first out-of-range index). For example `unknown_change_type` at `releases[2].changes[1].type`. |
| `detail` | Optional hint for `invalid_batch`. Examples include `batch`, `release[2]`, `changes[1]`, `blocks[3]`, `lines[4]`, `markdown`, `size` and `currentVersion`. Indices are one-based positions in the corresponding array. |

`AddonGazette.GetQueueStatus()` returns a fresh table with counts
`registered` and `failed` and a boolean `overflow` for the startup queue.
Direct registrations do not contribute to these totals.

A failed attempt to replace an already ready provider leaves that provider
ready. Check the return values of `Register` for the outcome of an individual
attempt. An invalid technical name is never tracked. Diagnostics contain
no callback references, provider exceptions or player preferences.

## Errors

The receiver validates a batch before updating saved data. Use the returned
code to diagnose direct registrations. A queued provider can be tested through
its catalog status after Gazette loads.

| Code | Meaning and recovery |
| --- | --- |
| `invalid_provider` | Check the technical name, provider table, release ID, current version, and callback type. |
| `unsupported_schema` | Use schema version `1.1` with an API v1.1 receiver. |
| `invalid_profile` | Check optional field types, lengths, category keys, and asset paths. |
| `busy` | Registration ran during a fetch. Keep fetch callbacks free of nested registration calls. |
| `archive_reset` | The player erased Gazette data. Registration pauses without calling the provider. Wait for normal addon startup after a reload or login. |
| `already_registered` | The addon already registered successfully this session with a different installed ID. Reload the UI to register the new ID. A repeat registration with the same ID can update the profile. |
| `provider_error` | The callback raised a Lua error. Fix the callback and retry. |
| `invalid_batch` | Check array shape, duplicate IDs, range, installed record and version match, content format, and limits. |

Keep the callback local, quick, and free of side effects. Gazette catches
callback errors and bounds accepted data. Addons share a Lua runtime, so
registration does not authenticate the calling addon or limit its execution
time. Gazette loads approved relative asset paths from the registered addon's
folder and uses no network or addon messages to fetch patch notes.

## Publishing from an existing changelog

For Markdown, run the [generator](GENERATION.md) on your package directory.
The [GitHub Action](../action.yml) defaults to `validate`. Set `mode: generate`
to build a provider or `mode: preview` to inspect it without writing the file.
Use [`mode: lint`](GENERATION.md#check-the-format) to check the source style and
[`mode: release-notes`](GENERATION.md#generate-github-release-notes) to extract
the selected tag's Markdown. A separate `verify-zip` step checks the final package.
Studio and [`gazette export`](GENERATION.md#export-markdown) can also produce Markdown.
For a trusted standalone provider, [`mode: migrate`](GENERATION.md#migrate-a-provider)
exports its published records and IDs into a new project directory.
The [regional alias settings](GENERATION.md#regional-aliases) let several
clients share the same content language and history.

```sh
gazette preview --tag v1.10.0 --toc dist/MyAddon/MyAddon.toc
gazette generate --tag v1.10.0 --toc dist/MyAddon/MyAddon.toc
```

The generated adapter sets `currentReleaseId` from the highest bundled ID.
The default numeric strategy maps `1.10.0` to `1010000`. Use a
[persistent sequence](GENERATION.md#choose-a-release-id-strategy) for
custom versions and existing counters. [Translations](GENERATION.md#translations-and-history)
share IDs and switch content at load time. The generator and its state
stay outside the runtime addon.

If you already generate localized Lua notes from a changelog, map each
version to a stable integer ID and emit one Gazette record for each
historical release you ship. Preserve headings and bullets in `markdown`
and generate the `lines` fallback from the same text. Next! uses this
approach with its existing localized changelog data. Pick the locale before
registration so the callback can return records directly.

## Testing

[Local validator](VALIDATION.md) · [GitHub Action](VALIDATION.md#github-action)
· [Five downloadable projects](../examples/README.md)

To check the receiver with only Gazette installed, run `/gazette check AddonGazette`.
Its [built-in provider](../AddonGazette/GazetteProvider.lua) registers through
`AddonGazette.Register` after startup has drained the queue. Look for `ready`
and a single **Addon Gazette** card under **Utilities**. For a separate addon,
use the [standalone starter](../examples/Basic/GazetteProvider.lua) to support
both load orders.

Run `gazette validate GazetteProvider.lua --toc MyAddon.toc` from your
addon directory after [setup](VALIDATION.md#local-check). For the in-game
check, use your actual folder name with `/gazette check MyAddon`.

- Open the catalog after the first import and verify the title, category,
  logo, tooltip, author, locale and paged version history.
- Search for a phrase from the notes, open the matching release, and subscribe
  to check Daily News. Mark it read and reload to confirm the read state.
- Test an upgrade with a higher installed ID. The callback should receive the
  previous highest ID. Reload again with no ID change to confirm it is skipped.
- For localized providers, change the requested language and check the
  archived language, search results and unread state. Reload once more to
  verify the cache, including when a translation falls back to English.
- On a disposable archive, downgrade to a missing ID and verify
  `GetStatus(addonName).highest` stays unchanged. Check that the installed
  version appears as read and the next upgrade uses the original anchor.
- Test both load orders if your addon can load on demand. The same provider
  data should arrive through direct registration and the startup queue.
- Filter by **Fixed**, open a result and use **Back** to check the search
  position. Try an invalid change type and inspect `GetStatus` before retrying.
- You can use `/gazette demo` to inspect all four content formats with sample
  data. Use `/gazette` to return to your own provider.

From this repository, run the Lua 5.1 integration tests through Python and
Lupa.

```sh
python -m pip install -r tests/ci-requirements.txt
python -m unittest discover -s tests
```

To also run the Next! provider integration test, set
`GAZETTE_NEXT_ADDON_DIR` to the directory containing Next!'s
`PatchNotesData.lua` and `GazetteProvider.lua`. Include Next!'s `Locale.lua`
for versions with the `LanguageCode` helper (1.9.4 and later).
