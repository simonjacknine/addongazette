-- Build sample data only when the demo opens. Every provider uses the same
-- registration, formatting and search paths as a real addon.
local _, NS = ...

function NS.PopulateDemo(register, subscriptions, archives)
    local locale = GetLocale() == "deDE" and "deDE" or "enUS"
    local function tr(en, de)
        return locale == "deDE" and de or en
    end
    local function change(kind, en, de)
        return {type=kind, text=tr(en, de)}
    end

    -- Histories run oldest to newest. Within this disposable archive the
    -- array index is the release ID, even for calendar and beta versions.
    -- The second argument seeds the newest unread entries of a subscription.
    -- A nil count leaves that addon available to follow in the catalog.
    local index = 0
    local function add(profile, unread, releases)
        index = index + 1
        local name = ("GazetteDemo%02d"):format(index)
        profile.author, profile.locale = "Gazette Demo", locale
        for id, release in ipairs(releases) do release.id = id end
        local latest = releases[#releases]
        local ok = register(name, {
            schemaVersion = 1.1,
            currentReleaseId = latest.id,
            currentVersion = latest.version,
            profile = profile,
            getReleases = function(after)
                local batch = {}
                for id = (after or 0) + 1, latest.id do batch[#batch+1] = releases[id] end
                return batch
            end,
        })
        -- A first import already marks the installed release unread. Leave
        -- unfollowed addons in that state so subscribing adds them to the feed.
        if ok and unread then
            subscriptions[name] = true
            for id = latest.id - unread + 1, latest.id do archives[name].unread[id] = true end
        end
    end

    -- Quests & Leveling
    add({
        title="Quest Atlas", category="quests", logo=134269,
        description=tr("Finds unfinished quests and missing steps in a chain.", "Zeigt offene Quests und fehlende Schritte in Questreihen."),
    }, 5, {
        {version="3.5.0", date="2026-10-04", headline=tr("A trail through the Wetlands", "Eine Spur durchs Sumpfland"),
            lines={tr("Follow the trail from Menethil Harbor to the excavation site on a single map.",
                "Die Karte zeigt den ganzen Weg vom Hafen von Menethil bis zur Ausgrabungsstätte.")}},
        {version="3.5.1", date="2026-11-03", headline=tr("One marker per quest giver", "Eine Markierung pro Questgeber"),
            changes={change("fixed", "A quest giver with two turn-ins no longer draws two pins on top of each other.",
                "Bei zwei abgabebereiten Quests zeichnet die Karte nur noch eine Markierung pro Questgeber.")}},
        {version="3.6.0", date="2026-11-15", headline=tr("Find the missing link", "Die Lücke in der Questreihe"),
            markdown=tr("### Stuck in a chain?\n1. Select the grey quest on the map.\n2. Choose **Prerequisites** to find the last step you missed.",
                "### Du kommst nicht weiter?\n1. Wähle die graue Quest auf der Karte aus.\n2. Unter **Voraussetzungen** siehst du, welcher Schritt dir noch fehlt.")},
        {version="3.6.1", date="2026-11-26", headline=tr("Back to the right map", "Zurück zur richtigen Karte"),
            lines={tr("Closing a dungeon map takes you back to the zone you were browsing, even if your character has moved.",
                "Beim Schließen einer Dungeonkarte kehrst du zum zuletzt angesehenen Gebiet zurück, auch wenn dein Charakter inzwischen woanders ist.")}},
        {version="3.7.0", date="2026-12-05", headline=tr("Plan a second route", "Eine zweite Route planen"),
            changes={
                change("added", "Save a separate set of pins for your next character.", "Speichere eigene Markierungen für deinen nächsten Charakter."),
                change("deprecated", "The /atlasroute command will be replaced by /atlas route.",
                    "Der Befehl /atlasroute wird durch /atlas route ersetzt."),
                change("changed", "The route picker shows the starting zone and number of stops.", "Die Routenauswahl zeigt Startgebiet und Anzahl der Stationen."),
            }},
        {version="3.8.0", date="2026-12-13", headline=tr("What’s left in this zone?", "Was fehlt mir in diesem Gebiet?"),
            changes={
                change("added", "Choose Current zone to see the quests you can still pick up nearby.",
                    "Mit „Aktuelles Gebiet“ siehst du, welche Quests du in der Nähe noch annehmen kannst."),
                change("changed", "Turn-ins at the same inn now share one stop. Hover over the pin to see every reward.",
                    "Abgaben im selben Gasthaus zählen als eine Station. Fahre über die Markierung, um alle Belohnungen zu sehen."),
                change("removed", "The old route menu is gone. Choose Routes on the map.",
                    "Das alte Routenmenü entfällt. Wähle auf der Karte „Routen“."),
                change("deprecated", "Use /atlas route instead of the retiring /atlasroute command.",
                    "Verwende /atlas route anstelle des auslaufenden Befehls /atlasroute."),
                change("security", "Imported pin labels are now plain text.",
                    "Importierte Markierungen erscheinen jetzt als reiner Text."),
                change("fixed", "Completed escort quests stay hidden after a UI reload.",
                    "Abgeschlossene Begleitquests bleiben nach einem Neuladen der Oberfläche ausgeblendet."),
            }},
    })

    add({
        title="Route Scout", category="quests", logo=133733,
        description=tr("Plans leveling routes between quest hubs.", "Plant Levelrouten zwischen Questgebieten."),
    }, 2, {
        {version="1.8.4", date="2026-09-28", headline=tr("A shorter walk to Ratchet", "Kürzerer Weg nach Ratschet"),
            lines={tr("The road from the Crossroads now follows the river instead of doubling back at the bridge.",
                "Die Route vom Wegekreuz folgt dem Fluss und spart den Umweg über die Brücke.")}},
        {version="1.9.0", date="2026-10-17", headline=tr("Travel by boat", "Mit dem Schiff weiter"),
            changes={change("added", "Ferry stops now list the destination on the opposite shore.",
                "Anlegestellen zeigen das Ziel am anderen Ufer an.")}},
        {version="1.9.2", date="2026-11-29", headline=tr("Resume at the next stop", "An der nächsten Station fortsetzen"),
            changes={change("fixed", "Taking a flight no longer sends the route arrow back to the first stop.",
                "Nach einem Flug zeigt der Wegweiser wieder zur nächsten Station der Route.")}},
        {version="2.0.0", date="2026-12-10", headline=tr("Two ways across Tanaris", "Zwei Wege durch Tanaris"),
            markdown=tr("Start in **Gadgetzan** and choose a route at the gate.\n- **Coast** takes you past Steamwheedle Port to the pirates.\n- **Desert** visits the ruins before the long ride south.\n\nYou can switch routes without losing completed stops.",
                "Starte in **Gadgetzan** und wähle am Tor eine Route.\n- **Küste** führt dich über den Dampfdruckpier zu den Piraten.\n- **Wüste** führt vor dem langen Ritt nach Süden zu den Ruinen.\n\nBeim Wechsel bleiben erledigte Stationen abgehakt.")},
    })

    add({
        title="Lore Ledger", category="quests", logo=133734,
        description=tr("Keeps a journal of quest dialogue.", "Sammelt Questdialoge in einem Tagebuch."),
    }, 1, {
        {version="0.8.0", date="2026-09-23", headline=tr("Conversations at the inn", "Gespräche im Gasthaus"),
            lines={tr("Innkeepers’ stories are filed under the town where you heard them.", "Geschichten von Gastwirten findest du unter dem Ort, an dem du sie gehört hast.")}},
        {version="0.8.3", date="2026-11-11", headline=tr("Keep your page", "Lesezeichen behalten"),
            changes={change("fixed", "The journal remembers the last paragraph you read after changing characters.",
                "Das Tagebuch merkt sich auch nach einem Charakterwechsel den zuletzt gelesenen Absatz.")}},
        {version="0.9.0", date="2026-12-02", headline=tr("Chapters by region", "Kapitel nach Region"),
            blocks={
                {text=tr("From Elwynn to Westfall", "Von Elwynn nach Westfall"), font="quest", size=19, align="center", color="#FFE2A1"},
                {text=tr("Select a zone in the index to read its conversations in the order you heard them.",
                    "Wähle ein Gebiet im Inhaltsverzeichnis, um seine Gespräche in der Reihenfolge deiner Reise zu lesen.")},
                {text=tr("Journal  ·  Index  ·  Regions", "Tagebuch  ·  Inhalt  ·  Regionen"), align="right", size=13, font="chat", color="#ACD6FF"},
            }},
    })

    add({
        title="Bounty Board", category="quests", logo=133735,
        description=tr("Tracks bounties and rare encounters.", "Sammelt Kopfgelder und seltene Begegnungen."),
    }, nil, {
        {version="1.3.0", date="2026-10-25", headline=tr("Notices from the road", "Aushänge am Wegesrand"),
            lines={tr("Pin a wanted poster to keep its reward visible while you travel.", "Hefte einen Steckbrief an, um die Belohnung unterwegs im Blick zu behalten.")}},
        {version="1.3.2", date="2026-11-30", headline=tr("A quieter notice board", "Mehr Platz am Schwarzen Brett"),
            changes={
                change("changed", "Claimed bounties move to a separate list at the bottom.", "Eingelöste Kopfgelder stehen jetzt in einer eigenen Liste am unteren Rand."),
                change("fixed", "Abandoning a bounty clears its map pin.", "Beim Aufgeben eines Kopfgelds verschwindet auch die Markierung auf der Karte."),
            }},
    })

    -- Combat
    add({
        title="Duel Notes", category="combat", logo=135274,
        description=tr("Keeps a notebook for practice duels.", "Speichert Notizen zu Übungsduellen."),
    }, 1, {
        {version="1.0.0", date="2026-09-10", headline=tr("Your first sparring log", "Dein erstes Duellprotokoll"),
            lines={tr("Save a short note beside the result of each duel.", "Halte neben dem Ergebnis jedes Duells eine kurze Notiz fest.")}},
        {version="1.1.0", date="2026-10-19", headline=tr("Friendly rematches", "Revanche unter Freunden"),
            changes={change("added", "Pick a player to compare your last three duels side by side.",
                "Wähle einen Spieler aus, um eure letzten drei Duelle nebeneinander zu vergleichen.")}},
        {version="1.1.4", date="2026-12-06", headline=tr("A clean finish", "Ein klarer Abschluss"),
            lines={tr("The result now fits on one line. A cancelled countdown leaves no entry in your record.",
                "Das Ergebnis passt jetzt in eine Zeile. Ein abgebrochener Countdown hinterlässt keinen Eintrag in deiner Bilanz.")}},
    })

    add({
        title="Shield Rhythm", category="combat", logo=133736,
        description=tr("Shows when defensive abilities are ready.", "Zeigt die Bereitschaft defensiver Fähigkeiten."),
    }, 4, {
        {version="4.0.0", date="2026-10-03", headline=tr("A row for each role", "Eine Leiste für jede Rolle"),
            lines={tr("Healers and tanks can arrange their cooldowns independently.", "Heiler und Tanks können ihre Abklingzeiten getrennt anordnen.")}},
        {version="4.0.2", date="2026-11-18", headline=tr("Ready means ready", "Bereit ist bereit"),
            changes={change("fixed", "A timer with half a second left now shows 0.5 instead of lighting up early.",
                "Bei einer halben Sekunde Restzeit zeigt der Timer 0,5 an. Das Symbol leuchtet erst auf, wenn die Fähigkeit bereit ist.")}},
        {version="4.1.0", date="2026-11-27", headline=tr("Practice between pulls", "Anzeige in Ruhe testen"),
            markdown=tr("### Try the new preview\nOpen **Timers** outside combat. Drag the sample bars into place, then press **Done** to return to live cooldowns.",
                "### Neue Vorschau ausprobieren\nÖffne außerhalb des Kampfes die **Timer**. Ziehe die Beispielbalken an ihren Platz und klicke auf **Fertig**, um wieder echte Abklingzeiten zu sehen.")},
        {version="4.1.1", date="2026-12-03", headline=tr("No chime on login", "Kein Signal beim Einloggen"),
            lines={tr("Ready sounds now play only when a cooldown finishes during play.",
                "Das Signal ertönt nur noch, wenn eine Abklingzeit während des Spielens endet.")}},
        {version="4.2.0", date="2026-12-12", headline=tr("Both charges at a glance", "Beide Aufladungen im Blick"),
            changes={
                change("added", "The number on the icon shows available charges. A thin ring tracks the next one.",
                    "Die Zahl am Symbol zeigt verfügbare Aufladungen. Ein schmaler Ring zeigt, wann die nächste bereit ist."),
                change("important", "If you use a custom bar, enable Charge count in its display settings. Existing layouts keep their current spacing.",
                    "Aktiviere bei eigenen Leisten die Option „Aufladungen“ in den Anzeigeeinstellungen. Die bisherigen Abstände bleiben erhalten."),
            }},
    })

    add({
        title="Threat Watch", category="combat", logo=133737,
        description=tr("Highlights changes in enemy attention.", "Hebt Änderungen der Bedrohung hervor."),
    }, 2, {
        {version="2.5.0", date="2026-10-21", headline=tr("A marker for your focus", "Markierung für das Fokusziel"),
            lines={tr("The focus frame can show its own threat indicator.", "Am Fokusfenster lässt sich eine eigene Bedrohungsanzeige einblenden.")}},
        {version="2.6.0", date="2026-11-23", headline=tr("Warnings without color", "Warnungen mit Symbolen"),
            blocks={
                {text=tr("Two new symbols", "Zwei neue Symbole"), color="#FFDF80", size=16, underline=true},
                {text=tr("A triangle marks rising threat. A square shows that the enemy is targeting you.",
                    "Ein Dreieck zeigt steigende Bedrohung. Ein Quadrat bedeutet, dass der Gegner dich anvisiert.")},
            }},
        {version="2.6.3", date="2026-12-07", headline=tr("Fewer flashes on target swaps", "Weniger Flackern beim Zielwechsel"),
            changes={
                change("fixed", "Switching targets clears the previous target’s warning immediately.",
                    "Beim Zielwechsel verschwindet die Warnung für das vorherige Ziel sofort."),
                change("changed", "Brief changes in threat no longer make the border pulse repeatedly.",
                    "Kurze Schwankungen der Bedrohung lassen den Rahmen nicht mehr mehrfach aufleuchten."),
            }},
    })

    add({
        title="Arena Journal", category="combat", logo=133738,
        description=tr("Organizes your match history.", "Ordnet deine bisherigen Arenapartien."),
    }, nil, {
        {version="5.2.1", date="2026-11-04", headline=tr("Results after midnight", "Ergebnisse nach Mitternacht"),
            lines={tr("Matches that cross midnight stay on the day the queue began.", "Partien über Mitternacht bleiben dem Tag der Anmeldung zugeordnet.")}},
        {version="5.3.0", date="2026-12-04", headline=tr("Find a familiar name", "Bekannte Namen finden"),
            markdown=tr("Search for part of a player's name, then narrow the results by **team size** or **map**.\n\nSelect a match to see your notes from that round.",
                "Suche nach einem Teil des Spielernamens und grenze die Treffer nach **Teamgröße** oder **Karte** ein.\n\nWähle eine Partie aus, um deine Notizen zu dieser Runde zu lesen.")},
    })

    -- Interface
    add({
        title="Frame Canvas", category="interface", logo=134063,
        description=tr("Arranges frames and saves layouts.", "Ordnet Fenster an und speichert Layouts."),
    }, 3, {
        {version="6.1.0", date="2026-10-12", headline=tr("A layout for smaller screens", "Layout für kleine Bildschirme"),
            lines={tr("Save a second layout for your laptop without moving anything on your main screen.",
                "Speichere ein zweites Layout für dein Notebook. Die Anordnung am großen Bildschirm bleibt erhalten.")}},
        {version="6.1.2", date="2026-11-17", headline=tr("Keep the minimap in reach", "Minikarte in Reichweite"),
            changes={change("fixed", "Restoring a wide layout on a narrower screen keeps the minimap inside the visible area.",
                "Beim Laden eines breiten Layouts auf einem schmaleren Bildschirm bleibt die Minikarte sichtbar.")}},
        {version="6.2.0", date="2026-12-01", headline=tr("Move a group together", "Mehrere Fenster gemeinsam verschieben"),
            markdown=tr("### Make a group\n1. Hold **Shift** and select two or more frames.\n2. Drag any selected frame to move the group.\n3. Click the background to clear the selection.",
                "### Gruppe erstellen\n1. Halte die **Umschalttaste** gedrückt und wähle mehrere Fenster aus.\n2. Ziehe ein ausgewähltes Fenster, um die ganze Gruppe zu verschieben.\n3. Klicke auf den Hintergrund, um die Auswahl aufzuheben.")},
        {version="6.2.1", date="2026-12-11", headline=tr("Line up small frames", "Kleine Fenster präzise ausrichten"),
            blocks={
                {text=tr("4 px   ·   8 px   ·   16 px", "4 Pixel   ·   8 Pixel   ·   16 Pixel"), font="quest", size=18, color="#FFD579", align="center"},
                {text=tr("Switch grid spacing during the layout preview. The selected frame stays in place until you move it.",
                    "Wechsle die Rasterweite direkt in der Layoutvorschau. Das ausgewählte Fenster bleibt an Ort und Stelle, bis du es verschiebst.")},
                {text=tr("Hold Alt to ignore the grid while dragging.", "Halte beim Ziehen Alt gedrückt, um das Raster kurz zu umgehen."),
                    font="chat", size=14, color="#A6D9FF", align="right"},
            }},
    })

    add({
        title="Clear Tooltips", category="interface", logo=133739,
        description=tr("Keeps item tooltips compact.", "Kürzt die Tooltips von Gegenständen."),
    }, 1, {
        {version="1.5.0", date="2026-10-30", headline=tr("Choose the details you need", "Details nach Wunsch"),
            changes={change("added", "Hide the sell price and item level independently.", "Blende Verkaufspreis und Gegenstandsstufe einzeln aus.")}},
        {version="1.5.1", date="2026-12-09", headline=tr("One comparison, one price", "Ein Vergleich, ein Preis"),
            lines={tr("Comparing two rings no longer repeats the vendor price below the second tooltip.",
                "Beim Vergleich zweier Ringe erscheint der Händlerpreis unter dem zweiten Tooltip nur noch einmal.")}},
    })

    add({
        title="Bag Labels", category="interface", logo=133740,
        description=tr("Names your bags and bank slots.", "Beschriftet Taschen und Bankplätze."),
    }, 1, {
        {version="0.5.0", date="2026-09-25", headline=tr("Label your bank shelves", "Ordnung im Bankfach"),
            lines={tr("Right-click a bank bag to give it a name that only you see.", "Gib einer Banktasche per Rechtsklick einen Namen, den nur du siehst.")}},
        {version="0.5.2", date="2026-10-24", headline=tr("A label follows its bag", "Beschriftungen ziehen mit"),
            changes={change("fixed", "Swapping two bags also swaps their labels, even if both bags have the same size.",
                "Beim Tauschen wandern die Namen mit den Taschen, auch wenn beide gleich groß sind.")}},
        {version="0.6.0-beta.2", date="2026-11-28", headline=tr("Short names for crafting bags", "Kurznamen für Materialtaschen"),
            markdown=tr("Give a bag two names. **Herbs** fits on the tab, while **Herbs for potions** appears when you hover over it.",
                "Gib einer Tasche zwei Namen. **Kräuter** passt auf den Reiter. Beim Darüberfahren siehst du **Kräuter für Tränke**.")},
    })

    add({
        title="Chat Folio", category="interface", logo=133741,
        description=tr("Saves chat excerpts by channel.", "Sortiert gespeicherte Chatnachrichten nach Kanal."),
    }, nil, {
        {version="2.2.0", date="2026-10-22", headline=tr("Save the whole conversation", "Ein ganzes Gespräch sichern"),
            lines={tr("Select the first and last message to save everything in between as one entry.",
                "Wähle die erste und letzte Nachricht aus, um das Gespräch dazwischen als einen Eintrag zu speichern.")}},
        {version="2.3.0", date="2026-12-05", headline=tr("Recognize channels at a glance", "Kanäle auf einen Blick erkennen"),
            blocks={
                {text=tr("Guild messages use your guild chat color.", "Gildennachrichten verwenden die Farbe deines Gildenchats."), color="#82F890"},
                {text=tr("Party messages keep their blue label.", "Gruppennachrichten behalten ihre blaue Kennzeichnung."), color="#A2CDFF"},
                {text=tr("Turn off channel colors to use the same text color for every saved message.",
                    "Schalte die Kanalfarben aus, um für alle gespeicherten Nachrichten dieselbe Schriftfarbe zu verwenden.")},
            }},
    })

    -- Utilities
    add({
        title="Craft Ledger", category="utility", logo=134520,
        description=tr("Tracks materials for your crafting queue.", "Berechnet den Materialbedarf für deine Aufträge."),
    }, 3, {
        {version="3.0.0", date="2026-10-05", headline=tr("A shopping list for the workshop", "Einkaufsliste für die Werkstatt"),
            lines={tr("Add several recipes to one list to see the total materials needed.", "Lege mehrere Rezepte auf eine Liste, um den gesamten Materialbedarf zu sehen.")}},
        {version="3.0.1", date="2026-11-09", headline=tr("Count every bolt of cloth", "Jeder Stoffballen zählt"),
            changes={change("fixed", "Recipes that produce more than one item now contribute the correct quantity to the list.",
                "Bei Rezepten mit mehreren Endprodukten stimmt jetzt die berechnete Menge auf der Liste.")}},
        {version="3.1.0", date="2026-11-25", headline=tr("Notes beside the recipe", "Notizen direkt am Rezept"),
            markdown=tr("Use the **pencil** beside a recipe to record who requested it.\n- Names appear in the queue.\n- Longer notes open when you hover over the name.",
                "Mit dem **Stift** neben einem Rezept trägst du ein, wer den Auftrag erteilt hat.\n- Der Name erscheint in der Warteschlange.\n- Fahre über den Namen, um längere Notizen zu lesen.")},
        {version="3.1.3", date="2026-12-08", headline=tr("Check the bank before you shop", "Vor dem Einkauf ins Bankfach schauen"),
            changes={
                change("added", "Include bank supplies when calculating what you still need to buy.",
                    "Lass die Vorräte auf der Bank von deiner Einkaufsliste abziehen."),
                change("important", "Visit the bank once on each crafter to fill in the new inventory column.",
                    "Öffne mit jedem Handwerkscharakter einmal die Bank, damit die neue Spalte den Bestand anzeigen kann."),
                change("changed", "The list shows when you last checked the bank.", "Die Liste zeigt, wann du zuletzt bei der Bank warst."),
            }},
    })

    add({
        title="Vendor List", category="utility", logo=133742,
        description=tr("Keeps a shopping list for vendors.", "Verwaltet deine Einkaufsliste für Händler."),
    }, 1, {
        {version="1.11.0", date="2026-10-29", headline=tr("Shopping by town", "Einkäufe nach Ort"),
            lines={tr("Group supplies by town to see what you can buy at your next stop.", "Gruppiere Vorräte nach Ort und sieh, was du am nächsten Halt kaufen kannst.")}},
        {version="1.12.0", date="2026-12-04", headline=tr("Change quantities in place", "Mengen direkt in der Liste ändern"),
            markdown=tr("- Click **+** or **−** to adjust the amount by one.\n- Hold **Shift** to change it by a stack.\n\nThe total cost updates with every click.",
                "- Klicke auf **+** oder **−**, um die Menge um eins zu ändern.\n- Halte die **Umschalttaste** für einen ganzen Stapel gedrückt.\n\nDer Gesamtpreis wird bei jedem Klick neu berechnet.")},
    })

    add({
        title="Travel Pins", category="utility", logo=133743,
        description=tr("Bookmarks places you want to revisit.", "Merkt sich Orte, zu denen du zurückkehren möchtest."),
    }, 2, {
        {version="2.7.0", date="2026-09-30", headline=tr("Remember this spot", "Diesen Ort merken"),
            lines={tr("Save your current location with a custom name from the world map.", "Speichere deinen Standort auf der Weltkarte unter einem eigenen Namen.")}},
        {version="2.7.3", date="2026-11-19", headline=tr("Two islands, two pins", "Zwei Inseln, zwei Markierungen"),
            changes={change("fixed", "Locations with the same coordinates on different maps stay separate.",
                "Orte mit gleichen Koordinaten auf unterschiedlichen Karten bleiben getrennt.")}},
        {version="2.8.0", date="2026-12-03", headline=tr("Favorites by continent", "Favoriten nach Kontinent"),
            changes={
                change("added", "Select Kalimdor or Eastern Kingdoms above your favorites to narrow the list.",
                    "Wähle über deinen Favoriten Kalimdor oder die Östlichen Königreiche aus, um die Liste einzugrenzen."),
                change("changed", "Your last filter is saved separately for each character.",
                    "Der zuletzt verwendete Filter wird für jeden Charakter einzeln gespeichert."),
            }},
    })

    add({
        title="Mail Sorter", category="utility", logo=133744,
        description=tr("Groups letters by sender.", "Gruppiert Briefe nach Absender."),
    }, nil, {
        {version="1.6.0", date="2026-09-17", headline=tr("Letters from friends", "Briefe von Freunden"),
            lines={tr("Friends get their own section above auction receipts.", "Briefe von Freunden haben einen eigenen Abschnitt über den Auktionsbelegen.")}},
        {version="1.6.2", date="2026-11-05", headline=tr("No more jumping to the top", "Leseposition im Postfach"),
            changes={change("fixed", "Opening a parcel keeps the sender you were viewing on screen.",
                "Wenn du ein Paket öffnest, bleibt der ausgewählte Absender im Blick.")}},
        {version="1.7.0", date="2026-12-01", headline=tr("See what expires first", "Was läuft zuerst ab?"),
            lines={
                tr("Sort each sender’s letters by time remaining.", "Sortiere die Briefe eines Absenders nach verbleibender Zeit."),
                tr("A small clock marks letters with less than a day left.", "Eine kleine Uhr markiert Briefe, die in weniger als einem Tag ablaufen."),
            }},
    })

    -- Other
    add({
        title="Pet Almanac", category="other", logo=133745,
        description=tr("Lists companions and where to find them.", "Listet Begleiter und ihre Fundorte auf."),
    }, 2, {
        {version="0.11.0", date="2026-10-11", headline=tr("A checklist for collectors", "Checkliste für Sammler"),
            lines={tr("Hide companions you already own to plan your next trip.", "Blende bereits gesammelte Begleiter aus, um deinen nächsten Ausflug zu planen.")}},
        {version="0.11.2", date="2026-11-07", headline=tr("One entry for every kitten", "Ein Eintrag pro Kätzchen"),
            changes={change("fixed", "Renaming a companion no longer adds a duplicate to the checklist.",
                "Wenn du einen Begleiter umbenennst, erscheint er nicht mehr doppelt auf der Liste.")}},
        {version="0.12.0", date="2026-11-26", headline=tr("Where to look next", "Wo du weitersuchen kannst"),
            blocks={
                {text=tr("Field guide", "Feldführer"), align="center", size=18, font="quest", color="#C9EE9C", underline=true},
                {text=tr("Every companion now has a location section. Select a zone to see the other pets you can find there.",
                    "Jeder Begleiter hat jetzt einen Abschnitt mit Fundorten. Wähle ein Gebiet, um weitere Begleiter in der Nähe zu entdecken.")},
                {text=tr("Seasonal visitors carry a calendar symbol.", "Saisonale Gäste erkennst du am Kalendersymbol."), size=13, color="#FFD579"},
            }},
    })

    add({
        title="Festival Log", category="other", logo=133746,
        description=tr("Tracks holidays and festival activities.", "Zeigt Feiertage und Festaktivitäten."),
    }, 1, {
        {version="2026.10.18", date="2026-10-18", headline=tr("A basket in every inn", "Ein Korb in jedem Gasthaus"),
            lines={tr("The Hallow’s End checklist marks the inns you have already visited on this character.",
                "Die Checkliste für die Schlotternächte zeigt, welche Gasthäuser du mit diesem Charakter schon besucht hast.")}},
        {version="2026.12.05", date="2026-12-05", headline=tr("Winter Veil preparations", "Vorbereitungen fürs Winterhauchfest"),
            markdown=tr("### Pack before you leave\n- The shopping list includes **Small Eggs** and **Ice Cold Milk**.\n- Capital city errands are grouped by district.",
                "### Vor der Abreise\n- Auf der Einkaufsliste stehen **Kleine Eier** und **Eiskalte Milch**.\n- Besorgungen in der Hauptstadt sind nach Stadtviertel sortiert.")},
    })

    add({
        title="Tavern Tales", category="other", logo=133747,
        description=tr("Collects short stories from inns across Azeroth.", "Sammelt Kurzgeschichten aus den Gasthäusern Azeroths."),
    }, 1, {
        {version="1.0.2", date="2026-10-23", headline=tr("A seat by the fire", "Ein Platz am Kamin"),
            lines={tr("Return to an inn to continue the story at the paragraph where you left off.",
                "Wenn du ins Gasthaus zurückkehrst, kannst du am zuletzt gelesenen Absatz weiterlesen.")}},
        {version="1.1.0", date="2026-11-24", headline=tr("A new story in Booty Bay", "Neue Geschichte in Beutebucht"),
            blocks={
                {text=tr("The Bell Beneath the Pier", "Die Glocke unter dem Steg"), font="quest", size=20, align="center", color="#FFE6AC"},
                {text=tr("“At low tide, the old bell rang three times. Nobody had seen a ship for days.”",
                    "„Bei Ebbe schlug die alte Glocke dreimal. Seit Tagen hatte niemand ein Schiff gesehen.“")},
                {text=tr("Find the storyteller upstairs at the inn.", "Du findest den Erzähler oben im Gasthaus."), align="right", color="#B5C9E8", size=13},
            }},
    })

    add({
        title="Fishing Journal", category="other", logo=354435,
        description=tr("Records catches and favorite fishing spots.", "Notiert Fänge und beliebte Angelplätze."),
    }, nil, {
        {version="3.3.0", date="2026-10-07", headline=tr("A logbook for every shore", "Ein Logbuch für jedes Ufer"),
            lines={tr("Each catch records the zone, time of day and lure you used.", "Zu jedem Fang speicherst du Gebiet, Tageszeit und verwendeten Köder.")}},
        {version="3.4.0", date="2026-11-27", headline=tr("Find that fishing spot again", "Den besten Angelplatz wiederfinden"),
            changes={
                change("added", "Search by fish name to see a list of places where you caught it.", "Suche nach einem Fisch, um alle Orte zu sehen, an denen du ihn gefangen hast."),
                change("changed", "The most productive spots appear first, with catch totals beside each one.",
                    "Die ergiebigsten Plätze stehen oben. Daneben siehst du die Zahl der Fänge."),
            }},
    })
end
