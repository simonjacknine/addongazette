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
            id=1005004, version="1.5.4", date="2026-12-30",
            headline=german and "Mit einem leeren Gazette-Archiv neu anfangen" or "Start fresh with an empty Gazette archive",
            changes={
                change("added",
                    "In Settings → AddOns → Addon Gazette → Archive, select Erase all Gazette data… and confirm outside combat and demo mode. This permanently clears notes, subscriptions, read status and settings for all characters on this account in this WoW client.",
                    "Unter Einstellungen → AddOns → Addon Gazette → Archiv kannst du „Alle Gazette-Daten löschen…“ wählen. Bestätige außerhalb von Kampf und Demo, um Patchnotes, Abos, Lesestatus und Einstellungen aller Charaktere dieses Kontos im aktuellen WoW-Client dauerhaft zu löschen."),
                change("added",
                    "After you erase your data, imports pause until your next login or /reload. Installed addons can then supply their patch notes again.",
                    "Nach dem Löschen pausiert der Import bis zum nächsten Login oder /reload. Installierte Addons können dann wieder Patchnotes liefern."),
                change("changed",
                    "The new illustrated newspaper takes you to the Great Forge. Choose Every time under Opening animation to see it whenever you open Gazette.",
                    "Die neue Zeitungsausgabe führt dich in die Große Schmiede. Wähle unter „Öffnungsanimation“ die Option „Jedes Mal“, um sie bei jedem Öffnen von Gazette zu sehen."),
                change("changed",
                    "Provider Studio and the directory now ask before saving your theme. Use Clear saved theme to remove a previous choice. Both pages link to privacy information and private contact instructions.",
                    "Provider Studio und das Verzeichnis speichern dein Farbschema nur auf Wunsch. Mit „Clear saved theme“ löschst du eine frühere Auswahl. Auf beiden Seiten findest du Hinweise zum Datenschutz und zur vertraulichen Kontaktaufnahme."),
                change("changed",
                    "Addon authors using GitHub release drafts can still preview them without exposing the notes. To generate a draft provider, build locally or in a private repository. Rebuild after publication to save the final release ID.",
                    "Als Addon-Autor kannst du GitHub-Entwürfe weiterhin prüfen, ohne die Patchnotes offenzulegen. Erstelle den Provider für einen Entwurf lokal oder in einem privaten Repository. Erstelle ihn nach der Veröffentlichung erneut, um die endgültige Release-ID zu speichern."),
            },
        },
        {
            id=1005003, version="1.5.3", date="2026-12-29",
            headline=german and "Erst lesen, dann abonnieren" or "Preview updates before you subscribe",
            changes={
                change("added",
                    "When you first open Daily News, you can preview updates from up to three of your addons and choose which ones to follow.",
                    "Beim ersten Öffnen der Tagesmeldungen siehst du eine Vorschau der Updates von bis zu drei deiner Addons und kannst auswählen, welche du abonnieren möchtest."),
                change("changed",
                    "Browse long addon lists and version histories as you scroll. Turning a page of search results now reuses your last search.",
                    "Lange Addon-Listen und Versionsverläufe laden beim Scrollen weitere Einträge nach. Beim Blättern bleiben deine Suchergebnisse erhalten."),
                change("changed",
                    "Search ignores case for more accented letters and for Greek and Cyrillic text. In German, searching for “Neu” also finds changes labeled “Hinzugefügt”.",
                    "Die Suche nach „Neu“ findet auch „Hinzugefügt“. Bei weiteren Buchstaben mit Akzenten sowie bei griechischem und kyrillischem Text spielt die Groß- und Kleinschreibung keine Rolle mehr."),
                change("changed",
                    "When Daily News is empty, a faint illustration shows the dwarf hunter and his murloc companion leaving the campfire for their next adventure.",
                    "Wenn die Tagesmeldungen leer sind, siehst du im Hintergrund, wie der Zwergenjäger und sein Murloc das Lagerfeuer verlassen und ins nächste Abenteuer aufbrechen."),
                change("changed",
                    "Each Addon Gazette update brings a new illustrated newspaper, starting in the Barrens. Choose Every time in Settings to see it whenever you open Gazette.",
                    "Mit jedem Update von Addon Gazette erscheint eine neue illustrierte Zeitung. Los geht es im Brachland. Wähle in den Optionen „Jedes Mal“, um sie bei jedem Öffnen zu sehen."),
                change("fixed",
                    "Closing the demo with X or Escape now ends it. Your login and archive cleanup settings take effect again.",
                    "Mit X oder Escape beendest du jetzt die Demo. Deine Einstellungen für das Öffnen beim Login und die Archivbereinigung gelten dann wieder."),
                change("fixed",
                    "After you retry an import, withdrawn versions stay out of your unread updates.",
                    "Auch nach einem erneuten Import zählen zurückgezogene Versionen nicht mehr als ungelesen."),
            },
        },
        {
            id=1005002, version="1.5.2", date="2026-12-22",
            headline=german and "Versionen direkt in der Liste vergleichen" or "Compare versions without leaving the list",
            changes={
                change("changed",
                    "In Version overview, select an entry to expand its patch notes. You can keep several entries open and close each one separately.",
                    "Wähle in der Versionsübersicht einen Eintrag aus, um seine Patchnotes aufzuklappen. Du kannst mehrere Einträge offen lassen und einzeln schließen."),
                change("changed",
                    "You can preview up to two lines of each update. The text stays aligned when you expand it.",
                    "Die Vorschau zeigt bis zu zwei Zeilen und beginnt am selben linken Rand wie die aufgeklappten Patchnotes."),
                change("changed",
                    "In Daily News and the catalog, headings and line spacing now adjust to your text size.",
                    "In den Tagesmeldungen und im Katalog passen sich Überschriften und Zeilenabstände deiner Schriftgröße an."),
                change("changed",
                    "Consecutive changes of the same type share one label, such as “Fixed”.",
                    "Aufeinanderfolgende Änderungen desselben Typs stehen unter einer gemeinsamen Bezeichnung wie „Behoben“."),
                change("changed",
                    "If an addon omits the release date, “Imported on” tells you when Gazette received the patch notes.",
                    "Fehlt das Veröffentlichungsdatum, zeigt „Importiert am“, wann Gazette die Patchnotes übernommen hat."),
            },
        },
        {
            id=1005001, version="1.5.1", date="2026-12-21",
            headline=german and "Schriftgröße, Fenstergröße und Öffnungsanimation" or "Text size, window scale and opening animation",
            changes={
                change("added",
                    "Adjust text size and window scale in the title bar on any tab. Click a value to reset it to its default.",
                    "Schriftgröße und Fenstergröße lassen sich jetzt direkt in der Titelleiste anpassen. Ein Klick auf den jeweiligen Wert setzt ihn auf die Standardgröße zurück."),
                change("changed",
                    "You can now reduce patch note text to size 10.",
                    "Die Schriftgröße der Patch Notes kann jetzt bis auf 10 reduziert werden."),
                change("changed",
                    "The opening animation plays once after installation. Choose Never, At login or Every time in settings.",
                    "Die Öffnungsanimation erscheint standardmäßig nur einmal nach der Installation. In den Optionen kannst du zwischen „Nie“, „Bei Login“ und „Jedes Mal“ wählen."),
            },
        },
        {
            id=1005000, version="1.5.0", date="2026-12-20",
            headline=german and "Neue Öffnungsanimation und gespeicherte Ansicht" or "New opening animation and saved view",
            changes={
                change("added",
                    "Addon Gazette now has an opening animation. You can turn it off in the options.",
                    "Addon Gazette hat eine neue Öffnungsanimation. Du kannst sie in den Optionen deaktivieren."),
                change("changed",
                    "Daily News remembers your selected view and shows it at the top of the list.",
                    "Die Tagesmeldungen speichern deine bevorzugte Listenansicht und zeigen die aktive Auswahl an."),
                change("changed",
                    "You can filter the online addon directory by WoW version and download addons directly from their cards.",
                    "Im Online-Verzeichnis kannst du nach WoW-Version filtern und Addons direkt herunterladen."),
            },
        },
        {
            id=1004002, version="1.4.2", date="2026-12-17",
            headline=german and "Patchnotes mit eigenen Überschriften" or "Patch notes with custom headings",
            changes={
                change("changed",
                    "Addon authors can now mix plain notes and categories. Custom headings stay visible in the original order.",
                    "Addon-Autoren können jetzt freie Notizen und Kategorien kombinieren. Eigene Überschriften bleiben in der ursprünglichen Reihenfolge sichtbar."),
                change("changed",
                    "Keep a Changelog is optional in Provider Studio, the command line and GitHub Actions. Your saved notes and settings stay the same.",
                    "Keep a Changelog ist im Provider Studio, auf der Kommandozeile und in GitHub Actions optional. Deine gespeicherten Patchnotes und Einstellungen bleiben erhalten."),
            },
        },
        {
            id=1004001, version="1.4.1", date="2026-12-17",
            headline=german and "Gazette im Kampf und mit Gamepad" or "Gazette in combat and with a gamepad",
            changes={
                change("fixed",
                    "In WoW Forever, opening Gazette leaves the tab spacing in Talents and the Spellbook unchanged.",
                    "In WoW Forever bleiben die Abstände der Reiter in den Talenten und im Zauberbuch beim Öffnen von Gazette unverändert."),
                change("fixed",
                    "The X closes Gazette directly in combat. To open options, right-click the minimap icon again after combat.",
                    "Das X schließt Gazette auch im Kampf direkt. Klicke nach dem Kampf erneut mit der rechten Maustaste auf das Minimap-Symbol, um die Optionen zu öffnen."),
                change("fixed",
                    "The minimap icon, catalog and tabs now leave other controls' tooltips visible.",
                    "Minimap-Symbol, Katalog und Reiter lassen die Tooltips anderer Bedienelemente sichtbar."),
                change("fixed",
                    "In WoW Forever, switching between mouse and gamepad cancels old menu actions so updates stay unread.",
                    "In WoW Forever verwirft Gazette beim Wechsel zwischen Maus und Gamepad alte Menüaktionen. So bleiben ungelesene Updates erhalten."),
            },
        },
        {
            id=1004000, version="1.4.0", date="2026-12-16",
            headline=german and "Patchnotes mit BigWigs veröffentlichen" or "Publish notes with BigWigs",
            changes={
                change("added",
                    "Addon authors can use BigWigs Packager in Provider Studio to share patch notes across game clients.",
                    "Addon-Autoren können im Provider Studio mit dem BigWigs Packager Patchnotes für mehrere Spielclients bereitstellen."),
                change("changed",
                    "BigWigs builds can now list Gazette as an optional download on CurseForge by default.",
                    "BigWigs-Builds können Gazette auf CurseForge jetzt standardmäßig als optionalen Download aufführen."),
                change("fixed",
                    "The addon directory now recognizes WoW Forever support in a separate Camelot manifest.",
                    "Das Addon-Verzeichnis erkennt die Unterstützung für WoW Forever jetzt auch in einer separaten Camelot-TOC."),
            },
        },
        {
            id=1003001, version="1.3.1", date="2026-12-16",
            headline=german and "Gamepad-Menüs in WoW Forever" or "Gamepad menus in WoW Forever",
            changes={
                change("fixed",
                    "Opening search filters, Daily News menus or subscription settings with a gamepad could trigger a Blizzard warning.",
                    "Beim Öffnen der Suchfilter, der Menüs in den Tagesmeldungen oder der Abo-Einstellungen mit dem Gamepad konnte eine Blizzard-Warnung erscheinen."),
                change("added",
                    "If you see a warning, run /gazette check AddonGazette before reloading the UI to see which action Blizzard blocked.",
                    "Falls eine Warnung erscheint, zeigt dir /gazette check AddonGazette vor dem Neuladen der Oberfläche die zuletzt blockierte Aktion an."),
            },
        },
        {
            id=1003000, version="1.3.0", date="2026-12-15",
            headline=german and "Mehr Platz für Patchnotes" or "More room for patch notes",
            changes={
                change("added",
                    "Click a version in the Addon Catalog to fold or expand its notes. Use the … menu to mark it read or unread.",
                    "Klicke im Addon-Katalog auf eine Version, um ihre Patchnotes ein- oder auszuklappen. Über „…“ markierst du sie als gelesen oder ungelesen."),
                change("changed",
                    "Open at login is now at the bottom left of Daily News. Mark all as read works in one click. Use Undo to bring those updates back.",
                    "„Beim Login öffnen“ findest du jetzt unten links in den Tagesmeldungen. „Alle als gelesen markieren“ wirkt sofort. Mit „Rückgängig“ holst du die Updates zurück."),
            },
        },
        {
            id=1002000, version="1.2.0", date="2026-12-15",
            headline=german and "Jetzt auch für Retail und Classic" or "Now available on Retail and Classic",
            changes={
                change("added",
                    "Addon Gazette now supports Retail, Classic Era (including Hardcore), Burning Crusade Classic Anniversary and Mists of Pandaria Classic alongside WoW Forever.",
                    "Neben WoW Forever unterstützt Addon Gazette jetzt auch Retail, Classic Era (inklusive Hardcore), Burning Crusade Classic Anniversary und Mists of Pandaria Classic."),
                change("changed",
                    "Daily News, the Addon Catalog and the minimap icon adapt to your version of WoW.",
                    "Die Tagesmeldungen, der Addon-Katalog und das Minimap-Symbol passen sich deiner WoW-Version an."),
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

    -- Both local drafts used the final ID. Update their date and text,
    -- preserving read state, import date and all other archived versions.
    local locale = german and "deDE" or "enUS"
    local draft = NS.GetRelease(addonName, 1002000)
    if draft and draft.version == "1.2.0" and draft.locale == locale and draft.date == "2026-12-14" then
        local batch = NS.Provider.copyBatch(addonName, releases, nil, releases[1].id, releases[1].version, locale)
        local note = batch and batch[1002000]
        if note then
            draft.date, draft.headline = note.date, note.headline
            draft.lines, draft.kinds = note.lines, note.kinds
        end
    end

    return AddonGazette.Register(addonName, {
        schemaVersion=1.1,
        profile={
            title="Addon Gazette", author="SimonJackNine", category="utility", logo="Media/AddonGazette.tga",
            locale=locale, refreshLocale=true,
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
