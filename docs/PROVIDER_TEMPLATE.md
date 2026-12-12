# Addon Gazette provider template

Use this template to publish your addon's patch notes in Gazette on WoW
Forever. Your addon can load with or without Gazette installed.

## 1. Add the provider to your TOC

Create `GazetteProvider.lua` in your addon folder. Add the file to your existing
TOC after the Lua files it reads. Add the optional participation marker
alongside your other TOC metadata.

```text
## X-AddonGazette: 1

GazetteProvider.lua
```

## 2. Copy and customize the provider

Replace the example name, category, description, and release texts. Start with
one release if you have no history. The highest ID is the installed release. Exclude future drafts. Gazette uses the technical addon name passed by WoW.

```lua
local addonName = ...

local releases = {
    {
        id = 1,
        version = "1.0.0",
        lines = {
            "Added a searchable quest list.",
        },
    },
    {
        id = 2,
        version = "1.1.0",
        headline = "Quest filters",
        date = "2026-12-12",
        changes = {
            {type = "new", text = "Save your quest filters between sessions."},
            {type = "improved", text = "Filter quests by zone."},
            {type = "fixed", text = "The search keeps focus when the list updates."},
        },
        markdown = [=[
### Added
- Save your **quest filters** between sessions.
- Filter quests by zone.

### Fixed
- The search keeps focus when the list updates.
]=],
        lines = {
            "Added",
            "Save your quest filters between sessions.",
            "Filter quests by zone.",
            "Fixed",
            "The search keeps focus when the list updates.",
        },
    },
}

local installed = releases[1]
for _, release in ipairs(releases) do
    if release.id > installed.id then installed = release end
end
local provider = {
    schemaVersion = 1,
    currentReleaseId = installed.id,
    currentVersion = installed.version,
    profile = {
        title = "My Quest Addon",
        category = "quests",
        author = "My Team",
        locale = "enUS",
        description = "Find quests and save your preferred filters.",
        -- logo = "Media/GazetteLogo.tga",
    },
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

local receiver = _G.AddonGazette
if type(receiver) == "table" and receiver.apiVersion == 1
    and type(receiver.Register) == "function" then
    local ok, code = receiver.Register(addonName, provider)
    if not ok then
        print(addonName, "Gazette", code)
    end
else
    local pending = _G.AddonGazettePendingV1
    if type(pending) ~= "table" then
        pending = {}
        _G.AddonGazettePendingV1 = pending
    end
    pending[#pending + 1] = { addonName, provider }
end
```

- **Category.** Choose `quests`, `combat`, `interface`, `utility`, or `other`.
- **Logo.** To use your own, uncomment `logo` and ship a square TGA or BLP at
  that relative path. Gazette displays it at 48 × 48 UI units.
- **Language.** Set `locale` to the language you actually supply and change
  or remove the sample author name.
- **Formatting.** Gazette 1.0.0 uses [structured changes](API.md#structured-changes)
  first. Use `new`, `improved`, `fixed` or `important`. Omit `changes` to
  display rich blocks or Markdown. The example includes older-client fallbacks.
  Write headings, bullets and `**emphasis**` in `markdown`.
  Keep one string per line in `lines` as the plain-text fallback. Use
  [formatted blocks](API.md#formatted-blocks) for custom alignment or colors.
- **Next release.** Append a record with a higher integer ID and update its
  display version. Keep IDs stable across translations and rebuilds.
- **Downgrades.** Keep the installed version in every full response.
  Gazette can request `getReleases(nil)` to [recover missing installed notes](API.md#the-fetch-callback)
  after cleanup. The template already supports this.

## 3. Test in WoW Forever

- [ ] Run `/reload`, open `/gazette`, and find your addon in the catalog.
- [ ] Check the name, category, description tooltip, author, locale and logo.
- [ ] Filter the search by **Fixed** and verify your note appears. Check [diagnostics](API.md#diagnostics) if the import fails.
- [ ] Open the archive and search for a phrase from your patch notes.
- [ ] Subscribe and check that your latest release appears in **Daily News**.
- [ ] After appending a new release, reload and check that the existing history
  stays available and the new release appears in **Daily News**.

See the [API reference](API.md) for the full field contract, load ordering,
limits, and error codes.
