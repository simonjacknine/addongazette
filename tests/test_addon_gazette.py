import os
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "AddonGazette"


class GazetteTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime()
        self.lua.execute("""
            NS = {}
            calls = {}
            function source(top, entries)
                return {
                    schemaVersion = 1, currentReleaseId = top, currentVersion = tostring(top),
                    getReleases = function(after)
                        calls[#calls + 1] = after or "first"
                        if type(entries) == "function" then return entries(after) end
                        local result = {}
                        for _, id in ipairs(entries) do
                            result[#result + 1] = {
                                id = id, version = tostring(id), lines = {"Change " .. id},
                            }
                        end
                        return result
                    end,
                }
            end
            function start(db, pending)
                AddonGazettePendingV1 = pending
                NS.StartArchive(db)
            end
        """)
        archive = ADDON / "Core/Archive.lua"
        self.assertTrue(archive.is_file(), "Gazette archive implementation is missing")
        self.load(archive, "AddonGazette")

    def load(self, file, addon):
        self.lua.execute(
            'local text, name = ...; assert(loadstring(text))(name, NS)',
            file.read_text(encoding="utf-8-sig"), addon,
        )

    def test_manifest_loads_all_runtime_files_in_order(self):
        manifest = (ADDON / "AddonGazette.toc").read_text(encoding="utf-8")
        entries = [
            entry.strip().replace(chr(92), "/")
            for entry in manifest.splitlines()
            if entry.strip().endswith(".lua")
        ]
        self.assertCountEqual(
            entries,
            [path.relative_to(ADDON).as_posix() for path in ADDON.rglob("*.lua")],
        )
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text(encoding="utf-8"))
        self.lua.execute('function GetLocale() return "enUS" end')
        for entry in entries:
            self.load(ADDON / entry, "AddonGazette")
        self.lua.execute("""
            assert(type(NS.StartArchive) == "function")
            assert(type(NS.PopulateDemo) == "function")
            assert(type(NS.Open) == "function")
            assert(type(NS.SetupLauncher) == "function")
            assert(type(NS.ToggleLive) == "function")
        """)

    def test_queue_initial_import_and_account_preferences(self):
        self.lua.execute("""
            local db = {}
            start(db, {{"Next", source(3, {3, 1, 2})}})
            assert(AddonGazettePendingV1 == nil and calls[1] == "first")
            assert(#NS.News() == 0 and #NS.Releases("Next") == 3)
            NS.SetSubscribed("Next", true)
            local news = NS.News()
            assert(#news == 1 and #news[1].releases == 1 and news[1].releases[1].id == 3)
            NS.MarkRead(news)
            start(db)
            assert(AddonGazette.Register("Next", source(3, {})))
            assert(#calls == 1 and #NS.News() == 0 and NS.IsSubscribed("Next"))
        """)

    def test_incremental_import_and_downgrade_preserve_archive(self):
        self.lua.execute("""
            local db = {}
            start(db)
            assert(AddonGazette.Register("Next", source(1, {1})))
            NS.SetSubscribed("Next", true)
            NS.MarkRead(NS.News())
            start(db)
            assert(AddonGazette.Register("Next", source(4, {4, 2, 3})))
            assert(calls[2] == 1 and #NS.News()[1].releases == 3)
            start(db)
            assert(AddonGazette.Register("Next", source(2, {})))
            assert(#calls == 2 and #NS.Releases("Next") == 4)
            assert(#NS.News()[1].releases == 1 and NS.News()[1].releases[1].id == 2)
            NS.SetSubscribed("Next", false)
            assert(#NS.News() == 0 and NS.Search("CHANGE 4")[1].release.id == 4)
        """)

    def test_invalid_batch_does_not_commit_and_can_be_retried(self):
        self.lua.execute("""
            local db = {}
            start(db)
            assert(AddonGazette.Register("Next", source(1, {1})))
            start(db)
            assert(not AddonGazette.Register("Next", source(3, {2})))
            assert(not AddonGazette.Register("Next", source(3, {2, 3, 3})))
            assert(not AddonGazette.Register("Next", source(3, function() error("provider failed") end)))
            assert(not AddonGazette.Register("Next", source(3, function()
                return setmetatable({}, {__index=function() error("metatable executed") end})
            end)))
            assert(#NS.Releases("Next") == 1)
            assert(AddonGazette.Register("Next", source(3, {2, 3})))
            assert(calls[#calls] == 1 and #NS.Releases("Next") == 3)
        """)

    def test_copies_payload_and_escapes_game_markup(self):
        self.lua.execute("""
            start({})
            local entries = {{id=1, version="1", lines={"|Hitem:1|hLink|h"}}}
            assert(AddonGazette.Register("Next", source(1, function() return entries end)))
            entries[1].lines[1] = "changed by provider"
            assert(NS.Releases("Next")[1].lines[1] == "|Hitem:1|hLink|h")
            assert(NS.SafeText(NS.Releases("Next")[1].lines[1]) == "||Hitem:1||hLink||h")
        """)

    def test_next_uses_real_translations_in_either_load_order(self):
        directory = os.environ.get("GAZETTE_NEXT_ADDON_DIR")
        if not directory:
            self.skipTest("Set GAZETTE_NEXT_ADDON_DIR to run the Next! integration")
        addon = Path(directory)
        self.lua.execute("""
            C_AddOns = {GetAddOnMetadata=function() return "1.8.5-preview.test" end}
            function GetLocale() return "deDE" end
        """)
        self.load(addon / "PatchNotesData.lua", "QuestTargets")
        self.load(addon / "GazetteProvider.lua", "QuestTargets")
        self.lua.execute("""
            local pending = AddonGazettePendingV1
            assert(pending[1][1] == "QuestTargets")
            start({}, pending)
            local entries = NS.Releases("QuestTargets")
            assert(#entries > 5 and entries[1].version == "1.8.5")
            assert(entries[1].lines[2]:find("Mrrml", 1, true))
            assert(entries[1].blocks[1].size == 16 and entries[1].blocks[2].markdown:find('**Next Intro:**', 1, true))
            start({})
        """)
        self.load(addon / "GazetteProvider.lua", "QuestTargets")
        self.lua.execute('assert(NS.Releases("QuestTargets")[1].version == "1.8.5")')

    def test_late_provider_opens_once_and_defers_during_combat(self):
        self.lua.execute("""
            combat = true
            function GetLocale() return "enUS" end
            frames = {}
            function CreateFrame()
                local frame = {}
                function frame:RegisterEvent() end
                function frame:UnregisterEvent() end
                function frame:SetScript(_, handler) self.handler = handler end
                frames[#frames + 1] = frame
                return frame
            end
            function InCombatLockdown() return combat end
            function IsLoggedIn() return false end
            SlashCmdList = {}
            opens = 0
            NS.Open = function(view) assert(view == "news"); opens = opens + 1 end
            NS.Refresh = function() end
            AddonGazetteDB = { autoOpen = true, subscriptions = { Next = true, Other = true } }
            timers = {}
            C_Timer = { After = function(_, callback) timers[#timers + 1] = callback end }
            function flush()
                local callbacks = timers
                timers = {}
                for _, callback in ipairs(callbacks) do callback() end
            end
        """)
        main = ADDON / "Core/Startup.lua"
        self.assertTrue(main.is_file(), "Gazette lifecycle implementation is missing")
        self.load(ADDON / "Dev/Demo.lua", "AddonGazette")
        self.load(ADDON / "UI/Launcher.lua", "AddonGazette")
        self.load(main, "AddonGazette")
        self.lua.execute("""
            local frame = frames[1]
            frame:handler("ADDON_LOADED", "AddonGazette")
            frame:handler("PLAYER_LOGIN")
            flush()
            assert(AddonGazette.Register("Next", source(1, {1})))
            flush()
            assert(opens == 0)
            combat = false
            frame:handler("PLAYER_REGEN_ENABLED")
            assert(opens == 1 and #NS.News() == 1)
            assert(AddonGazette.Register("Other", source(1, {1})))
            flush()
            assert(opens == 1 and #NS.News() == 2)
            local catalogOpens = 0
            NS.Open = function(view) assert(view == "catalog"); catalogOpens = catalogOpens + 1 end
            SlashCmdList.ADDONGAZETTE("  DEMO  ")
            assert(catalogOpens == 1 and NS.IsDemo() and #NS.Catalog() == 20)
            SlashCmdList.ADDONGAZETTE("")
            assert(catalogOpens == 2 and not NS.IsDemo() and #NS.News() == 2)
        """)

    def test_catalog_opens_full_history_and_offers_version_overview(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text(encoding="utf-8"))
        self.lua.execute("""
            function GetLocale() return "deDE" end
            local gameFont = {
                GetFont = function() return "Standard.ttf", 12, "" end,
                GetTextColor = function() return 1, 1, 1, 1 end,
            }
            GameFontHighlight, GameFontNormal, GameFontNormalLarge = gameFont, gameFont, gameFont
            GameFontBlack, QuestFont, ChatFontNormal = gameFont, gameFont, gameFont
            local create = CreateFrame
            function CreateFrame(kind, name, parent, template)
                local frame = create(kind, name, parent, template)
                frame.GetName = function() return name end
                frame.SetHeight = function(self, height) self.height = height end
                frame.SetVerticalScroll = function(self, offset) self.scrollOffset = offset end
                if template == "TabSystemTopButtonTemplate" then
                    frame.Icon, frame.IconMask = frame:CreateTexture(), frame:CreateTexture()
                end
                if template == "ScrollFrameTemplate" then
                    frame.ScrollBar = { SetHideIfUnscrollable = function(self, value) self.hideIfUnscrollable = value end }
                end
                local createTexture = frame.CreateTexture
                frame.CreateTexture = function(self)
                    local texture = createTexture(self)
                    texture.SetSize = function(t, width, height) t.width, t.height = width, height end
                    texture.SetAllPoints = function(t, target) t.allPoints = target end
                    texture.SetTexture = function(t, asset) t.asset = asset; return true end
                    return texture
                end
                frame.GetFrameLevel = function() return 0 end
                frame.CreateFontString = function(self, _, _, font)
                    local label = self:CreateTexture()
                    label.font = font
                    label.GetStringHeight = function() return 14 end
                    return label
                end
                if template == "LargeSideTabButtonTemplate" then
                    frame.Icon = frame:CreateTexture()
                    frame.SetCustomOnMouseUpHandler = function(self, handler) self.activate = handler end
                end
                return frame
            end
            NS.DB = {}
            start(NS.DB)
            local provider = source(3, {1, 2, 3})
            provider.profile = {category="quests", description="Quest navigation", logo=1234}
            assert(AddonGazette.Register("Next", provider))
            GameTooltip = {
                SetOwner=function(self, owner) self.owner = owner end,
                IsOwned=function(self, owner) return self.owner == owner end,
                SetText=function() end,
                AddLine=function(self, text) self.description = text end,
                Show=function() end,
                Hide=function(self) self.owner = nil end,
            }
        """)
        self.load(ADDON / "Dev/Demo.lua", "AddonGazette")
        self.load(ADDON / "UI/Window.lua", "AddonGazette")
        self.lua.execute("""
            NS.Open("catalog")
            local window = AddonGazetteWindow
            local function clickRow(index)
                local row = window.content.cards[index]
                if not row or not row:IsShown() then row = window.content.buttons[index] end
                assert(row:IsShown())
                row.scripts.OnClick(row)
            end
            local function textPosition(value)
                for index, label in ipairs(window.content.labels) do
                    if label:IsShown() and label.text == value then return index end
                end
            end

            assert(window.catalogPaper:IsShown())
            assert(window.scroll.template == "ScrollFrameTemplate")
            assert(window.catalogTabs[1].template == "TabSystemTopButtonTemplate")
            assert(window.previous.template == "PagingControlsPrevPageButtonTemplate")
            assert(window.search.template == "SearchBoxTemplate")
            assert(window.scroll.ScrollBar.hideIfUnscrollable)
            assert(window.content.cards[1].label.text == "Next")
            assert(window.content.cards[1].logo:GetWidth() == 44)
            local questTab, combatTab = window.catalogTabs[3], window.catalogTabs[4]
            combatTab.scripts.OnClick(combatTab)
            assert(not window.content.cards[1]:IsShown())
            questTab.scripts.OnClick(questTab)
            local card = window.content.cards[1]
            assert(card:IsShown() and card.logo.asset == 1234)
            assert(window.catalogHeading.text == "Quests & Leveln")
            assert(window.catalogHeading.font == "SystemFont_Huge2")
            assert(card.backplate.allPoints == card and card.backplate.alpha == 0.25)
            card.scripts.OnEnter(card)
            assert(GameTooltip.description == "Quest navigation" and card.backplate.alpha == 1)
            card.scripts.OnLeave(card)
            assert(card.backplate.alpha == 0.25)
            clickRow(1)
            assert(not window.catalogPaper:IsShown())
            local first, second, third = textPosition("Change 3"), textPosition("Change 2"), textPosition("Change 1")
            assert(first and second and third and first < second and second < third,
                "opening an addon must show its full history in descending release order")
            assert(window.overview:IsShown())
            window.overview.scripts.OnClick(window.overview)
            assert(not textPosition("Change 3") and window.content.buttons[1].text == "3")
            clickRow(2)
            assert(textPosition("Change 2") and not textPosition("Change 3"))
            window.back.scripts.OnClick(window.back)
            assert(window.content.buttons[1].text == "3" and not textPosition("Change 2"))
            window.overview.scripts.OnClick(window.overview)
            assert(textPosition("Change 3") and textPosition("Change 1"))
            NS.SetSubscribed("Next", true)
            NS.Open("news")
            assert(window.content.logos[1]:IsShown() and window.content.logos[1].asset == 1234)

            NS.ShowDemo(true)
            NS.Open("catalog")
            assert(window.content.cardCount == 20 and window.content.cards[20]:IsShown())
            assert(window.content:GetHeight() > 500)
            assert(not window.previous:IsShown() and not window.next:IsShown() and not window.page:IsShown())
            window.scroll:SetVerticalScroll(240)
            questTab.scripts.OnClick(questTab)
            assert(window.content.cardCount == 4 and not window.content.cards[20]:IsShown())
            assert(window.scroll.scrollOffset == 0 and window.content:GetHeight() < 300)
            local subscriptionsTab, allTab = window.catalogTabs[1], window.catalogTabs[2]
            assert(window.subscriptionDivider:IsShown())
            subscriptionsTab.scripts.OnClick(subscriptionsTab)
            assert(window.catalogHeading.text == "Abonniert" and window.content.cardCount == 15)
            local subscribedAddon = window.content.cards[1].addon
            clickRow(1)
            window.subscribe.scripts.OnClick(window.subscribe)
            window.back.scripts.OnClick(window.back)
            assert(window.content.cardCount == 14 and not NS.IsSubscribed(subscribedAddon))
            allTab.scripts.OnClick(allTab)
            assert(window.content.cardCount == 20)
        """)

    def test_styled_blocks_are_validated_copied_and_searchable(self):
        self.lua.execute("""
            local db = {}
            start(db)
            assert(AddonGazette.Register("Next", source(1, {1})))
            start(db)
            local blocks = {
                { text="Neuer Filter", align="center", color="#FFD100", size=20, font="quest", underline=true },
                { text="Details", align="right", italic=true, italicFont="Media/Italic.ttf" },
            }
            local provider = source(2, function(after)
                assert(after == 1)
                return {{ id=2, version="2", blocks=blocks }}
            end)
            assert(AddonGazette.features.styledBlocks)
            blocks[2].italicFont = "../Other/Font.ttf"
            local ok, code = AddonGazette.Register("Next", provider)
            assert(not ok and code == "invalid_batch" and #NS.Releases("Next") == 1)
            blocks[2].italicFont = "Media/Italic.ttf"
            assert(AddonGazette.Register("Next", provider))
            blocks[1].align = "left"
            local release = NS.Search("neuer filter")[1].release
            assert(release.blocks[1].align == "center" and release.blocks[1].size == 20)
            assert(release.blocks[2].italicFont == "Interface/AddOns/Next/Media/Italic.ttf")
            assert(release.lines[1] == "Neuer Filter" and NS.Releases("Next")[2].lines[1] == "Change 1")
        """)

    def test_styled_catalog_blocks_apply_alignment_and_reset_on_navigation(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text(encoding="utf-8"))
        self.lua.execute("""
            function GetLocale() return "deDE" end
            local gameFont = {}
            function gameFont:GetFont() return "Standard.ttf", 12, "" end
            function gameFont:GetTextColor() return 1, 1, 1, 1 end
            GameFontHighlight, GameFontNormal, GameFontNormalLarge, GameFontBlack = gameFont, gameFont, gameFont, gameFont
            local create = CreateFrame
            function CreateFrame(kind, name, parent, template)
                local frame = create(kind, name, parent, template)
                frame.GetName = function() return name end
                if template == "TabSystemTopButtonTemplate" then
                    frame.Icon, frame.IconMask = frame:CreateTexture(), frame:CreateTexture()
                end
                if template == "ScrollFrameTemplate" then
                    frame.ScrollBar = { SetHideIfUnscrollable = function(self, value) self.hideIfUnscrollable = value end }
                end
                local createTexture = frame.CreateTexture
                frame.CreateTexture = function(self)
                    local texture = createTexture(self)
                    texture.SetSize = function(t, width, height) t.width, t.height = width, height end
                    texture.SetAllPoints = function(t, target) t.allPoints = target end
                    texture.SetTexture = function(t, asset) t.asset = asset; return true end
                    return texture
                end
                frame.GetFrameLevel = function() return 0 end
                frame.CreateLine = frame.CreateTexture
                frame.CreateFontString = function(self, _, _, font)
                    local label = self:CreateTexture()
                    label.font = font
                    label.GetStringHeight = function() return 14 end
                    label.GetWrappedWidth = function() return 100 end
                    label.SetJustifyH = function(label, align) label.align = align end
                    label.SetFont = function(label, path, size) label.path, label.size = path, size; return true end
                    label.SetTextColor = function(label, ...) label.color = {...} end
                    return label
                end
                if template == "LargeSideTabButtonTemplate" then frame.Icon = frame:CreateTexture() end
                return frame
            end
            NS.DB = {}
            start(NS.DB)
            assert(AddonGazette.Register("Next", source(1, function()
                return {{id=1, version="1", blocks={
                    {text="Centered", align="center", size=18, color="#FF8000", underline=true},
                    {text="Italic", align="right", italic=true, italicFont="Italic.ttf"},
                }}}
            end)))
            assert(AddonGazette.Register("Other", source(1, {1})))
        """)
        self.load(ADDON / "UI/Window.lua", "AddonGazette")
        self.lua.execute("""
            NS.Open("catalog")
            local window = AddonGazetteWindow
            local function clickRow(index)
                local row = window.content.cards[index]
                if not row or not row:IsShown() then row = window.content.buttons[index] end
                assert(row:IsShown())
                row.scripts.OnClick(row)
            end
            clickRow(1)
            local first, second
            for _, label in ipairs(window.content.labels) do
                if label.text == "Centered" then first = label end
                if label.text == "Italic" then second = label end
            end
            assert(first and first.align == "CENTER" and first.size == 18 and first.color[2] == 128/255)
            assert(first.underline:IsShown())
            assert(second and second.align == "RIGHT" and second.path == "Interface/AddOns/Next/Italic.ttf")
            window.back.scripts.OnClick(window.back)
            assert(not first.underline:IsShown())
            clickRow(2)
            assert(first.align == "LEFT" and first.path == "Standard.ttf" and first.color[2] == 1)
        """)

    def test_markdown_archive_supports_search_and_escapes_game_markup(self):
        self.lua.execute("""
            start({})
            local markdown = table.concat({
                "### Neu", "", "Ein **besserer** Filter", "für Quests.", "",
                "- Liste", "2. Nächster Punkt", "## |Hitem:1|hLink|h",
            }, string.char(10))
            assert(AddonGazette.features.markdown)
            assert(AddonGazette.Register("Next", source(1, function()
                return {{ id=1, version="1", markdown=markdown }}
            end)))
            local release = NS.Search("besserer filter")[1].release
            assert(#release.lines == 5)
            assert(release.lines[1] == "Neu" and release.blocks[1].size == 16)
            assert(release.lines[2] == "Ein besserer Filter für Quests.")
            assert(release.lines[3]:find("Liste", 1, true))
            assert(release.lines[4] == "2. Nächster Punkt")
            assert(NS.MarkdownText(release.blocks[5].markdown) == "||Hitem:1||hLink||h")
            assert(NS.MarkdownText(release.blocks[2].markdown):find("|cffffd100besserer|r", 1, true))
        """)

    def test_profile_updates_without_refetch_and_survives_reload(self):
        self.lua.execute("""
            local db = {}
            local provider = source(1, {1})
            start(db)
            provider.profile = {title="Next!", category="quests", description="Quest navigation",
                logo="Textures/QuestCompassUp.tga"}
            assert(AddonGazette.Register("Next", provider))
            assert(NS.Title("Next") == "Next!" and NS.Profile("Next").category == "quests")
            provider.profile.description = "Updated"
            assert(NS.Profile("Next").description == "Quest navigation")
            assert(AddonGazette.Register("Next", provider))
            assert(#calls == 1 and NS.Profile("Next").description == "Updated")
            provider.profile.logo = "../Other/Logo.tga"
            assert(not AddonGazette.Register("Next", provider))
            start(db)
            assert(NS.Profile("Next").logo == "Interface/AddOns/Next/Textures/QuestCompassUp.tga")
        """)

    def test_demo_has_twenty_addons_and_keeps_live_data_separate(self):
        demo = ADDON / "Dev/Demo.lua"
        self.assertTrue(demo.is_file(), "Gazette demo fixture is missing")
        self.load(demo, "AddonGazette")
        self.lua.execute("""
            local saved = {}
            start(saved)
            assert(AddonGazette.Register("Next", source(1, {1})))
            NS.SetSubscribed("Next", true)
            NS.ShowDemo(true)
            assert(NS.IsDemo() and #NS.Catalog() == 20 and #NS.News() > 0)
            local categories, markdown, styles, plain = {}, false, false, false
            for _, addon in ipairs(NS.Catalog()) do
                local category = NS.Profile(addon).category
                categories[category] = (categories[category] or 0) + 1
                local releases = NS.Releases(addon)
                assert(#releases == 3)
                for _, release in ipairs(releases) do
                    if not release.blocks then plain = true
                    elseif release.blocks[1].markdown then markdown = true
                    elseif release.blocks[1].align == "center" then styles = true end
                end
            end
            for _, name in ipairs({"quests", "combat", "interface", "utility", "other"}) do
                assert(categories[name] == 4)
            end
            assert(markdown and styles and plain and #NS.Search("vorschau") > 0)
            NS.MarkRead(NS.News())
            assert(#NS.News() == 0)
            assert(AddonGazette.Register("Other", source(1, {1})))
            assert(#NS.Catalog() == 20)
            NS.ShowDemo(false)
            assert(not NS.IsDemo() and #NS.Catalog() == 2)
            assert(NS.IsSubscribed("Next") and #NS.News() == 1 and saved.addons.Other)
            NS.ShowDemo(true)
            assert(#NS.News() > 0)
        """)

    def test_minimap_launcher_and_native_settings_share_saved_preferences(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text(encoding="utf-8"))
        self.lua.execute("""
            function GetLocale() return "enUS" end
            Minimap = CreateFrame("Frame")
            Minimap.GetFrameLevel = function() return 1 end
            NS.DB = {}
            Settings = {
                RegisterCanvasLayoutCategory = function(panel, title)
                    assert(title == "Addon Gazette")
                    return { panel = panel, GetID = function() return 42 end }
                end,
                RegisterAddOnCategory = function(category) settingsCategory = category end,
                OpenToCategory = function(id) openedCategory = id end,
            }
            local create = CreateFrame
            function CreateFrame(kind, name, parent, template)
                local object = create(kind, name, parent, template)
                object.CreateMaskTexture = object.CreateTexture
                object.GetChecked = function(self) return self.checked end
                object.SetChecked = function(self, value) self.checked = value end
                return object
            end
            NS.ToggleLive = function() openedGazette = true end
        """)
        launcher = ADDON / "UI/Launcher.lua"
        self.assertTrue(launcher.is_file(), "Gazette launcher is missing")
        self.load(launcher, "AddonGazette")
        self.lua.execute("""
            NS.SetupLauncher()
            local button = AddonGazetteMinimapButton
            assert(button:IsShown() and button.template == "MiniMapButtonTemplate")
            button.scripts.OnClick(button, "LeftButton")
            assert(openedGazette)
            button.scripts.OnClick(button, "RightButton")
            assert(openedCategory == 42)
            local panel = settingsCategory.panel
            panel.scripts.OnShow(panel)
            assert(panel.minimapToggle:GetChecked())
            panel.minimapToggle:SetChecked(false)
            panel.minimapToggle.scripts.OnClick(panel.minimapToggle)
            assert(NS.DB.hideMinimap and not button:IsShown())
        """)
