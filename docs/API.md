# Addon Gazette provider API v1

Publish patch notes with the addon you already ship. Gazette reads them locally
on WoW Forever and gives players a searchable archive and an opt-in news feed.

## Quickstart

For a reusable example with release history and a catalog profile, start
with the [provider template](PROVIDER_TEMPLATE.md).

1. Create `GazetteProvider.lua` in your addon folder and copy the example below.
2. Add `GazetteProvider.lua` to your TOC after any files it uses. Optionally add
   `## X-AddonGazette: 1` to show your addon in the catalog before it loads.
3. Reload WoW Forever, open `/gazette`, and select your addon under **All**.
   Subscribe in the addon detail view to see the newest note in **Daily News**.

```lua
local addonName = ...

local release = {
    id = 1,
    version = "1.0.0",
    headline = "Quest filters",
    markdown = [[
### Added
- **Quest filters** can now be saved.
- The search includes quest givers.
    ]],
    lines = {
        "Added",
        "Quest filters can now be saved.",
        "The search includes quest givers.",
    },
}

local provider = {
    schemaVersion = 1,
    currentReleaseId = release.id,
    currentVersion = release.version,
    getReleases = function(afterReleaseId)
        if afterReleaseId == nil or release.id > afterReleaseId then
            return { release }
        end
        return {}
    end,
}

local receiver = _G.AddonGazette
if type(receiver) == "table" and receiver.apiVersion == 1
    and type(receiver.Register) == "function" then
    receiver.Register(addonName, provider)
else
    local pending = _G.AddonGazettePendingV1
    if type(pending) ~= "table" then
        pending = {}
        _G.AddonGazettePendingV1 = pending
    end
    pending[#pending + 1] = { addonName, provider }
end
```

This example works in either load order and includes a plain-text fallback.
When you ship a second release, keep the first record and give the new one
a higher ID. See [the two-release example](#the-fetch-callback).

[Registration](#registration) · [Release IDs and archive behavior](#release-ids-and-archive-behavior) · [Content formats](#content-formats) · [Addon profile](#addon-profile) · [Errors](#errors) · [Testing](#testing)

## Registration

Use the technical addon folder name that WoW passes as the first file argument
(`local addonName = ...`). Use the same spelling and case on every load. The
receiver accepts names up to 128 bytes using letters, digits, underscore, and
hyphen.

```lua
local ok, code = AddonGazette.Register(addonName, provider)
```

Call `Register` with a dot. It returns `true` on success or `false, code`
on failure. Registration and any requested fetch are synchronous. Load the
provider after its local data is available. Load-on-demand addons can register
when their own files load.

| Provider field | Type | Contract |
| --- | --- | --- |
| `schemaVersion` | integer | Required. Use `1`. |
| `currentReleaseId` | integer | Required. Installed release ID, from 1 to 2,147,483,647. |
| `currentVersion` | string | Required. Visible version, up to 80 bytes. When Gazette fetches a batch, the record whose `id` equals `currentReleaseId` must have exactly this `version` string. |
| `getReleases` | function | Required. Returns a dense array of available releases. |
| `profile` | table | Optional. Catalog name, category, description, and logo. |

If Gazette loads first, use the receiver when available. If your addon loads
first, append the pair `{ addonName, provider }` to
`_G.AddonGazettePendingV1` as shown in the quickstart. Gazette consumes the
first 256 consecutive queue entries when it initializes. Queue entries have
no immediate return value. An optional TOC marker advertises participation
without installing a dependency or loading any addon.

The receiver exposes `apiVersion = 1` and these capability flags. Use a nil
check on `features` when checking support in an older receiver.

| Flag | First supported build | Capability |
| --- | --- | --- |
| `features.styledBlocks` | 0.1.2 | Formatted blocks |
| `features.markdown` | 0.1.3 | Markdown subset |
| `features.addonProfiles` | 0.1.4 | Catalog profile and logo |

You can ship Markdown or blocks together with `lines` to cover older receivers
in both load orders. This also works when the receiver is unavailable at the
time you build the provider table.

## Release IDs and archive behavior

Use one increasing ID sequence per technical addon name on WoW Forever. IDs
can have gaps and must remain stable across updates, translations, and
downgrades. A version like `"2.1.0-beta2"` is display text. Gazette uses the
numeric ID to compare releases. Assign a new ID when you want players who
already imported a preview or release to receive revised notes.

### The fetch callback

For an update to version 1.1.0, replace the quickstart's release and provider
tables with these. Keep the same registration code.

```lua
local bundledReleases = {
    { id = 1, version = "1.0.0", lines = { "Added quest filters." } },
    { id = 2, version = "1.1.0", lines = { "Added a zone filter." } },
}
local installed = bundledReleases[2]

local provider = {
    schemaVersion = 1,
    currentReleaseId = installed.id,
    currentVersion = installed.version,
    getReleases = function(afterReleaseId)
        local result = {}
        for _, release in ipairs(bundledReleases) do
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

Gazette requests a batch on first import or when the installed ID is higher
than its archive anchor. Every requested batch must include the record whose
`id` equals `currentReleaseId` exactly once, with a `version` string identical
to `currentVersion`, including case and any suffix. A missing record, a
version mismatch, an empty array, or a `nil` result yields `invalid_batch`.

When the saved anchor equals or exceeds the installed ID, Gazette skips the
callback. If you call the callback directly with such an anchor, for example
in a unit test, the example returns the empty array `{}`. Use an array for
every callback result so consumers can iterate it consistently.

| Player state | Gazette behavior |
| --- | --- |
| First successful import | Calls `getReleases(nil)` and archives the supplied history. Only the installed release becomes unread. |
| Installed ID exceeds the archive anchor | Calls `getReleases(anchor)`. All newly imported records become unread. |
| Installed ID is at or below the anchor | Skips the callback. On a downgrade, newer records stay in the archive and are omitted from Daily News until eligible again. |
| Callback throws or returns invalid data | Keeps the previous archive and anchor. The catalog offers a retry for a failed import. |
| Addon is absent or has not registered this session | Stored history stays available for browsing and search. Daily News uses successfully registered addons. |

A successful import copies the release data into account-wide storage and
advances the anchor to the installed ID. If a release was skipped and is no
longer in the bundled history, Gazette can show it only if it was previously
archived. Subscriptions and read status are account-wide and controlled in Gazette.
A paused subscription still has searchable patch notes.

## Content formats

A release is a plain Lua table with these fields.

| Release field | Contract |
| --- | --- |
| `id` | Required. Positive integer up to 2,147,483,647. |
| `version` | Required. Display string up to 80 bytes. |
| `headline` | Optional. Short title up to 240 bytes. |
| `date` | Optional. Display string up to 48 bytes. ISO dates such as `2026-11-29` work well. |
| `lines`, `markdown`, `blocks` | Include at least one. The current receiver chooses `blocks` first, then `markdown`, then `lines`. |

Use UTF-8 text. Array containers are dense, one-based Lua tables without
metatables. A selected format must be valid even when a fallback is present.
Gazette treats provider-supplied WoW markup as literal text.

### Plain text

Use `lines = { "First note", "Second note" }` for plain text or as a fallback
for older Gazette receivers. Each element starts a new logical line. Long
lines wrap to fit the view. Every element must be a nonempty string up to
2,048 bytes. A newline (`\n`) or other control character inside an element
makes the selected batch invalid. Use separate array elements for line
breaks, or use Markdown when you want paragraphs separated by blank lines.

### Markdown

Use a Lua long string for existing changelog text. Gazette renders a
documented subset of Markdown.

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
| Lines, blocks, or parsed Markdown elements per release | 192 |
| One line, block, or parsed Markdown element | 2,048 bytes |
| Total selected content per fetch | 512 KiB |

The batch budget counts input Markdown bytes, or the text bytes in your
selected `blocks` or `lines`. Keep bundled history within these limits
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
}
```

| Profile field | Contract |
| --- | --- |
| `title` | Optional display name up to 96 bytes. Falls back to the TOC title, then to the technical addon name. |
| `category` | Optional. Use `"quests"`, `"combat"`, `"interface"`, `"utility"`, or `"other"`. Omission uses Other. |
| `description` | Optional tooltip text up to 240 bytes. Use one line of plain text. |
| `logo` | Optional positive WoW FileDataID or relative `.tga`/`.blp` asset path up to 160 bytes. Bundle the asset in your addon and use forward slashes without a leading slash, as in `Media/GazetteLogo.tga`. |

Gazette displays logos at 44 × 44 UI units in the catalog and the news feed.
A square 64 × 64 source image is suitable. A missing or unloadable logo falls
back to the Gazette book. The catalog's **All** and **Subscribed** tabs are
player filters. Assign an actual category key to your provider.

Gazette saves the supplied profile on successful registration. After that,
a valid registration for the same addon name and release ID in the same
session returns `true` without fetching notes again. You can use it to
update the title and description for a new locale. Archived patch notes
retain the text imported earlier.

A valid registration for the same addon name with a different release ID
in that session returns `already_registered`. Reload the UI to register the
newly installed ID. Supplying a profile replaces its fields as a whole.
Omit `profile` to retain the stored profile.

## Errors

The receiver validates a batch before updating saved data. Use the returned
code to diagnose direct registrations. A queued provider can be tested through
its catalog status after Gazette loads.

| Code | Meaning and recovery |
| --- | --- |
| `invalid_provider` | Check the technical name, provider table, release ID, current version, and callback type. |
| `unsupported_schema` | Use schema version `1` with an API v1 receiver. |
| `invalid_profile` | Check optional field types, lengths, category keys, and asset paths. |
| `busy` | Registration ran during a fetch. Keep fetch callbacks free of nested registration calls. |
| `already_registered` | The addon already registered successfully this session with a different installed ID. Reload the UI to register the new ID. A repeat registration with the same ID can update the profile. |
| `provider_error` | The callback raised a Lua error. Fix the callback and retry. |
| `invalid_batch` | Check array shape, duplicate IDs, range, installed record and version match, content format, and limits. |

Keep the callback local, quick, and free of side effects. Gazette catches
callback errors and bounds accepted data. Addons share a Lua runtime, so
registration does not authenticate the calling addon or limit its execution
time. Gazette loads approved relative asset paths from the registered addon's
folder and uses no network or addon messages to fetch patch notes.

## Publishing from an existing changelog

If you already generate localized Lua notes from a changelog, map each
version to a stable integer ID and emit one Gazette record for each
historical release you ship. Preserve headings and bullets in `markdown`
and generate the `lines` fallback from the same text. Next! uses this
approach with its existing localized changelog data. Pick the locale before
registration so the callback can return records directly.

## Testing

- Open the catalog after the first import and verify the title, category,
  logo, tooltip, and complete archived history.
- Search for a phrase from the notes, open the matching release, and subscribe
  to check Daily News. Mark it read and reload to confirm the read state.
- Test an upgrade with a higher installed ID. The callback should receive the
  previous highest ID. Reload again with no ID change to confirm it is skipped.
- Test both load orders if your addon can load on demand. The same provider
  data should arrive through direct registration and the startup queue.
- You can use `/gazette demo` to inspect all three content formats with sample
  data. Use `/gazette` to return to your own provider.

From this repository, run the Lua 5.1 integration tests through Python and
Lupa.

```sh
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests
```

To also run the Next! provider integration test, set
`GAZETTE_NEXT_ADDON_DIR` to the directory containing Next!'s
`PatchNotesData.lua` and `GazetteProvider.lua`.
