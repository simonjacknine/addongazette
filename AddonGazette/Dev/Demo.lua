-- Sample providers pass through the same validation as live providers. The
-- archive supplies an in-memory receiver and subscription table.
local _, NS = ...
local L = NS.L

local catalog = {
    { "quests", "Quest Atlas", L("Shows unfinished quests by zone."), 134269, L("Filter by current zone") },
    { "quests", "Route Scout", L("Helps you plan leveling routes."), 133733, L("New waypoints in Tanaris") },
    { "quests", "Lore Ledger", L("Archives quest dialogue locally."), 133734, L("Sort chapters by area") },
    { "quests", "Bounty Board", L("Groups rare encounters and bounties."), 133735, L("Find bounty targets faster") },
    { "combat", "Duel Notes", L("Keeps practice and duel notes."), 135274, L("A shorter duel summary") },
    { "combat", "Shield Rhythm", L("Tracks defensive cooldowns."), 133736, L("Display both charges") },
    { "combat", "Threat Watch", L("Highlights targets with changing threat."), 133737, L("Status for changing targets") },
    { "combat", "Arena Journal", L("Organizes your arena history."), 133738, L("Find encounters by name") },
    { "interface", "Frame Canvas", L("Manages the layout of your frames."), 134063, L("Grid for smaller windows") },
    { "interface", "Clear Tooltips", L("Shows compact tooltip details."), 133739, L("Shorter tooltips") },
    { "interface", "Bag Labels", L("Adds labels to bags."), 133740, L("Short labels for reagent bags") },
    { "interface", "Chat Folio", L("Organizes chat notes by channel."), 133741, L("Color-code channels") },
    { "utility", "Craft Ledger", L("Summarizes your crafting orders."), 134520, L("Recipe notes in the overview") },
    { "utility", "Vendor List", L("Manages a shopping list for vendors."), 133742, L("Adjust quantities directly in the list") },
    { "utility", "Travel Pins", L("Saves frequent destinations."), 133743, L("Filter favorites by continent") },
    { "utility", "Mail Sorter", L("Groups mail by sender."), 133744, L("Group mail in large inboxes") },
    { "other", "Pet Almanac", L("Lists collected companions and their locations."), 133745, L("Location section for each pet") },
    { "other", "Festival Log", L("Collects information about holidays."), 133746, L("More room for event dates") },
    { "other", "Tavern Tales", L("Shows short stories from Azeroth."), 133747, L("A new tale at the inn") },
    { "other", "Fishing Journal", L("Keeps a local fishing diary."), 354435, L("Search fishing spots in the archive") },
}

local function releasesFor(entry, index)
    local change = entry[5]
    local recent = { id = 3, version = "1.2.0", date = "2026-11-29", headline = change }
    local styled = {
        { text = change, align = "center", size = 20, font = "quest", color = "#FFD100", underline = true },
        { text = L("All changes are included in this edition."), font = "game" },
        { text = L("Preview note"), align = "right", size = 12, font = "chat", color = "#A6D9FF" },
    }
    local markdown = table.concat({
        "### " .. L("New"), "- **" .. change .. "**",
        "- " .. L("Look up the details in the archive."), "",
        "### " .. L("Fixed"), L("Switching categories keeps the view stable."), "",
        L("A note on the **preview**."),
    }, "\n")
    if index % 4 == 1 then
        recent.changes = {
            {type="new", text=change},
            {type="improved", text=L("Look up the details in the archive.")},
            {type="fixed", text=L("Switching categories keeps the view stable.")},
            {type="important", text=L("Preview note")},
        }
        recent.lines = {change}
    elseif index % 3 == 0 then
        recent.lines = { change, L("Preview note") }
    elseif index % 3 == 1 then
        recent.markdown = markdown
    else
        recent.blocks = styled
    end

    return {
        { id = 1, version = "1.0.0", date = "2026-11-10", lines = { L("First release of %s.", entry[2]) } },
        { id = 2, version = "1.1.0", date = "2026-11-20",
            markdown = L("### Changes\n- The **overview** loads faster.\n- Settings now have consistent names.") },
        recent,
    }
end

function NS.PopulateDemo(register, subscriptions)
    for index, entry in ipairs(catalog) do
        local name = ("GazetteDemo%02d"):format(index)
        local releases = releasesFor(entry, index)
        register(name, {
            schemaVersion = 1,
            currentReleaseId = 3,
            currentVersion = "1.2.0",
            profile = { category = entry[1], title = entry[2], description = entry[3], logo = entry[4],
                author = "Gazette Demo", locale = GetLocale() == "deDE" and "deDE" or "enUS" },
            getReleases = function(after)
                local result = {}
                for _, release in ipairs(releases) do
                    if not after or release.id > after then result[#result + 1] = release end
                end
                return result
            end,
        })
        if index % 4 ~= 0 then subscriptions[name] = true end
    end
end
