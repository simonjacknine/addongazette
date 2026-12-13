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
            id=1000000, version="1.0.0",
            headline=german and "Deine Addon-Updates im Spiel" or "Your addon updates in game",
            changes={
                change("new",
                    "Use the star in the Addon Catalog to follow an addon, including Addon Gazette itself.",
                    "Mit dem Stern im Addon-Katalog abonnierst du ein Addon, auch Addon Gazette selbst."),
                change("new",
                    "Daily News collects unread updates from your subscriptions. Mark them as read individually or together and undo the last confirmation.",
                    "Die Tagesmeldungen zeigen ungelesene Updates deiner Abos. Markiere sie einzeln oder gemeinsam als gelesen und mache die letzte Bestätigung bei Bedarf rückgängig."),
                change("improved",
                    "Search highlights matches in your account-wide archive. Filter by addon, category, change type or unread status.",
                    "Die Suche hebt Treffer im accountweiten Archiv hervor. Filtere nach Addon, Kategorie, Art der Änderung oder Lesestatus."),
                change("new",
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
        schemaVersion=1,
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
