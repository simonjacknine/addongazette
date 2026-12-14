-- Provider API v1.1 follows Keep a Changelog 1.1.0 for structured changes.
-- https://keepachangelog.com/en/1.1.0/
-- Gazette owns the receiver. Register directly once it has drained the public queue.
local addonName, NS = ...

function NS.RegisterGazette()
    local german = GetLocale() == "deDE"
    local function change(kind, english, deutsch)
        return {type=kind, text=german and deutsch or english}
    end

    -- Add new releases first. Keep published IDs and translations together.
    local releases = {
        {
            id=1002000, version="1.2.0", date="2026-12-14",
            headline=german and "Ein Paket für fünf WoW-Clients" or "One package for five WoW clients",
            changes={
                change("added",
                    "Install the same ZIP on Retail, Classic Era (including Hardcore), Burning Crusade Classic Anniversary, Mists of Pandaria Classic and WoW Forever.",
                    "Dasselbe ZIP funktioniert für Retail, Classic Era (inklusive Hardcore), Burning Crusade Classic Anniversary, Mists of Pandaria Classic und WoW Forever."),
                change("changed",
                    "The minimap book, catalog and Daily News adapt to the controls available in your client.",
                    "Das Minimap-Buch, der Katalog und die Tagesmeldungen passen sich den verfügbaren Bedienelementen deines Clients an."),
                change("changed",
                    "Your archive and subscriptions stay local to each client. Participating addons may support different clients.",
                    "Archiv und Abos bleiben je Client getrennt. Welche Clients ein teilnehmendes Addon unterstützt, hängt vom jeweiligen Addon ab."),
            },
        },
        {
            id=1001001, version="1.1.1", date="2026-12-14",
            headline=german and "Änderungen gezielter finden" or "Find the changes you need",
            changes={
                change("added",
                    "Filter updates by Added, Changed, Deprecated, Removed, Fixed or Security.",
                    "Filtere Updates nach Hinzugefügt, Geändert, Veraltet, Entfernt, Behoben oder Sicherheit."),
                change("added",
                    "Withdrawn releases stay visible in history with a warning.",
                    "Zurückgezogene Versionen bleiben mit einem Warnhinweis im Archiv sichtbar."),
                change("changed",
                    "Provider Studio now imports and exports Keep a Changelog files.",
                    "Das Provider Studio liest und schreibt jetzt Dateien im Format Keep a Changelog."),
            },
        },
        {
            id=1001000, version="1.1.0", date="2026-12-14",
            headline=german and "Alle Updates eines Addons an einem Ort" or "All your updates grouped by addon",
            changes={
                change("added",
                    "Daily News now groups unread updates by addon in one scrolling list. Open an addon to read its latest update and expand earlier versions right there.",
                    "Die Tagesmeldungen gruppieren alle ungelesenen Updates nach Addon. Öffne ein Addon, um das neueste Update zu lesen und frühere Versionen direkt darunter aufzuklappen."),
                change("changed",
                    "Automatic opens fewer groups when you have more to catch up on. You can also choose which updates start expanded in Settings.",
                    "Automatisch öffnet bei vielen ungelesenen Updates weniger Gruppen. In den Einstellungen kannst du auch eine feste Startansicht wählen."),
                change("changed",
                    "Mark one update, one addon or the entire list as read. Gazette asks before marking the entire list. Undo restores the last selection.",
                    "Markiere einzelne Updates, ein Addon oder die gesamte Liste als gelesen. Gazette fragt bei der gesamten Liste nach. Mit Rückgängig stellst du die letzte Auswahl wieder her."),
                change("changed",
                    "Long lists load as you scroll. Return from version history to pick up where you left off.",
                    "Lange Listen laden beim Scrollen nach. Aus dem Versionsverlauf kehrst du an deine Lesestelle zurück."),
            },
        },
        {
            id=1000000, version="1.0.0", date="2026-12-13",
            headline=german and "Deine Addon-Updates im Spiel" or "Your addon updates in game",
            changes={
                change("added",
                    "Use the star in the Addon Catalog to follow an addon, including Addon Gazette itself.",
                    "Mit dem Stern im Addon-Katalog abonnierst du ein Addon, auch Addon Gazette selbst."),
                change("added",
                    "Daily News collects unread updates from your subscriptions. Mark them as read individually or together and undo the last confirmation.",
                    "Die Tagesmeldungen zeigen ungelesene Updates deiner Abos. Markiere sie einzeln oder gemeinsam als gelesen und mache die letzte Bestätigung bei Bedarf rückgängig."),
                change("changed",
                    "Search highlights matches in your account-wide archive. Filter by addon, category, change type or unread status.",
                    "Die Suche hebt Treffer im accountweiten Archiv hervor. Filtere nach Addon, Kategorie, Art der Änderung oder Lesestatus."),
                change("added",
                    "Adjust text size, window scale and notifications in Settings. You can mute alerts for individual addons.",
                    "Passe Schriftgröße, Fenstergröße und Benachrichtigungen in den Einstellungen an. Du kannst Hinweise für einzelne Addons stummschalten."),
                change("fixed",
                    "Leaving the demo now resets the search filters and their labels.",
                    "Beim Verlassen der Demo werden die Suchfilter und ihre Beschriftungen zurückgesetzt."),
                change("important",
                    "Archive cleanup keeps unread updates, the installed release and the latest 20 versions per addon.",
                    "Die Archivbereinigung behält ungelesene Updates, die installierte Version und die neuesten 20 Versionen pro Addon."),
            },
        },
    }

    return AddonGazette.Register(addonName, {
        schemaVersion=1.1,
        profile={
            title="Addon Gazette", author="SimonJackNine", category="utility", logo="Media/AddonGazette.tga",
            locale=german and "deDE" or "enUS", refreshLocale=true,
            description=german and "Lies und durchsuche die Patchnotes deiner Addons direkt im Spiel."
                or "Read and search your addons' patch notes in game.",
        },
        currentReleaseId=releases[1].id,
        currentVersion=releases[1].version,
        getReleases=function(after)
            if not after then return releases end
            local updates = {}
            for _, release in ipairs(releases) do
                if release.id > after then updates[#updates+1] = release end
            end
            return updates
        end,
    })
end
