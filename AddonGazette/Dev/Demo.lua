-- Sample providers pass through the same validation as live providers. The
-- archive supplies an in-memory receiver and subscription table.
local _, NS = ...

local catalog = {
    { "quests", "Quest Atlas", "Zeigt offene Quests nach Zone.", 134269, "Filter für die aktuelle Zone" },
    { "quests", "Route Scout", "Hilft beim Planen von Levelrouten.", 133733, "Neue Wegpunkte für Tanaris" },
    { "quests", "Lore Ledger", "Sammelt Questdialoge im lokalen Archiv.", 133734, "Kapitel nach Gebiet sortieren" },
    { "quests", "Bounty Board", "Gruppiert seltene Ziele und Kopfgelder.", 133735, "Kopfgeldziele schneller finden" },
    { "combat", "Duel Notes", "Hält Trainings- und Duellnotizen fest.", 135274, "Duellübersicht gestrafft" },
    { "combat", "Shield Rhythm", "Zeigt defensive Abklingzeiten.", 133736, "Anzeige für zwei Aufladungen" },
    { "combat", "Threat Watch", "Hebt Ziele mit wechselnder Bedrohung hervor.", 133737, "Status für wechselnde Ziele" },
    { "combat", "Arena Journal", "Ordnet die lokale Arena-Chronik.", 133738, "Suchfeld für Begegnungen" },
    { "interface", "Frame Canvas", "Verwaltet das Layout der eigenen Fenster.", 134063, "Raster für kleinere Fenster" },
    { "interface", "Clear Tooltips", "Bietet kompakte Zusatzinfos im Tooltip.", 133739, "Weniger Zeilen im Tooltip" },
    { "interface", "Bag Labels", "Ergänzt Beschriftungen für Taschen.", 133740, "Kurzlabels für Materialtaschen" },
    { "interface", "Chat Folio", "Ordnet lokale Chatnotizen nach Kanal.", 133741, "Kanäle farblich unterscheiden" },
    { "utility", "Craft Ledger", "Fasst persönliche Handwerksaufträge zusammen.", 134520, "Rezeptnotizen in der Übersicht" },
    { "utility", "Vendor List", "Verwaltet eine Einkaufsliste für Händler.", 133742, "Mengen direkt an der Liste ändern" },
    { "utility", "Travel Pins", "Merkt häufig genutzte Reiseziele.", 133743, "Favoriten nach Kontinent filtern" },
    { "utility", "Mail Sorter", "Gruppiert eingegangene Post nach Absender.", 133744, "Gruppierung bei großen Postfächern" },
    { "other", "Pet Almanac", "Listet gesammelte Begleiter und Fundorte.", 133745, "Fundorte als eigene Rubrik" },
    { "other", "Festival Log", "Sammelt Hinweise zu Feiertagen.", 133746, "Mehr Platz für Terminhinweise" },
    { "other", "Tavern Tales", "Zeigt kurze Geschichten aus Azeroth.", 133747, "Neuer Eintrag für den Gasthof" },
    { "other", "Fishing Journal", "Führt ein lokales Tagebuch über Fänge.", 354435, "Fangorte im Archiv durchsuchen" },
}

local function releasesFor(entry, index)
    local change = entry[5]
    local recent = { id = 3, version = "1.2.0", date = "2026-11-29", headline = change }
    local styled = {
        { text = change, align = "center", size = 20, font = "quest", color = "#FFD100", underline = true },
        { text = "Die Änderungen sind in dieser Ausgabe vollständig nachlesbar.", font = "game" },
        { text = "Hinweis zur Vorschau", align = "right", size = 12, font = "chat", color = "#A6D9FF" },
    }
    local markdown = table.concat({
        "### Neu", "- **" .. change .. "**",
        "- Details lassen sich im Archiv nachschlagen.", "",
        "### Behoben", "Die Ansicht bleibt beim Wechsel der Kategorie stabil.", "",
        "Hinweis zur **Vorschau**.",
    }, "\n")
    if index % 3 == 0 then
        recent.lines = { change, "Hinweis zur Vorschau" }
    elseif index % 3 == 1 then
        recent.markdown = markdown
    else
        recent.blocks = styled
    end

    return {
        { id = 1, version = "1.0.0", date = "2026-11-10", lines = { "Erste Version von " .. entry[2] .. "." } },
        { id = 2, version = "1.1.0", date = "2026-11-20",
            markdown = "### Änderungen\n- Die **Übersicht** lädt schneller.\n- Einstellungsnamen wurden vereinheitlicht." },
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
            profile = { category = entry[1], title = entry[2], description = entry[3], logo = entry[4] },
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