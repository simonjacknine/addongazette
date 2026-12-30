import os
import re
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "AddonGazette"


class GazetteTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime()
        self.lua.execute("""
            function GetLocale() return "deDE" end
            NS = {}
            calls = {}
            function source(top, entries)
                return {
                    schemaVersion = 1.1, currentReleaseId = top, currentVersion = tostring(top),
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
        self.load(ADDON / "Core/Localization.lua", "AddonGazette")
        self.load(ADDON / "Core/Database.lua", "AddonGazette")
        self.load(ADDON / "Core/Provider.lua", "AddonGazette")
        self.load(archive, "AddonGazette")
        self.load(ADDON / "Core/Search.lua", "AddonGazette")

    def load(self, file, addon):
        self.lua.execute(
            'local text, name = ...; assert(loadstring(text))(name, NS)',
            file.read_text(encoding="utf-8-sig"), addon,
        )

    def test_manifest_loads_all_runtime_files_in_order(self):
        manifest = (ADDON / "AddonGazette.toc").read_text(encoding="utf-8")
        self.assertIn("## IconTexture: Interface/AddOns/AddonGazette/Media/AddonGazette.tga", manifest.splitlines())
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
        self.lua.execute("""
            NS = {}
            function GetLocale() return "enUS" end
            function IsLoggedIn() return false end
            function InCombatLockdown() return false end
            Minimap=CreateFrame("Frame")
        """)
        for entry in entries:
            self.load(ADDON / entry, "AddonGazette")
        self.lua.execute("""
            assert(type(NS.StartArchive) == "function")
            assert(type(NS.PopulateDemo) == "function")
            assert(type(NS.Open) == "function")
            assert(type(NS.SetupLauncher) == "function")
            assert(type(NS.ToggleLive) == "function")
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_LOGIN")
            dispatch("PLAYER_ENTERING_WORLD",true,false)
            flush()
            SlashCmdList.ADDONGAZETTE("")
            local w=AddonGazetteWindow
            assert(w.portrait=="Interface/AddOns/AddonGazette/Media/AddonGazette.tga")
            assert(w.newsHeader:IsShown() and w.headline.text=="Welcome to Addon Gazette!")
            assert(not w.newsView:IsShown() and not w.approve:IsShown())
            assert(w.newsLogin:IsShown() and not w.newsLogin.check:IsShown())
            assert(w.newsLinks[1].text=="Read Gazette updates")
            assert(w.newsLinks[3].text=="Try the demo")
            assert(not NS.IsSubscribed("AddonGazette") and NS.NewsCount()==0)
            click(w.newsLinks[3])
            assert(NS.IsDemo() and #w.catalogList.items==20 and #NS.Search("preview")>0)
            assert(not w.newsHeader:IsShown())
            assert(not NS.Status("AddonGazette") and AddonGazette.GetStatus("AddonGazette").state=="ready")
            NS.UI.tabs[3].frame.activate(nil,"LeftButton",true)
            choose(w.dropdowns.kind,"Fixed")
            local fixes=NS.Search("",{kind="fixed"})
            assert(#fixes>0 and w.content.buttonCount==math.min(20,#fixes))
            click(w.content.buttons[1])
            assert(w.content.labels[1].text:len()>0)
            click(w.newsExit)
            assert(not NS.IsDemo() and NS.UI.state.view=="news" and NS.NewsCount()==0)
            click(w.newsLinks[1])
            assert(NS.UI.state.addon=="AddonGazette" and not NS.HasSubscriptions())
            click(w.back)
            assert(w.newsLinks[3]:IsShown())
            NS.Open("catalog")
            assert(w.content.cardCount==1)
            local card=w.content.cards[1]
            assert(card.addon=="AddonGazette" and card.label.text=="Addon Gazette")
            assert(card.info.text:find(AddonGazette.GetStatus(card.addon).currentVersion,1,true))
            assert(card.logo.asset==w.portrait)
            click(card.star)
            assert(NS.IsSubscribed("AddonGazette") and NS.NewsCount()==1)
            click(card)
            openMenu(w.subscribe)[1].action()
            assert(NS.IsMuted("AddonGazette") and not NS.AlertIds("AddonGazette"))
            NS.Open("news")
            assert(w.content.foldCount==1 and w.content.folds[1].title.text=="Addon Gazette")
            assert(w.newsHeader:IsShown() and w.headline.text==NS.NewsCaption(1,1))
            assert(openMenu(w.newsView)[3].text=="Collapse all" and w.content.folds[1].logo.asset==w.portrait)
            markAll(w)
            assert(NS.NewsCount()==0 and w.headline.text==NS.NewsCaption(0,0))
            assert(not NS.UI.state.filters.kind)
            dispatch("DISPLAY_SIZE_CHANGED")
            assert(w:GetWidth()==940 and w:GetHeight()==620)
        """)

    def test_gazette_registers_its_own_notes_and_preserves_read_state_across_locales(self):
        self.open_account()
        toc = (ADDON / "AddonGazette.toc").read_text()
        version = re.search(r"^## Version: (\S+)$", toc, re.MULTILINE)[1]
        major, minor, patch = map(int, version.split("."))
        release_id = major * 1_000_000 + minor * 1_000 + patch
        self.assertIn("## X-AddonGazette: 1", toc.splitlines())
        published = re.findall(r"^## \[(\d+\.\d+\.\d+)\] - ([\d-]+)$",
                               (ROOT / "CHANGELOG.md").read_text(), re.MULTILINE)
        self.assertEqual(published[0][0], version)
        for label, date in published:
            major, minor, patch = map(int, label.split("."))
            record = self.lua.globals().NS.GetRelease("AddonGazette", major * 1_000_000 + minor * 1_000 + patch)
            self.assertEqual((record.version, record.date), (label, date))
        self.lua.execute("""
            local name, version, id = "AddonGazette", ...
            local s = AddonGazette.GetStatus(name)
            assert(s.state=="ready" and s.currentVersion==version and s.archivedVersion==version)
            assert(s.current==id and s.importedCount==#NS.Releases(name) and s.currentLocale=="deDE")
            assert(NS.UnreadCount(name)==1)
            local profile = NS.Profile(name)
            assert(profile.category=="utility" and profile.author=="SimonJackNine")
            assert(#NS.Search("Tagesmeldungen",{addon=name,category="utility",kind="new"})>=1)
            assert(not NS.IsSubscribed(name) and NS.IsUnread(name,s.current))
            local messages={}
            function print(text) messages[#messages+1]=text end
            SlashCmdList.ADDONGAZETTE("check AddonGazette")
            assert(table.concat(messages):find("ready") and table.concat(messages):find(version,1,true))
            assert(table.concat(messages):find("API v1.1",1,true))
            NS.SetSubscribed(name,true)
            NS.SetMuted(name,true)
            NS.SetUnread(name,s.current,false)
            NS.DB.profiles[name].logo=133741 -- Existing profile from before the Gazette icon.
            for _,locale in ipairs({"deDE","frFR","enUS","deDE"}) do
                function GetLocale() return locale end
                start(NS.DB)
                assert(NS.RegisterGazette())
                assert(NS.Profile(name).logo=="Interface/AddOns/AddonGazette/Media/AddonGazette.tga")
                local status=AddonGazette.GetStatus(name)
                local expected=locale=="deDE" and "deDE" or "enUS"
                assert(status.importedCount==0 and status.archivedLocale==expected)
                assert(#NS.Releases(name)==s.importedCount and NS.IsSubscribed(name) and NS.IsMuted(name))
                assert(not NS.IsUnread(name,s.current) and NS.NewsCount()==0)
                assert(#NS.Search(expected=="deDE" and "Tagesmeldungen" or "Daily News",{addon=name})>=1)
            end
        """, version, release_id)

    def test_gazette_upgrade_keeps_the_read_first_release_and_announces_grouped_news(self):
        self.open_account()
        self.lua.execute("""
            local name="AddonGazette"
            local saved={subscriptions={[name]=true},latestOnly=true,pageSize=10}
            start(saved)
            local old=source(1000000,function()
                return {{id=1000000,version="1.0.0",locale="deDE",lines={"Published 1.0.0"}}}
            end)
            old.currentVersion="1.0.0"
            assert(AddonGazette.Register(name,old))
            NS.SetUnread(name,1000000,false)
            start(saved)
            assert(NS.RegisterGazette())
            assert(NS.UnreadCount(name)==#NS.Releases(name)-1 and not NS.IsUnread(name,1000000),
                "an existing 1.0.0 installation did not receive new release notes")
            assert(NS.IsUnread(name,1001000) and NS.GetRelease(name,1001000).version=="1.1.0")
            assert(NS.Releases(name,true)[1].version==AddonGazette.GetStatus(name).currentVersion)
            assert(NS.DB.newsLayout=="automatic")
            assert(NS.GetRelease(name,1000000).lines[1]=="Published 1.0.0")
            assert(NS.DB.pageSize==10 and AddonGazette.apiVersion==1 and AddonGazette.apiMinorVersion==1)
        """)

    def test_gazette_120_replaces_the_package_announcement_without_new_unread_notes(self):
        self.load(ADDON / "GazetteProvider.lua", "AddonGazette")
        self.lua.execute("""
            local name,id="AddonGazette",1002000
            for _,locale in ipairs({"enUS","deDE"}) do
                function GetLocale() return locale end
                local saved={subscriptions={[name]=true}}
                start(saved)
                assert(NS.RegisterGazette())
                local release=NS.GetRelease(name,id)
                local title,first=release.headline,release.lines[1]
                assert(title:find("Retail") and title:find("Classic"))
                for _,client in ipairs({"Retail","Classic Era","Hardcore","Burning Crusade Classic Anniversary",
                                        "Mists of Pandaria Classic","WoW Forever"}) do
                    assert(first:find(client,1,true))
                end
                for _,unread in ipairs({true,false}) do
                    local cached=NS.GetRelease(name,id)
                    cached.date="2026-12-14"
                    if unread then
                        cached.headline=locale=="deDE" and "Ein Paket für fünf WoW-Clients" or "One package for five WoW clients"
                    end
                    cached.lines,cached.kinds={"ZIP"},{"added"}
                    cached.importedOn="2026-12-14"
                    NS.SetUnread(name,id,unread)
                    start(saved)
                    assert(NS.RegisterGazette())
                    local updated=NS.GetRelease(name,id)
                    assert(updated.headline==title and updated.lines[1]==first and updated.kinds[1]=="added")
                    assert(updated.date=="2026-12-15" and updated.importedOn=="2026-12-14" and updated.locale==locale)
                    assert(NS.IsUnread(name,id)==unread and AddonGazette.GetStatus(name).importedCount==0)
                    start(saved)
                    assert(NS.RegisterGazette() and AddonGazette.GetStatus(name).lastAction=="cached")
                end
            end
        """)

    def test_api_preview_does_not_hide_the_live_clients_update(self):
        self.load(ADDON / "GazetteProvider.lua", "AddonGazette")
        self.lua.execute("""
            for _, locale in ipairs({"enUS","deDE"}) do
                function GetLocale() return locale end
                local name="AddonGazette"
                local saved={subscriptions={[name]=true}}
                start(saved)
                assert(NS.RegisterGazette())
                local archive=saved.addons[name]
                local previous=archive.releases[1001001]
                local current=archive.releases[1002000]
                -- The local API preview shipped 1.1.1 notes under a provisional ID.
                for id in pairs(archive.releases) do
                    if id > 1002000 then archive.releases[id]=nil end
                end
                previous.id,previous.version=1002000,"1.2.0"
                archive.releases[1002000],archive.releases[1001001]=previous,nil
                archive.unread={}
                start(saved)
                assert(NS.RegisterGazette())
                assert(NS.GetRelease(name,1002000).headline==current.headline)
                assert(NS.GetRelease(name,1001001).version=="1.1.1")
                assert(not NS.IsUnread(name,1001001) and NS.IsUnread(name,1002000))
                for _,release in ipairs(NS.Releases(name)) do
                    if release.id>1002000 then assert(NS.IsUnread(name,release.id)) end
                end
                NS.MarkRead(NS.News(),false)
                start(saved)
                assert(NS.RegisterGazette() and NS.NewsCount()==0)
            end
        """)

    def test_gazette_keeps_all_external_queue_slots_and_one_catalog_entry(self):
        self.lua.execute("""
            AddonGazettePendingV1 = {}
            for i=1,256 do
                AddonGazettePendingV1[i]={"External"..i,source(1,{1})}
            end
            C_AddOns={
                GetNumAddOns=function() return 1 end,
                GetAddOnInfo=function(i) return "AddonGazette","Addon Gazette" end,
                GetAddOnMetadata=function(i,key) if key=="X-AddonGazette" then return "1" end end,
            }
        """)
        self.open_account()
        self.lua.execute("""
            local queue=AddonGazette.GetQueueStatus()
            assert(queue.registered==256 and queue.failed==0 and not queue.overflow)
            assert(AddonGazette.GetStatus("External256").state=="ready")
            assert(AddonGazette.GetStatus("AddonGazette").state=="ready")
            local count=0
            for _,name in ipairs(NS.Catalog()) do
                if name=="AddonGazette" then count=count+1 end
            end
            assert(count==1)
        """)

    def load_window(self):
        self.load(ADDON / "Core/SettingsText.lua", "AddonGazette")
        for module in ("Navigation", "Compat", "PatchNotes", "Catalog", "NewsList", "DailyNews", "Search",
                       "Opening", "Window"):
            self.load(ADDON / f"UI/{module}.lua", "AddonGazette")

    def open_ui(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text())
        self.lua.execute("""
            function GetLocale() return "deDE" end
            NS.DB = {subscriptions={Next=true, Late=true}}
            start(NS.DB)
            local ids = {}
            for n=1,40 do ids[n]=n end
            assert(AddonGazette.Register("Next",source(40, ids)))
        """)
        self.load_window()
        self.lua.execute('NS.Open("news"); w=AddonGazetteWindow')

    def load_account(self):
        self.lua.execute((ROOT / "tests/wow_mock.lua").read_text())
        self.lua.execute("""
            NS = {}
            function IsLoggedIn() return false end
            function InCombatLockdown() return combat end
            Settings = {
                RegisterCanvasLayoutCategory=function(p) panel=p return p end,
                RegisterAddOnCategory=function() end,
            }
            AddonGazetteDB={subscriptions={One=true}}
            function versions(n)
                local ids={}
                for i=1,n do ids[i]=i end
                return source(n,ids)
            end
        """)
        for entry in (ADDON / "AddonGazette.toc").read_text().splitlines():
            if entry.endswith(".lua"):
                self.load(ADDON / entry, "AddonGazette")

    def open_account(self):
        self.load_account()
        self.lua.execute("""
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_LOGIN")
            dispatch("PLAYER_ENTERING_WORLD",true,false)
            assert(AddonGazette.Register("One",versions(24)))
            flush()
            NS.Open("news")
            w=AddonGazetteWindow
            panel.scripts.OnShow(panel)
            function clean()
                click(panel.clean)
                click(panel.clean)
                flush()
            end
        """)

    def test_demo_and_search_reset_restore_visible_filter_labels(self):
        self.open_account()
        self.lua.execute("""
            local menus = w.dropdowns
            local function defaults()
                assert(not next(NS.UI.state.filters) and w.search:GetText()=="")
                assert(menus.addon:GetText()=="Alle Addons", menus.addon:GetText())
                assert(menus.category:GetText()=="Alle Kategorien")
                assert(menus.kind:GetText()=="Alle Änderungen")
                assert(menus.sort:GetText()=="Addon-Name")
            end
            NS.Open("search")
            choose(menus.addon,"One")
            assert(menus.addon:GetText()=="One")
            SlashCmdList.ADDONGAZETTE("demo")
            NS.Open("search")
            defaults()
            local function selectFilters()
                typeText(w.search,"Quest")
                choose(menus.addon,"Quest Atlas")
                choose(menus.category,"Quests & Leveln")
                choose(menus.kind,"Behoben")
                choose(menus.sort,"Datum")
                assert(menus.addon:GetText()=="Quest Atlas" and menus.kind:GetText()=="Behoben")
            end
            selectFilters()
            for _,control in ipairs(w.searchControls) do
                if control:GetText()=="Zurücksetzen" then click(control) end
            end
            defaults()
            selectFilters()
            click(w.exitDemo)
            NS.Open("search")
            defaults()
            assert(not NS.IsDemo() and menus.addon.options.One and not menus.addon.options["Quest Atlas"])
        """)

    def test_every_setting_and_layout_choice_explains_itself_in_the_client_language(self):
        labels = {
            "enUS": "Archive", "enGB": "Archive", "deDE": "Archiv",
            "esES": "Archivo", "esMX": "Archivo", "frFR": "Archives",
            "itIT": "Archivio", "ptBR": "Arquivo", "ptPT": "Arquivo",
            "ruRU": "Архив", "koKR": "보관함", "jaJP": "アーカイブ",
            "zhCN": "存档", "zhTW": "封存", "trTR": "Arşiv", "xxXX": "Archive",
        }
        for locale, heading in labels.items():
            with self.subTest(locale=locale):
                self.lua.execute("local lc=...; function GetLocale() return lc end", locale)
                self.open_account()
                self.lua.execute("""
                    local locale,heading=...
                    local function hover(button)
                        assert(button.scripts.OnEnter and button.scripts.OnLeave, "missing option help")
                        button.scripts.OnEnter(button)
                        assert(GameTooltip:IsOwned(button) and #GameTooltip.title>0)
                        local text=table.concat(GameTooltip.lines," ")
                        assert(#text>0 and not text:find("%%d"))
                        button.scripts.OnLeave(button)
                        assert(not GameTooltip:IsOwned(button))
                        return text
                    end
                    local found=false
                    for _,label in ipairs(panel.fontStrings) do
                        if label.text==heading then found=true end
                    end
                    assert(found,locale.." archive heading")
                    local described,checks,choices={},0,0
                    for _,button in ipairs(panel.children) do
                        local text=hover(button)
                        assert(not described[text], "duplicate explanation")
                        described[text]=true
                        if button.label then
                            checks=checks+1
                            assert(button.hitInsets and button.hitInsets[2]<-5,"label cannot be hovered")
                        end
                    end
                    assert(#panel.children==18 and checks==8)
                    click(panel.erase)
                    assert(panel.confirmErase:IsShown() and panel.cancel:IsShown())
                    assert(panel.cleanupMessage:GetText():find("/reload",1,true))
                    click(panel.cancel)
                    local animation=assert(panel.openingAnimation)
                    local modes=0
                    for label in pairs(animation.options) do
                        animation.tooltips[label](GameTooltip)
                        assert(GameTooltip.title==label and #GameTooltip.description>0)
                        assert(not described[GameTooltip.description])
                        described[GameTooltip.description]=true
                        modes=modes+1
                    end
                    assert(modes==3)
                    for _,mode in ipairs({"login","always","never"}) do
                        local label=NS.SettingsText[mode].label
                        choose(animation,label)
                        assert(NS.DB.openingAnimation==mode and animation:GetText()==label)
                        assert(not NS.DB.autoOpen)
                    end
                    local archive=hover(panel.clean)
                    assert(archive:find("20",1,true), locale.." manual retention")
                    local automatic=assert(NS.SettingsText.autoClean)
                    assert(automatic.tip:find("/reload",1,true) and NS.SettingsText.retention:find("20",1,true))
                    click(panel.clean)
                    assert(panel.preview==4 and panel.clean.text:find("4",1,true))
                    local confirm=hover(panel.clean)
                    assert(confirm~=archive and confirm:find("20",1,true), locale.." confirmation help")
                    click(panel.cancel)
                    assert(panel.preview==nil and #NS.Releases("One")==24)
                    for label in pairs(panel.newsLayout.options) do
                        local describe=assert(panel.newsLayout.tooltips[label],label)
                        describe(GameTooltip)
                        assert(GameTooltip.title==label and #GameTooltip.description>0)
                        assert(not described[GameTooltip.description])
                        described[GameTooltip.description]=true
                        choices=choices+1
                    end
                    local login=w.newsLogin
                    local modes=openMenu(w.newsView)
                    assert(choices==4 and #modes==4)
                    assert(w.newsView:GetText()==NS.SettingsText.view.."  ·  "..modes[4].text)
                    assert(hover(w.newsView)==NS.SettingsText.automatic.tip)
                    for _,mode in ipairs(modes) do
                        assert(panel.newsLayout.options[mode.text] and mode.checked~=nil)
                        mode.tooltip(GameTooltip)
                        assert(GameTooltip.title==mode.text and described[GameTooltip.description])
                    end
                    assert(login:IsShown() and login:GetText()==NS.SettingsText.shortLogin)
                    assert(not login.template and not login.check:IsShown())
                    assert(login:GetWidth()>login.label:GetStringWidth())
                    assert(hover(login)==NS.SettingsText.autoOpen.tip and GameTooltip.title==NS.SettingsText.shortLogin)
                    assert(GameTooltip.description:find("/reload",1,true))
                    local text=NS.SettingsText
                    assert(hover(w.fontSize.plus)==text.sizeControls:format("14"))
                    assert(GameTooltip.title==text.fontSize.label:format(14))
                    UIParent.width=792
                    dispatch("DISPLAY_SIZE_CHANGED")
                    assert(hover(w.windowScale.value)==text.sizeControls:format("100%").." "..text.fittedScale:format(75))
                    assert(GameTooltip.title==text.scale.label:format(100))
                    if locale=="enUS" then englishHelp=described
                    else
                        for text in pairs(described) do
                            local fallback=locale=="enGB" or locale=="xxXX"
                            assert((englishHelp[text]==true)==fallback,locale.." unexpected language: "..text)
                        end
                    end
                """, locale, heading)

    def test_account_erasure_requires_separate_confirmation_and_excludes_combat_and_demo(self):
        self.open_account()
        self.lua.execute("""
            local function intact()
                assert(#NS.Releases("One")==24 and NS.IsSubscribed("One"))
                assert(panel.clean:IsShown() and panel.erase:IsShown())
                assert(not panel.confirmErase:IsShown() and not panel.cancel:IsShown())
            end
            intact()
            click(panel.clean)
            assert(panel.preview==4 and not panel.erase:IsShown())
            click(panel.cancel)
            click(panel.erase)
            assert(not panel.clean:IsShown() and not panel.erase:IsShown())
            assert(panel.confirmErase.point[2]==panel.clean)
            assert(panel.confirmErase:GetText()=="Endgültig löschen")
            click(panel.cancel)
            panel.confirmErase.scripts.OnClick()
            intact()
            click(panel.erase)
            panel:Hide()
            panel:Show()
            intact()
            click(panel.erase)
            combat=true
            click(panel.confirmErase)
            intact()
            click(panel.erase)
            intact()
            combat=false
            click(panel.erase)
            dispatch("PLAYER_REGEN_DISABLED")
            dispatch("PLAYER_REGEN_ENABLED")
            intact()
            click(panel.erase)
            SlashCmdList.ADDONGAZETTE("demo")
            assert(not panel.erase:IsEnabled() and not panel.confirmErase:IsShown())
            panel.erase.scripts.OnClick()
            panel.confirmErase.scripts.OnClick()
            assert(not NS.EraseAccount())
            click(w.exitDemo)
            intact()
        """)

    def test_account_erasure_clears_entire_archive_and_blocks_import_until_reload(self):
        self.lua.execute('AddonGazettePendingV1={{"Queued",source(1,{1})}}')
        self.open_account()
        self.lua.execute("""
            local saved, receiver = AddonGazetteDB, AddonGazette
            assert(receiver.GetQueueStatus().registered==1)
            saved.legacyData={private="stale"}
            saved.minimapAngle,saved.windowX,saved.windowY=91,0.2,0.3
            saved.scale,saved.fontSize,saved.chat=0.8,18,true
            NS.SetMuted("One",true)
            markAll(w)
            assert(NS.CanUndo() and NS.Profile("AddonGazette"))
            NS.Open("search")
            typeText(w.search,"One")
            assert(NS.searchCache and w.content.buttonCount>0)
            click(w.content.buttons[1])
            assert(NS.UI.state.releaseId)
            click(panel.erase)
            click(panel.confirmErase)
            flush()
            assert(AddonGazetteDB==saved and NS.DB==saved and AddonGazette==receiver)
            for _,key in ipairs({"legacyData","minimapAngle","windowX","windowY","chat","welcomed"}) do
                assert(not saved[key],key)
            end
            for _,key in ipairs({"addons","muted","profiles","subscriptions"}) do
                assert(not next(saved[key]),key)
            end
            assert(saved.scale==1 and saved.fontSize==14 and saved.firstOpeningPending)
            assert(receiver.GetQueueStatus().registered==0 and not NS.Status("One"))
            assert(receiver.GetStatus("AddonGazette").state=="unknown")
            assert(not NS.CanUndo() and not NS.searchCache and not w.historyUnread)
            assert(NS.UI.state.view=="news" and not NS.UI.state.addon and not NS.UI.state.releaseId)
            assert(w.search:GetText()=="" and panel.cleanupMessage:GetText()==NS.SettingsText.erased)
            assert(w.content.labels[1].text==NS.SettingsText.erased)
            local n=#calls
            local ok,err=receiver.Register("Late",versions(2))
            assert(not ok and err=="archive_reset" and #calls==n)
            assert(not next(saved.addons) and receiver.GetStatus("Late").state=="unknown")
            SlashCmdList.ADDONGAZETTE("demo")
            assert(NS.IsDemo() and #NS.Catalog()>0)
            SlashCmdList.ADDONGAZETTE("")
            assert(not NS.IsDemo() and not next(saved.addons))
            start(saved,{{"Late",versions(2)}})
            assert(#NS.Releases("Late")==2 and #calls==n+1)
            assert(not NS.IsSubscribed("Late") and NS.RegisterGazette())
        """)

    def test_account_erasure_works_before_first_open_and_drops_pending_alerts(self):
        self.load_account()
        self.lua.execute("""
            AddonGazetteDB.autoOpen,AddonGazetteDB.chat,AddonGazetteDB.sound=true,true,true
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_ENTERING_WORLD",true,false)
            assert(AddonGazette.Register("One",versions(2)))
            assert(not NS.UI.window)
            click(panel.erase)
            click(panel.confirmErase)
            flush()
            assert(not NS.UI.window and not next(AddonGazetteDB.addons))
            assert(not NS.DB.autoOpen and not NS.DB.chat and not NS.DB.sound)
        """)

    def test_archive_tooltip_covers_deferred_cleanup_protected_notes_and_confirmation(self):
        self.open_account()
        self.lua.execute("""
            local auto
            for _,button in ipairs(panel.children) do
                if button.label and button.label.text:find("20") then auto=button end
            end
            assert(auto and auto.scripts.OnEnter, "missing retention explanation")
            auto.scripts.OnEnter(auto)
            local text=table.concat(GameTooltip.lines," ")
            for _,term in ipairs({"20","/reload","dauerhaft","installierte","ungelesene","Rückgängig"}) do
                assert(text:find(term,1,true),term)
            end
            auto:SetChecked(true)
            click(auto)
            assert(NS.DB.autoClean and #NS.Releases("One")==24,"enabling must not delete immediately")
            auto.scripts.OnLeave(auto)
            panel.clean.scripts.OnEnter(panel.clean)
            local preview=GameTooltip.title
            click(panel.clean)
            assert(panel.preview==4 and GameTooltip.title~=preview and GameTooltip.title:find("4"))
            assert(#NS.Releases("One")==24)
            panel.cancel.scripts.OnEnter(panel.cancel)
            panel.clean.scripts.OnLeave(panel.clean)
            assert(GameTooltip:IsOwned(panel.cancel),"hid another control's tooltip")
            click(panel.cancel)
            assert(not GameTooltip:IsOwned(panel.cancel) and #NS.Releases("One")==24)
            NS.ShowDemo(true)
            assert(auto.motionWhenDisabled and panel.clean.motionWhenDisabled)
            auto.scripts.OnEnter(auto)
            assert(table.concat(GameTooltip.lines," "):find("Demo"))
        """)

    def test_demo_cancels_and_blocks_live_cleanup(self):
        self.open_account()
        self.lua.execute("""
            click(panel.clean)
            SlashCmdList.ADDONGAZETTE("demo")
            clean()
            assert(NS.DB.addons.One.releases[1], "demo deleted live notes")
            assert(not panel.clean:IsEnabled() and not panel.cancel:IsShown())
            assert(NS.Prune(20)==0)
            click(w.exitDemo)
            assert(panel.clean:IsEnabled())
            click(panel.clean)
            assert(#NS.Releases("One")==24 and panel.cancel:IsShown())
        """)

    def test_cleanup_reconfirms_changed_ids_even_at_same_count(self):
        self.open_account()
        self.lua.execute("""
            start(NS.DB)
            click(panel.clean)
            assert(panel.preview==4)
            assert(AddonGazette.Register("One",versions(1)))
            assert(AddonGazette.Register("Other",versions(21)))
            flush()
            click(panel.clean)
            assert(#NS.Releases("Other")==21 and #NS.Releases("One")==24,
                "same-size replacement was deleted without preview")
            assert(panel.cancel:IsShown())
            click(panel.clean)
            assert(#NS.Releases("Other")==20 and #NS.Releases("One")==21)
            assert(NS.DB.addons.One.releases[1] and not NS.DB.addons.Other.releases[1])
        """)

    def test_cleanup_protects_the_whole_last_confirmation_only(self):
        self.open_account()
        self.lua.execute("""
            NS.SetUnread("One",1,true)
            NS.Open("news")
            markAll(w)
            clean()
            click(w.undo)
            assert(NS.IsUnread("One",1) and NS.IsUnread("One",24), "partial undo")
            assert(#NS.Releases("One")==21)
            markAll(w)
            NS.SetUnread("One",24,true)
            NS.Open("news")
            markAll(w)
            clean()
            assert(not NS.DB.addons.One.releases[1], "replaced undo still protected")
            click(w.undo)
            assert(NS.IsUnread("One",24))
        """)

    def test_deleted_detail_returns_to_search_after_reopening(self):
        self.open_account()
        self.lua.execute("""
            NS.Open("search")
            typeText(w.search,"change 1")
            click(w.content.buttons[w.content.buttonCount])
            assert(w.back:IsShown())
            NS.Toggle()
            clean()
            NS.Toggle()
            assert(w.search:IsShown() and w.search:GetText()=="change 1", "stale detail")
            assert(w.content.buttonCount==10 and not hasPanelButton(w.content))
        """)

    def test_back_skips_deleted_search_hit_under_overview(self):
        self.open_account()
        self.lua.execute("""
            NS.Open("search")
            choose(w.dropdowns.addon,"One")
            typeText(w.search,"change")
            click(w.next)
            click(w.content.buttons[1])
            click(w.overview)
            clean()
            click(w.back)
            assert(w.search:IsShown() and w.content.buttonCount==20, "history restored a removed hit")
            assert(not w.next:IsShown())
        """)

    def test_auto_open_waits_for_real_login_and_only_opens_once(self):
        self.load_account()
        self.lua.execute("""
            AddonGazetteDB.autoOpen=true
            AddonGazetteDB.openingAnimation="login"
            AddonGazettePendingV1={{"One",versions(1)}}
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_LOGIN")
            flush()
            assert(not NS.IsOpen(), "PLAYER_LOGIN alone cannot distinguish a reload")
            dispatch("PLAYER_ENTERING_WORLD",true,false)
            flush()
            assert(NS.IsOpen() and NS.UI.state.view=="news" and NS.NewsCount()==1)
            assert(AddonGazetteWindow.opening:IsShown())
            NS.Toggle()
            dispatch("PLAYER_ENTERING_WORLD",false,false)
            NS.SetSubscribed("Late",true)
            assert(AddonGazette.Register("Late",versions(1)))
            flush()
            assert(not NS.IsOpen() and NS.NewsCount()==2)
            mockTime=mockTime+10
            NS.Open()
            assert(not AddonGazetteWindow.opening:IsShown())
        """)

    def test_reload_imports_new_releases_without_opening_and_keeps_alerts(self):
        self.load_account()
        self.lua.execute("""
            local db=AddonGazetteDB
            db.autoOpen,db.chat,db.sound=true,true,true
            Minimap=CreateFrame("Frame")
            db.addons={One={releases={[1]={id=1,version="1",lines={"read"}}},unread={}}}
            AddonGazettePendingV1={{"One",source(3,{2,3})}}
            local sounds,messages=0,0
            SOUNDKIT={MAP_PING=1}
            function PlaySound() sounds=sounds+1 end
            function print(line) messages=messages+1 end
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_LOGIN")
            dispatch("PLAYER_ENTERING_WORLD",false,true)
            flush()
            assert(not NS.IsOpen() and db.autoOpen, "reload reopened Gazette or changed the preference")
            assert(calls[1]==1 and AddonGazette.GetStatus("One").importedCount==2)
            assert(NS.NewsCount()==2 and not NS.IsUnread("One",1))
            assert(NS.IsUnread("One",2) and NS.IsUnread("One",3))
            assert(AddonGazetteMinimapButton.badge.text=="2" and sounds==1 and messages==1)
            SlashCmdList.ADDONGAZETTE("")
            assert(NS.IsOpen() and NS.Feed()[1].release.version=="3")
        """)

    def test_reload_with_cached_unread_and_late_import_stays_closed_after_combat(self):
        self.load_account()
        self.lua.execute("""
            combat=true
            AddonGazetteDB.autoOpen=true
            AddonGazetteDB.addons={One={releases={[1]={id=1,version="1",lines={"cached"}}},unread={[1]=true}}}
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_LOGIN")
            assert(AddonGazette.Register("One",versions(1)))
            flush()
            dispatch("PLAYER_ENTERING_WORLD",false,true)
            flush()
            combat=false
            dispatch("PLAYER_REGEN_ENABLED")
            assert(not NS.IsOpen() and NS.NewsCount()==1 and #calls==0, "cached news reopened after reload")
            dispatch("PLAYER_ENTERING_WORLD",false,false)
            NS.SetSubscribed("Late",true)
            assert(AddonGazette.Register("Late",versions(1)))
            flush()
            assert(not NS.IsOpen() and NS.NewsCount()==2 and AddonGazetteDB.autoOpen)
        """)

    def test_combat_end_does_not_announce_a_manual_subscription(self):
        self.open_account()
        self.lua.execute("""
            local sounds, messages=0,0
            SOUNDKIT={MAP_PING=1}
            function PlaySound() sounds=sounds+1 end
            function print() messages=messages+1 end
            NS.SetOption("autoOpen",true)
            NS.SetOption("chat",true)
            NS.SetOption("sound",true)
            assert(AddonGazette.Register("B",versions(1)))
            flush()
            NS.Open("catalog")
            typeText(w.catalogSearch,"B")
            assert(w.content.cards[1].addon=="B")
            click(w.content.cards[1].star)
            assert(NS.IsSubscribed("B"))
            NS.Toggle()
            dispatch("PLAYER_REGEN_ENABLED")
            assert(not NS.IsOpen() and sounds==0 and messages==0, "unexpected combat-end alert")
            assert(AddonGazette.Register("Unrelated",versions(1)))
            flush()
            assert(not NS.IsOpen() and sounds==0 and messages==0)
            NS.SetSubscribed("Late",true)
            assert(AddonGazette.Register("Late",versions(1)))
            flush()
            assert(NS.IsOpen() and sounds==1 and messages==1)
        """)

    def test_deferred_alerts_recheck_only_the_original_unread_ids(self):
        self.open_account()
        self.lua.execute("""
            combat=true
            NS.SetOption("autoOpen",true)
            NS.Toggle()
            for _,name in ipairs({"Read","Muted","Paused"}) do
                NS.SetSubscribed(name,true)
                assert(AddonGazette.Register(name,versions(2)))
            end
            flush()
            NS.SetUnread("Read",2,false)
            NS.SetUnread("Read",1,true)
            NS.SetMuted("Muted",true)
            NS.SetSubscribed("Paused",false)
            combat=false
            dispatch("PLAYER_REGEN_ENABLED")
            assert(not NS.IsOpen(), "alert included an unrelated unread ID")
            NS.SetMuted("Muted",false)
            dispatch("PLAYER_REGEN_ENABLED")
            assert(not NS.IsOpen())
        """)

    def test_search_disables_obsolete_hits_until_the_new_results_render(self):
        self.open_account()
        self.lua.execute("""
            NS.Open("search")
            typeText(w.search,"change")
            click(w.next)
            local hit=w.content.buttons[1]
            w.search:SetText("change 24")
            w.search.scripts.OnTextChanged(w.search,true)
            assert(hit:IsEnabled()==false, "obsolete search hit still clickable")
            flush()
            assert(hit:IsEnabled() and w.content.buttonCount==1)
            click(hit)
            assert(w.content.labels[w.content.labelCount].text:find("24",1,true))
            click(w.back)
            assert(w.search:GetText()=="change 24" and w.content.buttonCount==1)
        """)

    def test_catalog_disables_obsolete_stars_while_filtering(self):
        self.open_account()
        self.lua.execute("""
            assert(AddonGazette.Register("Two",versions(1)))
            NS.Open("catalog")
            flush()
            local card=w.content.cards[1]
            w.catalogSearch:SetText("Two")
            w.catalogSearch.scripts.OnTextChanged(w.catalogSearch,true)
            assert(card:IsEnabled()==false and card.star:IsEnabled()==false, "old catalog still active")
            flush()
            assert(card:IsEnabled() and card.star:IsEnabled() and card.addon=="Two")
            click(card.star)
            assert(NS.IsSubscribed("Two") and NS.IsSubscribed("One"))
        """)

    def test_title_bar_and_settings_share_sizes_and_refresh_hovered_values(self):
        self.open_account()
        self.lua.execute("""
            local font,scale=w.fontSize,w.windowScale
            local text=NS.SettingsText
            local function option(title)
                for _,button in ipairs(panel.children) do
                    if button:GetText()==title then return button end
                end
                error("Missing option "..title)
            end
            local fontOption=option(text.fontSize.label:format(14))
            local scaleOption=option(text.scale.label:format(100))
            font.plus.scripts.OnEnter(font.plus)
            click(font.plus)
            assert(fontOption:GetText()==text.fontSize.label:format(16))
            assert(GameTooltip:IsOwned(font.plus) and GameTooltip.title==fontOption:GetText())
            font.plus.scripts.OnLeave(font.plus)
            click(scale.plus)
            assert(scaleOption:GetText()==text.scale.label:format(110))
            click(fontOption)
            click(scaleOption)
            assert(font.value:GetText()=="Aa 18" and not font.plus:IsEnabled())
            assert(scale.value:GetText()=="120%" and not scale.plus:IsEnabled())
            click(fontOption)
            click(scaleOption)
            assert(font.value:GetText()=="Aa 10" and not font.minus:IsEnabled())
            click(fontOption)
            assert(font.value:GetText()=="Aa 12" and font.minus:IsEnabled())
            click(font.value)
            assert(fontOption:GetText()==text.fontSize.label:format(14))
            assert(scale.value:GetText()=="80%" and not scale.minus:IsEnabled())
            assert(NS.NewsCount()==1 and not NS.CanUndo())
        """)

    def test_smaller_saved_sizes_survive_load_and_invalid_sizes_reset(self):
        self.lua.execute("""
            for _,size in ipairs({10,12}) do
                start({fontSize=size})
                assert(NS.DB.fontSize==size)
            end
            start({fontSize=8})
            assert(NS.DB.fontSize==14)
        """)

    def test_temporary_position_survives_refresh_until_close_or_center(self):
        self.open_account()
        self.lua.execute("""
            NS.SetOption("forgetPosition",true)
            local function drag()
                w.scripts.OnDragStart(w)
                w.cx,w.cy=1200,675
                w:SetPoint("CENTER",UIParent,"CENTER",240,135)
                w.scripts.OnDragStop(w)
            end
            drag()
            assert(AddonGazette.Register("Two",versions(1)))
            flush()
            NS.SetOption("fontSize",16)
            assert(w.point[4]==240 and w.point[5]==135, "refresh reset the drag")
            assert(not NS.DB.windowX and not NS.DB.windowY)
            NS.CenterWindow()
            assert(w.point[4]==-26 and w.point[5]==0)
            drag()
            NS.Toggle()
            NS.Toggle()
            assert(w.point[4]==-26 and w.point[5]==0)
        """)

    def test_rebound_cards_drop_old_tooltips_and_pending_clicks(self):
        self.open_account()
        self.lua.execute("""
            NS.Open("catalog")
            local card=w.content.cards[1]
            local star=card.star
            star.scripts.OnEnter(star)
            if star.scripts.OnMouseDown then star.scripts.OnMouseDown(star,"LeftButton") end
            assert(AddonGazette.Register("Aardvark",versions(1)))
            flush()
            assert(card.addon=="Aardvark" and not GameTooltip:IsOwned(star), "stale star tooltip")
            click(star)
            assert(not NS.IsSubscribed("Aardvark") and NS.IsSubscribed("One"), "retargeted subscription")
            star.scripts.OnMouseDown(star,"LeftButton")
            click(star)
            assert(NS.IsSubscribed("Aardvark"))
            card.scripts.OnEnter(card)
            card.scripts.OnMouseDown(card,"LeftButton")
            assert(AddonGazette.Register("Aaa",versions(1)))
            flush()
            click(card)
            assert(not GameTooltip:IsOwned(card) and not w.back:IsShown())
        """)

    def test_rebound_news_buttons_cannot_acknowledge_new_arrivals(self):
        self.open_account()
        self.lua.execute("""
            local more=w.content.folds[1].more
            local old=openMenu(more)[1]
            MenuUtil.current=nil
            for _,button in ipairs({more,w.approve}) do
                if button.scripts.OnMouseDown then button.scripts.OnMouseDown(button,"LeftButton") end
            end
            NS.SetSubscribed("Aardvark",true)
            assert(AddonGazette.Register("Aardvark",versions(1)))
            flush()
            click(more)
            click(w.approve)
            old.action()
            assert(not MenuUtil.current and NS.NewsCount()==2, "click acknowledged a different release")
            openMenu(more)[1].action()
            assert(NS.NewsCount()==1 and NS.IsUnread("One",24))
        """)

    def test_downgrade_restores_only_missing_installed_notes_as_read(self):
        self.open_account()
        self.lua.execute("""
            local db=NS.DB
            NS.SetUnread("One",2,true)
            clean()
            assert(not db.addons.One.releases[3])
            local retained=db.addons.One.releases[2]
            db.autoClean=true
            start(db)
            assert(AddonGazette.Register("One",versions(3)))
            assert(db.addons.One.releases[3], "installed notes still missing")
            assert(calls[2]=="first" and #NS.Releases("One")==22)
            assert(not db.addons.One.releases[1] and db.addons.One.releases[2]==retained)
            assert(NS.IsUnread("One",2) and not NS.IsUnread("One",3) and NS.IsUnread("One",24))
            assert(NS.UnreadCount("One")==1 and AddonGazette.GetStatus("One").highest==24)
            start(db)
            assert(AddonGazette.Register("One",source(3,{})) and #calls==2)
            start(db)
            assert(AddonGazette.Register("One",source(25,{25})))
            assert(calls[3]==24 and NS.UnreadCount("One")==3)
        """)

    def test_catalog_all_includes_archived_versions_above_the_installed_version(self):
        self.open_account()
        self.lua.execute("""
            NS.SetUnread("One",2,true)
            start(NS.DB)
            assert(AddonGazette.Register("One",source(3,{})))
            assert(NS.UnreadCount("One")==1 and NS.IsUnread("One",24))
            NS.Open("catalog")
            typeText(w.catalogSearch,"One")
            click(w.content.cards[1])
            assert(w.approve:IsShown() and w.approve:GetText():find("2"))
            markAll(w)
            assert(not NS.IsUnread("One",2) and not NS.IsUnread("One",24))
            openMenu(w.content.folds[1].more)[1].action()
            assert(NS.IsUnread("One",24) and w.undo:IsShown())
            click(w.undo)
            assert(NS.IsUnread("One",2) and NS.IsUnread("One",24))
        """)

    def test_downgrade_bad_response_can_retry_without_mutating_the_archive(self):
        self.open_account()
        self.lua.execute("""
            clean()
            start(NS.DB)
            local fixed=false
            local ok,code=AddonGazette.Register("One",source(1,function()
                return {{id=1,version=fixed and "1" or "wrong",lines={"restored"}}}
            end))
            assert(not ok and code=="invalid_batch", "missing downgrade validation")
            assert(#NS.Releases("One")==20 and NS.IsUnread("One",24))
            fixed=true
            assert(NS.Retry("One"))
            assert(#NS.Search("restored")==1 and NS.UnreadCount("One")==0)
            assert(AddonGazette.GetStatus("One").highest==24)
        """)

    def test_retry_preserves_withdrawals_until_incremental_import_succeeds(self):
        self.open_account()
        self.lua.execute("""
            start(NS.DB)
            local attempts = 0
            local p=source(25,function(after)
                assert(after==24)
                attempts=attempts+1
                if attempts==1 then error("Not yet ready") end
                if attempts==2 then return {} end
                return {{id=25,version="25",lines={"Replacement"}}}
            end)
            p.yankedIds={24}
            assert(not AddonGazette.Register("One",p))
            p.yankedIds[1]=23
            NS.UI.navigate("catalog","One")
            click(w.retry)
            assert(NS.IsUnread("One",24) and not NS.GetRelease("One",24).yanked)
            click(w.retry)
            assert(AddonGazette.GetStatus("One").state=="ready")
            assert(NS.GetRelease("One",24).yanked and not NS.GetRelease("One",23).yanked)
            assert(not NS.IsUnread("One",24) and NS.IsUnread("One",25) and NS.NewsCount()==1)
            NS.MarkRead(NS.News(),true)
            NS.UndoRead()
            assert(not NS.IsUnread("One",24))
        """)

    def test_closing_demo_restores_live_cleanup_and_late_alerts(self):
        for close in ("w.CloseButton.scripts.OnClick(w.CloseButton)", "w:Hide()"):
            with self.subTest(close=close):
                self.load_account()
                self.lua.execute("""
                    AddonGazetteDB={autoOpen=true,autoClean=true,subscriptions={Late=true}}
                    dispatch("ADDON_LOADED","AddonGazette")
                    dispatch("PLAYER_ENTERING_WORLD",true,false)
                    flush()
                    SlashCmdList.ADDONGAZETTE("demo")
                    w=NS.UI.window
                    assert(NS.IsDemo())
                    -- Hiding an ancestor leaves the window's own shown flag set.
                    w.scripts.OnHide(w)
                    assert(NS.IsDemo())
                """ + close + """
                    assert(not NS.IsDemo() and not NS.IsOpen())
                    assert(panel.clean:IsEnabled() and not NS.CanUndo())
                    assert(AddonGazette.Register("Late",versions(30)))
                    flush()
                    assert(NS.IsOpen() and NS.UI.state.view=="news" and NS.NewsCount()==1)
                    assert(#NS.Releases("Late")==20 and #NS.Catalog()==2)
                    assert(NS.UI.state.category=="all")
                """)

    def test_demo_cannot_trigger_automatic_cleanup_of_late_live_imports(self):
        self.open_account()
        self.lua.execute("""
            NS.SetOption("autoClean",true)
            SlashCmdList.ADDONGAZETTE("demo")
            assert(AddonGazette.Register("Late",versions(24)))
            flush()
            click(w.exitDemo)
            assert(#NS.Releases("Late")==24, "live notes deleted during demo")
            assert(NS.DB.autoClean)
            start(NS.DB)
            assert(AddonGazette.Register("Late",source(24,{})))
            assert(#NS.Releases("Late")==20)
        """)

    def test_cleanup_preview_identifies_affected_addons(self):
        self.open_account()
        self.lua.execute("""
            assert(AddonGazette.Register("Other",versions(21)))
            assert(AddonGazette.Register("Small",versions(20)))
            click(panel.clean)
            local info=panel.cleanupMessage and panel.cleanupMessage:GetText() or ""
            assert(info:find("One",1,true) and info:find("Other",1,true)
                and not info:find("Small",1,true), "missing affected addons")
            click(panel.cancel)
            assert(not panel.cleanupMessage:GetText():find("One",1,true))
        """)

    def test_starter_load_order_absence_and_highest_id(self):
        starter = (ROOT / "examples/Basic/GazetteProvider.lua").read_text()
        self.lua.execute("""
            local code=...
            C_AddOns={DoesAddOnExist=function() return false end}
            assert(loadstring(code))("Sample")
            assert(not AddonGazettePendingV1)
            C_AddOns=nil
            assert(loadstring(code))("Sample")
            local db={}
            start(db,AddonGazettePendingV1)
            assert(AddonGazette.GetStatus("Sample").current==1)
            local newer=code:gsub("local releases = {",'local releases = { {id=2,version="1.1.0",lines={"Next"}},',1)
            start(db)
            assert(loadstring(newer))("Sample")
            assert(AddonGazette.GetStatus("Sample").current==2 and #NS.Releases("Sample")==2)
            assert(NS.Search("Next")[1].release.id==2)
        """,starter)

    def test_quickstart_update_matches_fresh_install(self):
        starter=(ROOT/"examples/Basic/GazetteProvider.lua").read_text()
        doc=(ROOT/"docs/API.md").read_text()
        sample=re.search(r"## Quickstart.*?```lua\n(.*?)\n```", doc, re.S)[1]
        upgraded=re.sub(r"local releases = \{.*?\n\}",sample,starter,1,flags=re.S)
        self.lua.execute("""
            local first,second=...
            local function run(upgrade)
                local db={}
                start(db)
                if upgrade then assert(loadstring(first))("Sample"); start(db) end
                assert(loadstring(second))("Sample")
                assert(#NS.Releases("Sample")==2 and #NS.Search("zone filter")==1)
                return db
            end
            local fresh,up=run(false),run(true)
            for i=1,2 do
                local a,b=fresh.addons.Sample.releases[i],up.addons.Sample.releases[i]
                assert(a.version==b.version and a.lines[1]==b.lines[1] and a.kinds==b.kinds)
            end
            assert(fresh.profiles.Sample==up.profiles.Sample)
        """,starter,upgraded)

    def test_issue_paths_keep_legacy_errors_and_return_detached_snapshots(self):
        self.lua.execute("""
            start({})
            local function broken(value)
                return source(2,function() return {
                    {id=1,version="1",lines={"ok"}},
                    {id=2,version="2",changes={value},lines={"ok"}}
                } end)
            end
            local ok,err=AddonGazette.Register("Demo",broken({type="fix",text="oops"}))
            assert(not ok and err=="invalid_batch")
            local s=AddonGazette.GetStatus("Demo")
            assert(s.detail=="changes[1]" and s.issue, "missing structured issue")
            assert(s.issue.path=="releases[2].changes[1].type" and s.issue.releaseId==2)
            assert(s.issue.code=="unknown_change_type" and s.issue.allowed[5]=="fixed")
            s.issue.allowed[5]="mutated"
            assert(AddonGazette.GetStatus("Demo").issue.allowed[5]=="fixed")
            assert(not AddonGazette.Register("Demo",broken({type="fixed",text=""})))
            assert(AddonGazette.GetStatus("Demo").issue.path=="releases[2].changes[1].text")
            local p=source(1,{1})
            for _,key in ipairs({"logo","category","locale"}) do
                p.profile={[key]="?"}
                assert(not AddonGazette.Register("Demo",p))
                assert(AddonGazette.GetStatus("Demo").issue.path=="profile."..key)
            end
            assert(AddonGazette.Register("!Example",source(1,{1})))
            assert(not AddonGazette.Register("../Name",source(1,{1})))
            assert(not AddonGazette.Register("Wrong",source(2,{1})))
            assert(AddonGazette.GetStatus("Wrong").issue.code=="missing_current")
            local wrong=source(1,{1})
            wrong.currentVersion="different"
            assert(not AddonGazette.Register("Wrong",wrong))
            assert(AddonGazette.GetStatus("Wrong").issue.code=="version_mismatch")
            local ids={}
            for n=1,257 do ids[n]=n end
            assert(not AddonGazette.Register("Large",source(257,ids)))
            local issue=AddonGazette.GetStatus("Large").issue
            assert(issue.limit==256 and issue.actual==257)
        """)

    def test_check_command_stays_in_current_view_and_uses_live_data(self):
        self.open_account()
        self.lua.execute("""
            local messages={}
            function print(line) messages[#messages+1]=line end
            SlashCmdList.ADDONGAZETTE("demo")
            local before=NS.UI.state.view
            SlashCmdList.ADDONGAZETTE(" CHECK One ")
            assert(NS.IsDemo() and NS.UI.state.view==before and NS.IsOpen(), "check navigated away")
            assert(table.concat(messages):find("ready") and table.concat(messages):find("24"))
            assert(not AddonGazette.Register("Bad",source(2,{1})))
            SlashCmdList.ADDONGAZETTE("check Bad")
            assert(table.concat(messages):find("missing_current"))
            SlashCmdList.ADDONGAZETTE("check")
            assert(table.concat(messages):find("/gazette check"))
            C_AddOns={GetNumAddOns=function() return 1 end,
                GetAddOnInfo=function() return "OnlyTOC" end,
                GetAddOnMetadata=function() return "1" end}
            SlashCmdList.ADDONGAZETTE("check OnlyTOC")
            assert(table.concat(messages):find("X%-AddonGazette"))
        """)

    def test_import_summary_separates_cache_from_failed_second_attempt(self):
        self.lua.execute("""
            local db={}
            start(db)
            assert(AddonGazette.Register("Demo",source(3,{1,2,3})))
            local status=AddonGazette.GetStatus("Demo")
            assert(status.lastAction=="imported" and status.importedCount==3,"missing import summary")
            assert(status.currentVersion=="3" and status.archivedVersion=="3" and not status.warning)
            start(db)
            local p=source(3,{})
            p.currentVersion="3.1"
            assert(AddonGazette.Register("Demo",p))
            assert(not AddonGazette.Register("Demo",source(4,{4})))
            status=AddonGazette.GetStatus("Demo")
            assert(status.lastAction=="cached" and status.importedCount==0 and #calls==1)
            assert(status.state=="ready" and not status.error and status.lastError=="already_registered")
            assert(status.currentVersion=="3.1" and status.archivedVersion=="3")
            assert(status.warning=="id_version_mismatch")
            NS.Prune(1)
            start(db)
            assert(AddonGazette.Register("Demo",source(1,{1})))
            status=AddonGazette.GetStatus("Demo")
            assert(status.lastAction=="recovered" and status.importedCount==1 and status.highest==3)
        """)

    def test_queue_reports_overflow_and_does_not_drop_later_valid_entries_after_gap(self):
        self.lua.execute("""
            start({}, {[1]={"First",source(1,{1})},[3]={"Third",source(1,{1})},
                [4]={"Invalid/name",source(1,{1})},[257]={"Beyond",source(1,{1})}})
            assert(AddonGazette.GetStatus("Third").state=="ready","queue stopped at a gap")
            local report=AddonGazette.GetQueueStatus()
            assert(report.registered==2 and report.failed==1 and report.overflow)
            report.registered=0
            assert(AddonGazette.GetQueueStatus().registered==2)
            assert(AddonGazette.GetStatus("Beyond").state=="unknown")
            start({}, {[300]={"Sparse",source(1,{1})}})
            assert(AddonGazette.GetQueueStatus().overflow, "sparse overflow went undetected")
        """)

    def test_release_locale_and_legacy_profile_only_registration(self):
        self.lua.execute("""
            local db={}
            start(db)
            assert(AddonGazette.features.releaseLocale and AddonGazette.features.localeRefresh)
            local p=source(2,function()
                return {{id=1,version="1",locale="frFR",lines={"Une"}},
                        {id=2,version="2",lines={"Two"}}}
            end)
            p.profile={locale="enUS"}
            assert(AddonGazette.Register("Demo",p))
            assert(NS.GetRelease("Demo",1).locale=="frFR")
            assert(NS.GetRelease("Demo",2).locale=="enUS")
            p.profile.locale="deDE"
            assert(AddonGazette.Register("Demo",p) and #calls==1)
            local s=AddonGazette.GetStatus("Demo")
            assert(s.currentLocale=="deDE" and s.archivedLocale=="enUS")
            start(db)
            assert(AddonGazette.Register("Demo",p) and #calls==1)
            assert(NS.GetRelease("Demo",2).lines[1]=="Two")
            db.addons.Demo.releases[1].locale=7
            start(db)
            assert(NS.GetRelease("Demo",1).locale==nil and NS.GetRelease("Demo",1).lines[1]=="Une")
            p.profile={refreshLocale=true}
            assert(not AddonGazette.Register("Invalid",p))
            assert(AddonGazette.GetStatus("Invalid").issue.path=="profile.locale")
            p.profile={refreshLocale="yes",locale="deDE"}
            assert(not AddonGazette.Register("Invalid",p))
            assert(AddonGazette.GetStatus("Invalid").issue.path=="profile.refreshLocale")
            p.profile=nil
            p.getReleases=function() return {{id=2,version="2",locale="xx",lines={"A"}}} end
            assert(not AddonGazette.Register("Invalid",p))
            assert(AddonGazette.GetStatus("Invalid").issue.path=="releases[1].locale")
        """)

    def test_locale_refresh_preserves_history_unread_undo_and_pruned_ids(self):
        self.lua.execute("""
            local db, locale = {}, "enUS"
            local function publish(top)
                local p=source(top,function(after)
                    local batch={}
                    for id=(after or 0)+1,top do
                        batch[#batch+1]={id=id,version=tostring(id),lines={locale..id}}
                    end
                    return batch
                end)
                p.profile={locale=locale,refreshLocale=true}
                return AddonGazette.Register("Demo",p)
            end
            start(db)
            assert(publish(4))
            NS.SetSubscribed("Demo",true)
            NS.SetUnread("Demo",2,true)
            NS.SetUnread("Demo",4,false)
            NS.GetRelease("Demo",3).importedOn="2020-03-01"
            assert(NS.Prune(2)==1 and NS.GetRelease("Demo",1)==nil)
            start(db)
            locale="deDE"
            assert(publish(4) and calls[2]=="first")
            local s=AddonGazette.GetStatus("Demo")
            assert(s.archivedLocale=="deDE" and s.lastAction=="refreshed")
            assert(s.refreshedCount==3 and s.importedCount==0 and s.highest==4)
            assert(NS.GetRelease("Demo",1)==nil and NS.GetRelease("Demo",3).importedOn=="2020-03-01")
            assert(NS.GetRelease("Demo",3).lines[1]=="deDE3" and #NS.Search("enUS")==0)
            assert(NS.NewsCount()==1 and NS.IsUnread("Demo",2))
            NS.MarkRead(NS.News(),true)
            locale="frFR"
            assert(publish(4) and #calls==3 and NS.NewsCount()==0 and NS.CanUndo())
            NS.UndoRead()
            assert(NS.IsUnread("Demo",2) and NS.GetRelease("Demo",2).locale=="frFR")
            start(db)
            assert(publish(4) and #calls==3)
            start(db)
            locale="deDE"
            assert(publish(6) and calls[4]=="first")
            s=AddonGazette.GetStatus("Demo")
            assert(s.highest==6 and s.importedCount==2 and s.refreshedCount==3)
            assert(NS.NewsCount()==3 and NS.IsUnread("Demo",5) and NS.IsUnread("Demo",6))
            assert(not NS.GetRelease("Demo",1) and NS.GetRelease("Demo",4).locale=="deDE")
            start(db)
            assert(publish(7) and calls[5]==6)
            start(db)
            locale="enUS"
            assert(publish(1) and calls[6]=="first")
            assert(not NS.IsUnread("Demo",1) and AddonGazette.GetStatus("Demo").highest==7)
            assert(NS.GetRelease("Demo",7).locale=="deDE")
        """)

    def test_locale_refresh_is_atomic_with_explicit_fallback(self):
        self.lua.execute("""
            local db={}
            start(db)
            local p=source(2,{1,2})
            p.profile={locale="enUS",refreshLocale=true}
            assert(AddonGazette.Register("Demo",p))
            local original=NS.GetRelease("Demo",2)
            p.profile.locale="deDE"
            p.getReleases=function() return {{id=2,version="2",lines={"Zwei"}},
                {id=1,version="other",lines={"Eins"}}} end
            assert(not AddonGazette.Register("Demo",p))
            local s=AddonGazette.GetStatus("Demo")
            assert(s.state=="ready" and s.lastIssue.code=="version_mismatch")
            assert(NS.Profile("Demo").locale=="enUS" and original==NS.GetRelease("Demo",2))
            start(db)
            assert(not AddonGazette.Register("Demo",p))
            assert(NS.Profile("Demo").locale=="enUS" and NS.GetRelease("Demo",2)==original)
            p.getReleases=function() return {{id=2,version="2",locale="enUS",lines={"Two"}}} end
            assert(AddonGazette.Register("Demo",p))
            s=AddonGazette.GetStatus("Demo")
            assert(s.archivedLocale=="enUS" and s.currentLocale=="deDE")
            start(db)
            p.getReleases=function() error("cached fallback should skip a second refresh") end
            assert(AddonGazette.Register("Demo",p))
            assert(NS.GetRelease("Demo",1).locale=="enUS" and NS.GetRelease("Demo",2).lines[1]=="Two")
        """)

    def test_locale_refresh_updates_notes_and_check_without_second_alert(self):
        self.open_account()
        self.lua.execute("""
            local messages={}
            function print(line) messages[#messages+1]=line end
            NS.DB.chat=true
            local p=versions(24)
            p.profile={locale="deDE", refreshLocale=true}
            assert(AddonGazette.Register("One",p))
            flush()
            assert(#messages==0, "translation triggered a second alert")
            SlashCmdList.ADDONGAZETTE("check One")
            assert(table.concat(messages):find("deDE") and table.concat(messages):find("24"))
            NS.Open("catalog")
            NS.UI.beginPage()
            NS.UI.historyRow("One", NS.GetRelease("One",24), false)
            NS.UI.historyRow("One", {id=23,version="x",locale="frFR",date="2026-03-04",lines={"Notes"}}, false)
            NS.UI.endPage()
            local current, older = w.content.folds[1], w.content.folds[2]
            assert(not current.detail.text:find("deDE"))
            current.scripts.OnEnter(current)
            assert(GameTooltip.lines[1]:find("deDE"))
            assert(older.detail.text:find("frFR") and older.detail.text:find("4. März 2026",1,true))
        """)

    def test_validate_checks_data_only_without_callback_registration_or_writes(self):
        self.lua.execute("""
            local db={}
            start(db)
            assert(AddonGazette.features.validation)
            local p=source(2,function() error("must not be called") end)
            p.profile={locale="deDE", refreshLocale=true}
            local batch={{id=1,version="1",lines={"a"}},{id=2,version="2",lines={"b"}}}
            assert(AddonGazette.Validate("Demo",p,batch))
            assert(#calls==0 and AddonGazette.GetStatus("Demo").state=="unknown")
            assert(not next(db.profiles) and not next(db.addons) and batch[1].locale==nil)
            local ok,code,issue,detail=AddonGazette.Validate("Demo",p,batch,1)
            assert(not ok and code=="invalid_batch" and issue.code=="id_out_of_range")
            assert(issue.path=="releases[1].id" and detail=="release[1]")
            assert(AddonGazette.Validate("Demo",p,{batch[2]},1))
            p.getReleases=nil
            assert(AddonGazette.Validate("Demo",p,batch))
            assert(not AddonGazette.Register("Demo",p))
            assert(not AddonGazette.Validate("Demo",p,batch,"bad"))
            assert(not AddonGazette.Validate("bad name",p,batch))
            assert(not AddonGazette.Validate("Demo",p,batch,2))
            p.profile.category="oops"
            ok,code,issue=AddonGazette.Validate("Demo",p,batch)
            assert(not ok and code=="invalid_profile" and issue.path=="profile.category")
            assert(AddonGazette.GetStatus("Demo").issue.path=="getReleases" and #calls==0)
            local mt={__index=function() error("must not inspect") end}
            assert(not AddonGazette.Validate("Demo",setmetatable({},mt),{}))
        """)

    def test_daily_news_groups_all_unread_even_with_history_page_size_one(self):
        self.open_ui()
        self.lua.execute("""
            NS.SetSubscribed("Next",false)
            NS.SetOption("pageSize",1)
            for name,n in pairs({Atlas=5, Bags=3, Craft=8, Duel=7, Events=7}) do
                local ids={}
                for id=1,n do ids[id]=id end
                assert(AddonGazette.Register(name,source(n,ids)))
                NS.SetSubscribed(name,true)
                for id=1,n do NS.SetUnread(name,id,true) end
            end
            NS.Open("news")
            local c=w.content
            assert(w.headline.text==NS.NewsCaption(30,5))
            assert(not w.page:IsShown() and not w.next:IsShown() and not w.previous:IsShown(),
                "Daily News still uses archive pagination")
            assert(c.foldCount==5 and not hasPanelButton(c) and c.folds[1].title.text=="Atlas")
            assert(c.folds[1].count.text=="5 ungelesen")
            click(c.folds[1])
            assert(c.labels[1].text=="Change 5" and c.folds[2].title.text:find("4"))
            click(c.folds[2])
            assert(c.folds[3].title.text=="4" and c.folds[6].title.text=="1")
            click(c.folds[4])
            assert(c.labels[2].text=="Change 3" and NS.NewsCount()==30)
            openMenu(c.folds[4].more)[1].action()
            assert(not NS.IsUnread("Atlas",3) and NS.UnreadCount("Atlas")==4)
            click(w.undo)
            assert(NS.IsUnread("Atlas",3) and c.labels[2].text=="Change 3")
            openMenu(c.folds[1].more)[1].action()
            assert(not NS.IsUnread("Atlas",5) and c.labels[1].text=="Change 4")
            openMenu(c.folds[1].more)[2].action()
            assert(NS.UnreadCount("Atlas")==0 and NS.NewsCount()==25)
            click(w.undo)
            assert(NS.UnreadCount("Atlas")==4 and NS.NewsCount()==29)
            openMenu(w.newsView)[3].action()
            assert(not hasPanelButton(c) and c.foldCount==5)
        """)

    def test_news_layout_migrates_and_keeps_notifications_independent(self):
        self.lua.execute("""
            local old={latestOnly=true,pageSize=10,chat=true,autoOpen=true}
            start(old)
            assert(old.newsLayout=="automatic" and old.pageSize==10, "missing automatic layout")
            assert(not old.latestOnly and old.chat and old.autoOpen and not old.sound)
            start({collapse=true, latestOnly=true})
            assert(NS.DB.newsLayout=="collapsed" and not NS.DB.collapse)
            start({newsLayout="all",collapse=true})
            assert(NS.DB.newsLayout=="all")
            start({newsLayout="bogus",collapse="bad"})
            assert(NS.DB.newsLayout=="automatic")
        """)

    def test_group_order_uses_latest_eligible_id_then_date_and_import_fallback(self):
        self.lua.execute("""
            start({})
            for name,stamp in pairs({A="12.12.2026",B="unknown",C="Dec 11, 2026"}) do
                assert(AddonGazette.Register(name,source(2,function()
                    return {{id=1,version="1",date="2027-01-01",lines={"old"}},
                        {id=2,version="2",date=stamp,lines={"new"}}}
                end)))
                NS.SetSubscribed(name,true)
                NS.GetRelease(name,2).importedOn="2026-12-13"
                NS.SetUnread(name,1,true)
            end
            local groups,n=NS.Feed()
            assert(#groups==3 and n==6, "each addon needs just one group")
            assert(groups[1].name=="B" and groups[2].name=="A" and groups[3].name=="C")
            assert(groups[1].releases[1].id==2 and groups[1].releases[2].id==1)
            NS.SetUnread("C",2,false)
            assert(NS.Feed()[1].name=="C")
        """)

    def test_automatic_news_opens_only_the_expected_groups_at_each_boundary(self):
        self.open_ui()
        self.lua.execute("""
            assert(AddonGazette.Register("Atlas",source(1,{1})))
            for _,case in ipairs({{1,1},{2,2},{5,2},{6,1},{15,1},{16,0},{30,0}}) do
                local total,open=unpack(case)
                NS.SetSubscribed("Atlas",total>1)
                for id=1,40 do NS.SetUnread("Next",id,id<=math.max(1,total-1)) end
                NS.Open("news")
                local c=w.content
                assert(c.labelCount==open, "wrong open groups at "..total)
                if open>0 then assert(c.labels[1].text=="Change 1") end
                assert(NS.NewsCount()==total and not w.page:IsShown())
            end
        """)

    def test_view_saves_the_layout_and_individual_folds_stay_temporary(self):
        self.open_account()
        self.lua.execute("""
            NS.SetUnread("One",23,true)
            assert(panel.newsLayout and panel.newsLayout.text=="Automatisch")
            for _,label in ipairs(panel.fontStrings) do
                if label.text=="Tagesmeldungen" then
                    assert(math.abs(label.point[2]-panel.newsLayout.point[2])<10, "layout heading overlaps unread toggle")
                end
            end
            local tooltip=assert(panel.newsLayout.tooltips["Automatisch"])
            tooltip(GameTooltip)
            assert(GameTooltip.description:find("5") and GameTooltip.description:find("15"))
            local c=w.content
            local function selected(index,text)
                local menu=openMenu(w.newsView)
                assert(#menu==4 and menu[index].text==text)
                for i,item in ipairs(menu) do assert(item.checked==(i==index)) end
                assert(w.newsView:GetText():find(text,1,true) and w.newsView:GetWidth()>w.newsView.label:GetStringWidth())
                assert(panel.newsLayout:GetText()==text)
                return menu
            end
            selected(4,"Automatisch")
            choose(panel.newsLayout,"Alles ausklappen")
            assert(c.labelCount==2 and c.labels[2].text=="Change 23")
            selected(2,"Alles ausklappen")
            choose(panel.newsLayout,"Alles einklappen")
            assert(c.labelCount==0 and not hasPanelButton(c))
            selected(3,"Alles einklappen")[2].action()
            assert(c.labelCount==2 and AddonGazetteDB.newsLayout=="all")
            NS.Toggle()
            NS.Toggle()
            assert(c.labelCount==2)
            selected(2,"Alles ausklappen")[1].action()
            assert(c.labelCount==1 and c.labels[1].text=="Change 24")
            assert(AddonGazetteDB.newsLayout=="latest")
            click(c.folds[1])
            NS.Refresh()
            assert(c.labelCount==0 and NS.NewsCount()==2)
            selected(1,"Neueste anzeigen")[1].action()
            assert(c.labelCount==1)
            click(c.folds[1])
            NS.Toggle()
            NS.Toggle()
            assert(c.labelCount==1 and NS.NewsCount()==2)
            selected(1,"Neueste anzeigen")[4].action()
            selected(4,"Automatisch")
            assert(AddonGazetteDB.newsLayout=="automatic")
            assert(not NS.DB.chat and not NS.DB.autoOpen and not NS.DB.sound)
        """)

    def test_undo_read_keeps_a_newer_view_preference(self):
        self.open_account()
        self.lua.execute("""
            NS.SetUnread("One",23,true)
            NS.Open("news")
            openMenu(w.newsView)[2].action()
            openMenu(w.content.folds[1].more)[1].action()
            assert(NS.NewsCount()==1)
            openMenu(w.newsView)[3].action()
            click(w.undo)
            assert(NS.NewsCount()==2 and w.content.labelCount==0)
            assert(openMenu(w.newsView)[3].checked and NS.DB.newsLayout=="collapsed")
        """)

    def test_mark_all_is_immediate_includes_collapsed_news_and_keeps_archives_separate(self):
        self.open_account()
        self.lua.execute("""
            NS.SetUnread("One",17,true)
            assert(AddonGazette.Register("Other",versions(1)))
            NS.SetSubscribed("Other",true)
            flush()
            local collapse=openMenu(w.newsView)[3]
            assert(collapse.text=="Alles einklappen", "no grouped controls")
            collapse.action()
            assert(w.approve:GetText():find("3") and NS.NewsCount()==3 and not NS.CanUndo())
            markAll(w)
            assert(NS.NewsCount()==0 and w.undo:IsShown() and not w.approve:IsShown())
            assert(not w.newsView:IsShown() and w.newsLogin:IsShown())
            assert(NS.UnreadCount("AddonGazette")==1)
            click(w.undo)
            assert(NS.NewsCount()==3 and w.content.labelCount==0 and not hasPanelButton(w.content))
            w.approve.scripts.OnMouseDown(w.approve,"LeftButton")
            SlashCmdList.ADDONGAZETTE("demo")
            NS.Open("news")
            click(w.approve)
            assert(NS.NewsCount(true)==3 and NS.NewsCount()==30 and not w.newsLogin:IsShown())
            markAll(w)
            assert(NS.NewsCount(true)==3 and NS.NewsCount()==0)
        """)

    def test_mark_all_only_acknowledges_the_rendered_feed(self):
        self.open_ui()
        self.lua.execute("""
            assert(AddonGazette.Register("Late",source(1,{1})))
            -- The archive can change before the scheduled screen refresh.
            click(w.approve)
            assert(NS.IsUnread("Next",40) and NS.IsUnread("Late",1) and not NS.CanUndo())
            -- A matching count is insufficient if a different release replaced one.
            NS.SetUnread("Next",40,false)
            NS.SetUnread("Next",39,true)
            click(w.approve)
            assert(NS.IsUnread("Next",39) and NS.IsUnread("Late",1) and not NS.CanUndo())
            markAll(w)
            assert(NS.NewsCount()==0 and NS.CanUndo())
            click(w.undo)
            assert(NS.IsUnread("Next",39) and not NS.IsUnread("Next",40) and NS.IsUnread("Late",1))
        """)

    def test_login_footer_and_options_share_one_setting_without_modifying_unread_state(self):
        self.open_account()
        self.lua.execute("""
            local login,option=w.newsLogin
            local inFooter=false
            for _,control in ipairs(w.newsFooter.children) do
                if control==login then inFooter=true end
            end
            assert(inFooter and login.point[1]=="LEFT" and w.approve.point[1]=="RIGHT")
            for _,control in ipairs(panel.children) do
                if control.label and control.label.text==NS.SettingsText.autoOpen.label then option=control end
            end
            assert(option and not option:GetChecked() and not login.check:IsShown())
            click(login)
            assert(NS.DB.autoOpen and option:GetChecked() and login.check:IsShown())
            option:SetChecked(false)
            click(option)
            assert(not NS.DB.autoOpen and not login.check:IsShown())
            assert(NS.NewsCount()==1 and not NS.CanUndo())
            markAll(w)
            click(login)
            assert(NS.DB.autoOpen and login.check:IsShown() and w.undo:IsShown())
            click(w.undo)
            assert(NS.NewsCount()==1 and login.check:IsShown() and not w.undo:IsShown())
            NS.Open("catalog")
            assert(not login:IsShown())
            NS.Open("search")
            assert(not login:IsShown())
            NS.Open("news")
            assert(login:IsShown() and login.check:IsShown())
        """)

    def test_news_fold_reuse_invalidates_open_menus_and_restores_undo_after_reopen(self):
        self.open_ui()
        self.lua.execute("""
            for id=1,40 do NS.SetUnread("Next",id,true) end
            NS.Open("news")
            openMenu(w.newsView)[2].action()
            local c=w.content
            local old=openMenu(c.folds[1].more)
            w.scroll:SetVerticalScroll(w.newsList.rows[34].top)
            assert(not MenuUtil.current and c.folds[1].key~="Next")
            old[1].action()
            assert(NS.NewsCount()==40)
            old=openMenu(c.folds[1].more)
            MenuUtil.menu:Close()
            old[2].action()
            assert(NS.NewsCount()==40)
            local offset=w.scroll:GetVerticalScroll()
            assert(offset>0)
            markAll(w)
            NS.Toggle()
            NS.Toggle()
            assert(w.undo:IsShown() and not w.approve:IsShown() and w.manageNews:IsShown())
            click(w.undo)
            assert(NS.NewsCount()==40 and w.scroll:GetVerticalScroll()==offset)
            assert(w.newsList.rows[34].expanded and not w.manageNews:IsShown())
            assert(openMenu(w.newsView)[2].checked)
            click(w.newsLogin)
            assert(NS.DB.autoOpen and w.newsLogin.check:IsShown())
            click(w.newsLogin)
            assert(not NS.DB.autoOpen and not w.newsLogin.check:IsShown())
            assert(w.scroll:GetVerticalScroll()==offset and NS.NewsCount()==40)
        """)

    def test_daily_news_localizes_types_and_handles_long_metadata_and_author_styles(self):
        self.open_ui()
        self.lua.execute("""
            local p=source(3,function() return {
                {id=3,version="3",date="2026-03-04",locale="enUS",headline="Patch |r",changes={
                    {type="security",text="Do not hide |Hlinks"}, {type="important",text="Warning"}}},
                {id=2,version="2",blocks={{text="Styled",size=20,align="right",color="#112233",underline=true}}},
                {id=1,version="1",markdown="A **strong** word"},
            } end)
            p.profile={title=string.rep("W",94)}
            assert(AddonGazette.Register("Long",p))
            NS.SetSubscribed("Next",false)
            NS.SetSubscribed("Long",true)
            NS.SetUnread("Long",1,true)
            NS.SetUnread("Long",2,true)
            NS.Open("news")
            local c=w.content
            local head=c.folds[1]
            assert(head.title.width+head.detail.width<head.width-54)
            assert(head.detail.text:find("4. März 2026",1,true) and head.detail.text:find("enUS"))
            assert(c.labels[1].text=="Patch ||r")
            assert(c.labels[2].text:find("Sicherheit") and c.labels[3].text=="Do not hide ||Hlinks")
            assert(c.labels[4].text:find("Wichtig") and c.labels[5].text=="Warning" and c.labels[5].spacing>0)
            head.more.scripts.OnEnter(head.more)
            assert(GameTooltip.title=="Aktionen zum Update")
            openMenu(w.newsView)[2].action()
            assert(c.labels[6].align=="RIGHT" and c.labels[6].underline:IsShown() and c.labels[6].size==20)
            assert(c.labels[7].text:find("|cffffd100strong|r",1,true))
            openMenu(w.newsView)[3].action()
            assert(head.preview.text=="Patch ||r" and c.labelCount==0)
            openMenu(head.more)[3].action()
            assert(w.back:IsShown() and c.labels[1].spacing==0)
            click(w.back)
            assert(head.preview:IsShown() and NS.NewsCount()==3)
        """)

    def test_only_adjacent_changes_share_a_label_and_release_order_survives_redraws(self):
        self.open_ui()
        self.lua.execute("""
            local ui, c = NS.UI, w.content
            local lines={"A", "B", "C", "D", "E", "F", "G", "H"}
            local kinds={"new", "added", "fixed", "fixed", "added", "important", "security", "added"}
            local release={lines=lines, kinds=kinds}
            local expected={"+ Neu", "A", "B", "• Behoben", "C", "D", "+ Neu", "E",
                "! Wichtig", "F", "! Sicherheit", "G", "+ Neu", "H"}
            for _,scale in ipairs({1,0.8,1}) do
                NS.SetOption("scale", scale)
                ui.beginPage()
                ui.newsBody(release,54)
                ui.newsBody({lines={"I"}, kinds={"added"}},54)
                ui.endPage()
                assert(c.labelCount==#expected+2)
                for i,text in ipairs(expected) do assert(c.labels[i].text==text, "order at "..i) end
                assert(c.labels[#expected+1].text=="+ Neu" and c.labels[#expected+2].text=="I")
                local tag,a,b,nextTag=unpack(c.labels,1,4)
                if scale==1 then
                    assert(a.point[4]>tag.point[4] and a.point[5]==tag.point[5])
                else
                    assert(a.point[4]==tag.point[4] and a.point[5]<tag.point[5])
                end
                assert(b.point[4]==a.point[4] and b.point[5]<a.point[5] and nextTag.point[5]<b.point[5])
                assert(-c.labels[#expected+1].point[5]==ui.estimateNewsHeight(release,54))
            end
            assert(table.concat(lines)=="ABCDEFGH")
            assert(table.concat(kinds,",")=="new,added,fixed,fixed,added,important,security,added")
        """)

    def test_reader_wraps_text_and_scales_markdown_headings_but_respects_custom_block_sizes(self):
        self.open_ui()
        self.lua.execute("""
            mockWrap=true
            local ui, c = NS.UI, w.content
            local heading={markdown="Title", size=16, color="#FFD100"}
            local prose=string.rep("words ",45)
            for _,size in ipairs({10,14,18}) do
                NS.SetOption("fontSize",size)
                ui.beginPage()
                ui.newsBody({lines={"Title",prose},blocks={heading,{markdown=prose}}},54)
                ui.newsBody({lines={"Custom"},blocks={{size=16,align="right",underline=true}}},54)
                ui.endPage()
                local title,paragraph,custom=unpack(c.labels,1,3)
                assert(heading.size==16 and title.size==size+2 and paragraph.size==size)
                assert(paragraph.spacing>=size*.3 and paragraph.spacing<=size*.45)
                assert(paragraph.width<=size*40 and paragraph:GetStringHeight()>size)
                assert(-paragraph.point[5]+paragraph:GetStringHeight() < -custom.point[5])
                assert(custom.size==16 and custom.align=="RIGHT" and custom.underline:IsShown())
            end
        """)

    def test_scrolled_older_version_advances_in_place_and_undo_restores_it(self):
        self.open_ui()
        self.lua.execute("""
            for id=1,40 do NS.SetUnread("Next",id,true) end
            NS.Open("news")
            openMenu(w.newsView)[2].action()
            local c=w.content
            local function find(items, text)
                for _,item in ipairs(items) do
                    if item:IsShown() and (item.title or item).text==text then return item end
                end
            end
            local target
            for _,row in ipairs(w.newsList.rows) do
                if row.key=="Next:body:24" then target=row end
            end
            w.scroll:SetVerticalScroll(assert(target).top)
            local body=assert(find(c.labels,"Change 24"))
            local offset=-body.point[5]
            w.scroll:SetVerticalScroll(offset)
            for _,button in ipairs(c.folds) do
                if button:IsShown() and button.key=="Next:version:24" then
                    openMenu(button.more)[1].action()
                    break
                end
            end
            assert(not NS.IsUnread("Next",24) and NS.NewsCount()==39)
            assert(NS.UI.newsPosition().older==23 and find(c.labels,"Change 23"),
                "reading a past update jumped back to the addon header")
            click(w.undo)
            assert(w.scroll:GetVerticalScroll()==offset and find(c.labels,"Change 24"))
            click(w.fontSize.plus)
            click(w.fontSize.plus)
            click(w.windowScale.minus)
            assert(find(c.labels,"Change 24").size==18)
            assert(NS.UI.newsPosition().older==24 and NS.NewsCount()==40)
        """)

    def test_drag_to_bottom_renders_final_wrapped_release_and_clears_styles(self):
        self.open_ui()
        self.lua.execute("""
            mockWrap=true
            NS.SetSubscribed("Next",false)
            local batch={}
            for id=1,60 do
                batch[id]={id=id,version=tostring(id),blocks={
                    {text="Note "..id.." "..string.rep("words ",300),align="right",size=22,underline=true}
                }}
            end
            assert(AddonGazette.Register("Wide",source(60,function() return batch end)))
            NS.SetSubscribed("Wide",true)
            for id=1,60 do NS.SetUnread("Wide",id,true) end
            NS.Open("news")
            openMenu(w.newsView)[2].action()
            local c=w.content
            w.scroll:SetVerticalScroll(c:GetHeight()-472)
            local last=c.labels[c.labelCount]
            assert(last.text:find("^Note 1 "), "scroll thumb reached the end without the oldest update")
            assert(last.align=="RIGHT" and last.size==22 and last.underline:IsShown())
            assert(w.scroll:GetVerticalScroll()==c:GetHeight()-472)
            assert(not hasPanelButton(c) and -last.point[5]+last:GetStringHeight() < c:GetHeight())
            assert(NS.NewsCount()==60)
            openMenu(w.newsView)[3].action()
            assert(not last.underline:IsShown() and c.labelCount==0 and w.scroll:GetVerticalScroll()==0)
        """)

    def test_search_pages_reuse_results_until_filters_or_archive_change(self):
        self.open_ui()
        self.lua.execute("""
            local searches,search=0,NS.Search
            NS.Search=function(...) searches=searches+1; return search(...) end
            NS.Open("search")
            typeText(w.search,"change")
            assert(w.content.buttonCount==20 and searches==1)
            click(w.next)
            assert(w.page.text=="2 / 2" and searches==1)
            click(w.content.buttons[1])
            click(w.back)
            assert(w.page.text=="2 / 2" and searches==1)
            NS.SetUnread("Next",1,true)
            NS.UI.state.filters.unread=true
            NS.Refresh()
            assert(w.content.buttonCount==2)
            NS.SetUnread("Next",1,false)
            NS.Refresh()
            assert(w.content.buttonCount==1)
            NS.UI.state.filters.subscribed=true
            NS.SetSubscribed("Next",false)
            NS.Refresh()
            assert(w.content.buttonCount==0)
            NS.SetSubscribed("Next",true)
            NS.Refresh()
            assert(w.content.buttonCount==1)
            NS.UI.state.filters.addon="Late"
            NS.Refresh()
            assert(w.content.buttonCount==0)
            assert(AddonGazette.Register("Late",source(1,{1})))
            NS.Refresh()
            assert(w.content.buttonCount==1)
            NS.UI.state.filters={}
            NS.Refresh()
            assert(w.next:IsShown())
            NS.Prune(20)
            NS.Refresh()
            assert(w.content.buttonCount==20)
            click(w.next)
            assert(w.content.buttonCount==1)
        """)

    def test_large_catalog_reuses_rows_and_keeps_stars_on_the_right_addon(self):
        self.open_ui()
        self.lua.execute("""
            for i=1,300 do
                assert(AddonGazette.Register(("Test%03d"):format(i),source(1,{1})))
            end
            w.scroll:SetHeight(400)
            NS.Open("catalog")
            local c=w.content
            assert(#c.cards<30 and c.cards[1].addon=="Next")
            local initial=c.cardCount
            w.scroll:SetHeight(680)
            w.scroll.scripts.OnSizeChanged(w.scroll,w.scroll:GetWidth(),680)
            assert(c.cardCount>initial and c.cards[c.cardCount]:IsShown())
            w.scroll:SetHeight(400)
            w.scroll.scripts.OnSizeChanged(w.scroll,w.scroll:GetWidth(),400)
            assert(c.cardCount==initial and not c.cards[initial+1]:IsShown())
            local first=c.cards[1]
            first.star.scripts.OnMouseDown(first.star)
            w.scroll:SetVerticalScroll(c:GetHeight()-400)
            assert(c.cards[c.cardCount].addon=="Test300")
            click(first.star)
            assert(NS.IsSubscribed("Next") and not NS.IsSubscribed(first.addon))
            click(c.cards[c.cardCount].star)
            assert(NS.IsSubscribed("Test300"))
            click(c.cards[c.cardCount])
            assert(NS.UI.state.addon=="Test300")
            click(w.back)
            assert(c.cards[c.cardCount].addon=="Test300")
            w.scroll:SetVerticalScroll(0)
            assert(c.cards[1].addon=="Next" and #c.cards<30)
            typeText(w.catalogSearch,"Test190")
            assert(c.cardCount==1 and c.cards[1].addon=="Test190")
            typeText(w.catalogSearch,"")
            C_AddOns={GetNumAddOns=function() return 301 end,
                GetAddOnInfo=function(i)
                    if type(i)=="number" then return ("Only%03d"):format(i),"Other" end
                end,
                GetAddOnMetadata=function() end}
            NS.UI.state.category="unsupported"
            NS.Refresh()
            assert(not c.cards[1].star:IsShown() and c.cards[1].addon=="Only001")
            w.scroll:SetVerticalScroll(c:GetHeight()-400)
            assert(c.cards[c.cardCount].addon=="Only301" and #c.cards<30)
            assert(w.catalogCount.text:find("301"))
        """)

    def test_long_history_recycles_text_and_preserves_wrapping_and_styles(self):
        self.open_ui()
        self.lua.execute("""
            mockWrap=true
            local releases={}
            for id=1,10 do
                local blocks={}
                for i=1,192 do
                    blocks[i]={text="Notes "..id.."."..i..string.rep(" wrap",20),
                        underline=i==192,align=i==192 and "right" or "left"}
                end
                releases[id]={id=id,version=tostring(id),blocks=blocks}
            end
            assert(AddonGazette.Register("Long",source(10,function() return releases end)))
            NS.SetOption("pageSize",10)
            w.scroll:SetHeight(400)
            NS.UI.navigate("catalog","Long")
            local c=w.content
            local function visible(prefix)
                for i=1,c.labelCount do
                    if c.labels[i].text:sub(1,#prefix)==prefix then return c.labels[i] end
                end
            end
            assert(visible("Notes 10.1 ") and #c.labels<100)
            local initial=c.labelCount
            w.scroll:SetHeight(680)
            w.scroll.scripts.OnSizeChanged(w.scroll,w.scroll:GetWidth(),680)
            assert(c.labelCount>initial and visible("Notes 10.1 "))
            w.scroll:SetHeight(400)
            w.scroll.scripts.OnSizeChanged(w.scroll,w.scroll:GetWidth(),400)
            for i=1,10 do
                w.scroll:SetVerticalScroll((c:GetHeight()-400)*i/10)
                assert(#c.labels<100)
            end
            local tail=assert(visible("Notes 1.192 "))
            assert(tail.align=="RIGHT" and tail.underline:IsShown())
            w.scroll:SetVerticalScroll(0)
            assert(visible("Notes 10.1 ") and not tail.underline:IsShown())
            click(w.fontSize.plus)
            w.scroll:SetVerticalScroll(c:GetHeight()-400)
            assert(visible("Notes 1.192 "))
            NS.Open("search")
            typeText(w.search,"notes")
            assert(c.buttonCount==10 and #c.labels<100)
        """)

    def test_return_to_search_and_versions(self):
        self.open_ui()
        self.lua.execute("""
            NS.Open("search")
            typeText(w.search,"Next")
            click(w.next)
            w.scroll:SetVerticalScroll(38)
            local hit=w.content.buttons[1].title.text
            click(w.content.buttons[1])
            local selected=w.content.folds[1].title.text
            assert(w.content.foldCount==1)
            click(w.overview)
            click(w.content.folds[2])
            assert(w.content.foldCount==20 and not w.content.folds[2].preview:IsShown())
            click(w.overview)
            assert(w.content.foldCount==5 and w.content.folds[1].row.expanded)
            click(w.back)
            assert(w.content.foldCount==1 and w.content.folds[1].title.text==selected)
            click(w.back)
            assert(w.search:IsShown() and w.search:GetText()=="Next")
            assert(w.content.buttons[1].title.text==hit and w.scroll:GetVerticalScroll()==38)
            NS.Open("catalog")
            w.scroll:SetVerticalScroll(20)
            click(w.content.cards[1])
            click(w.overview)
            click(w.next)
            local version=w.content.folds[1].title.text
            w.scroll:SetVerticalScroll(60)
            click(w.content.folds[4])
            assert(w.content.folds[1].title.text==version and w.page.text=="2 / 2")
            assert(w.scroll:GetVerticalScroll()==60 and not w.content.folds[4].preview:IsShown())
            click(w.content.folds[5])
            assert(not w.content.folds[4].preview:IsShown() and not w.content.folds[5].preview:IsShown())
            click(w.content.folds[4])
            assert(w.content.folds[4].preview:IsShown() and not w.content.folds[5].preview:IsShown())
            assert(w.content.foldCount==20 and w.scroll:GetVerticalScroll()==60)
            click(w.back)
            assert(w.content.foldCount==5 and w.page.text=="1 / 8")
            click(w.back)
            assert(w.scroll:GetVerticalScroll()==20)
        """)

    def test_saved_data_recovery(self):
        self.lua.execute("""
            local db={addons={Old={highest=1,releases={[1]={id=1,version="1",lines={"ok"}},
                [3]={id=3,version="3",lines={false}}}},Bad=true},subscriptions={Old=true},profiles=123}
            start(db)
            assert(AddonGazette.Register("Old",source(2,{2})))
            assert(#NS.Releases("Old")==2 and #NS.News()==1 and db.addons.Bad==nil)
            assert(db.dbVersion==1 and #NS.Catalog()==1)
            start({addons="bad",subscriptions="bad",profiles={X={title=42}}})
            assert(#NS.Catalog()==0)
        """)

    def test_unread_cleanup_and_cache_after_import(self):
        self.lua.execute("""
            local db={}
            start(db)
            assert(AddonGazette.Register("A",source(3,{1,2,3})))
            NS.SetSubscribed("A",true)
            NS.SetUnread("A",1,true)
            assert(#NS.News()[1].releases==2)
            assert(NS.Prune(1)==1 and #NS.Releases("A")==2)
            start(db)
            assert(AddonGazette.Register("A",source(4,{4})))
            assert(calls[2]==3 and NS.Releases("A")[1].id==4)
            assert(NS.UnreadCount("A")==3)
            NS.MarkRead(NS.News())
            assert(NS.Prune(1)==2 and #NS.Releases("A")==1 and db.addons.A.highest==4)
            start(db)
            assert(AddonGazette.Register("A",source(4,{})) and #calls==2)
            NS.ShowDemo(false)
            assert(#NS.News()==0)
        """)

    def test_latin1_search_keeps_utf8_offsets_and_multiplication_sign(self):
        fold = self.lua.eval("NS.Fold")
        for code in range(0xC0, 0xDF):
            char = chr(code)
            self.assertEqual(fold(char), char.lower())
            self.assertEqual(fold(char.lower()), char.lower())
        self.lua.execute("""
            start({})
            local line = "⚔ ÅØ × École | éCoLe ß 漢字"
            assert(#NS.Fold(line)==#line)
            assert(NS.Highlight(line, NS.Query("ÉCOLE"), true)==
                "⚔ ÅØ × |cff70dd70École|r || |cff70dd70éCoLe|r ß 漢字")
            local p=source(1,function()
                return {{id=1,version="1",headline="ESPAÑA",lines={line,"AÇÃO, CITTÀ, ÞING"}}}
            end)
            p.profile={title="Îles"}
            assert(AddonGazette.Register("Atlas",p))
            for _,term in ipairs({"îLES","españa","école","ação","città","þing","åø","×"}) do
                assert(#NS.Search(term)==1,term)
            end
            assert(#NS.Search("÷")==0 and #NS.Search("ecole")==0)
        """)

    def test_search_matches_displayed_short_labels_and_non_latin_case(self):
        self.lua.execute("""
            start({})
            local p=source(1,function() return {{id=1,version="1",
                changes={{type="added",text="Карта • Łódź • Αθήνα • Händler"}}}} end)
            assert(AddonGazette.Register("Sample",p))
            for _,word in ipairs({"Neu","Hinzugefügt","added","карта","łódź","αθήνα","händler"}) do
                assert(#NS.Search(word)==1,word)
                assert(#NS.Search(word,{kind="fixed"})==0)
            end
            assert(NS.Highlight("Проверка Карта!",NS.Query("карта"))=="Проверка |cff70dd70Карта|r!")
        """)

    def test_filtered_search_snippets_and_date_order(self):
        self.lua.execute("""
            start({})
            local a=source(2,function()
                return {{id=1,version="1",date="2025-01-02",lines={"Änderung |Hlink"}},
                    {id=2,version="2",date="2026-02-01",lines={"Änderung A"}}}
            end)
            a.profile={category="combat"}
            assert(AddonGazette.Register("A",a))
            assert(AddonGazette.Register("B",source(1,function()
                return {{id=1,version="1",date="2026-12-01",lines={"Änderung B"}}}
            end)))
            NS.SetSubscribed("A",true)
            assert(#NS.Search("änderung",{category="combat",subscribed=true})==2)
            assert(#NS.Search("änderung",{addon="A",unread=true})==1)
            assert(#NS.Search("",{category="combat"})==2)
            assert(#NS.Search("")==0)
            assert(NS.Search("änderung",{sort="date"})[1].name=="B")
            local snippet=NS.Highlight(NS.Search("änderung")[2].matchLine,"änderung",true)
            assert(snippet:find("|c",1,true) and snippet:find("||Hlink",1,true))
            NS.SetSubscribed("B",true)
            assert(NS.Feed()[1].name=="B")
        """)


    def test_catalog_profile_wraps_long_metadata_and_resets_pooled_labels(self):
        self.open_ui()
        self.lua.execute("""
            local ui, c = NS.UI, w.content
            mockWrap=true
            local function draw(info)
                ui.beginPage()
                ui.heading("Next", info)
                ui.divider()
                ui.endPage()
            end
            draw("Version 2")
            local title, byline = c.labels[1], c.labels[2]
            local short = c:GetHeight()
            assert(byline.point[4]>title.point[4] and byline.point[4]+byline:GetWidth()<=ui.contentWidth)
            draw(string.rep("Author ", 45))
            assert(byline.point[4]==title.point[4] and byline.point[5]<title.point[5])
            assert(-byline.point[5]+byline:GetStringHeight() < -c.rules[1].point[3])
            assert(c:GetHeight()>short)
            draw("Version 3")
            assert(c:GetHeight()==short and c.labels[2]==byline and byline.point[4]>title.point[4])
            draw(nil)
            assert(not byline:IsShown() and c.labelCount==1)
        """)

    def test_paginated_history_and_continuous_news_bound_widgets(self):
        self.open_ui()
        self.lua.execute("""
            local batch = {}
            for i=1,256 do
                local blocks={}
                for j=1,100 do blocks[j]={text="Note "..i.."."..j} end
                batch[i]={id=i,version=tostring(i),blocks=blocks}
            end
            assert(AddonGazette.Register("Big",source(256,function() return batch end)))
            NS.Open("catalog")
            click(w.content.cards[1])
            assert(w.page.text=="1 / 52" and w.content.labelCount < 520)
            for i=1,51 do click(w.next) end
            assert(#w.content.labels < 520 and w.page.text=="52 / 52")
            assert(w.content.folds[1].title.text=="1" and w.content.foldCount==1)
            NS.SetSubscribed("Big",true)
            for i=1,256 do NS.SetUnread("Big",i,true) end
            NS.Open("news")
            local c=w.content
            assert(not w.page:IsShown() and c.labelCount==0 and c.foldCount==2)
            local rendered,original=0,NS.UI.newsBody
            NS.UI.newsBody=function(release,inset)
                rendered=rendered+#release.lines
                return original(release,inset)
            end
            openMenu(w.newsView)[2].action()
            assert(rendered<400 and c.labels[1].text=="Note 256.1", "formatted offscreen notes")
            local height=c:GetHeight()
            assert(height>500000)
            for n=1,150 do
                w.scroll:SetVerticalScroll(math.floor((height-472)*n/150))
                assert(c.labelCount<=301 and #c.labels<520 and #c.folds<12, "unbounded widget pool")
            end
            assert(c.labels[c.labelCount].text=="Change 40" and NS.NewsCount()==257)
            assert(c.labels[c.labelCount-1].text=="Note 1.100")
            local offset=w.scroll:GetVerticalScroll()
            assert(c.folds[c.foldCount].key=="Next" and not hasPanelButton(c))
            local menu=openMenu(c.folds[c.foldCount].more)
            assert(#menu==2 and menu[2].text=="Versionsverlauf")
            menu[2].action()
            assert(w.back:IsShown())
            click(w.back)
            assert(w.scroll:GetVerticalScroll()==offset and c.labels[c.labelCount].text=="Change 40")
            openMenu(c.folds[c.foldCount].more)[1].action()
            assert(NS.UnreadCount("Big")==256 and NS.UnreadCount("Next")==0)
            assert(w.scroll:GetVerticalScroll()>500000)
            click(w.undo)
            assert(NS.NewsCount()==257 and w.scroll:GetVerticalScroll()==offset)
            markAll(w)
            assert(NS.NewsCount()==0 and c.labelCount==1)
            assert(w.scroll:GetVerticalScroll()==0, "empty state is above the viewport")
            click(w.undo)
            assert(NS.NewsCount()==257 and w.scroll:GetVerticalScroll()==offset)
            openMenu(w.newsView)[3].action()
            assert(c.foldCount==2 and c.labelCount==0 and w.scroll:GetVerticalScroll()==0)
        """)

    def test_welcome_uses_only_installed_readable_notes_after_downgrade(self):
        self.open_ui()
        self.lua.execute("""
            local db=NS.DB
            db.subscriptions={}
            start(db)
            C_AddOns={GetNumAddOns=function() return 1 end,
                GetAddOnInfo=function() return "Marker" end,
                GetAddOnMetadata=function() return "1" end}
            assert(not AddonGazette.Register("Broken",{}))
            NS.Open("news")
            assert(not w.newsLinks[1]:IsShown() and w.newsLinks[3]:IsShown())
            assert(AddonGazette.Register("Next",source(3,{3})))
            mockWrap=true
            NS.SetOption("fontSize",18)
            local c=w.content
            assert(c.logoCount==1 and w.newsLinks[1].text:find("Next"))
            assert(c.labels[c.labelCount].text=="Change 3")
            assert(not NS.HasSubscriptions() and NS.IsUnread("Next",40))
            click(w.newsLinks[1])
            assert(NS.IsSubscribed("Next") and not NS.IsSubscribed("Marker") and not NS.IsSubscribed("Broken"))
            assert(NS.IsUnread("Next",40))
        """)

    def test_welcome_refreshes_stale_selection_before_following(self):
        self.load_account()
        self.lua.execute("""
            AddonGazetteDB={}
            dispatch("ADDON_LOADED","AddonGazette")
            dispatch("PLAYER_ENTERING_WORLD",true,false)
            flush()
            NS.Open("news")
            local w=NS.UI.window
            local c=w.content
            assert(c.logoCount==0 and not NS.HasSubscriptions())
            local function add(name)
                local p=source(1,function() return {{id=1,version="1",
                    headline="Changes for "..name, changes={{type="fixed",text="Hilfe |r "..string.rep("Test ",200)}}}} end)
                p.profile={locale="deDE",title=name,logo=1234}
                assert(AddonGazette.Register(name,p))
            end
            add("Beta")
            flush()
            assert(c.logoCount==1 and c.logos[1].asset==1234 and w.newsLinks[1].text:find("Beta"))
            add("Alpha")
            click(w.newsLinks[1])
            assert(not NS.HasSubscriptions() and not NS.DB.welcomed)
            assert(c.logoCount==2 and w.newsLinks[1].text:find("2"))
            add("Delta")
            add("Charlie")
            mockWrap=true
            NS.SetOption("fontSize",18)
            flush()
            assert(c.logoCount==3 and w.newsLinks[1].text:find("4"))
            local last=c.labels[c.labelCount]
            assert(last.text:find("Hilfe ||r",1,true) and last:GetStringHeight()<=3*18)
            assert(-w.newsLinks[1].point[5]>=-last.point[5]+last:GetStringHeight())
            assert(NS.IsUnread("Alpha",1) and not NS.HasSubscriptions())
            click(w.newsLinks[1])
            assert(NS.NewsCount()==4 and not NS.IsSubscribed("AddonGazette"))
            assert(NS.IsSubscribed("Delta") and NS.IsSubscribed("Alpha"))
            NS.Open("news")
            assert(w.newsList and not w.newsLinks[1]:IsShown())
        """)

    def test_welcome_catalog_filter_and_star(self):
        self.open_ui()
        self.lua.execute("""
            NS.SetSubscribed("Next",false)
            NS.SetSubscribed("Late",false)
            NS.Open("news")
            assert(not hasPanelButton(w.content) and #w.newsLinks==3)
            for _,link in ipairs(w.newsLinks) do assert(link:IsShown()) end
            click(w.newsLinks[1])
            assert(NS.IsSubscribed("Next") and NS.DB.welcomed)
            NS.Open("catalog")
            typeText(w.catalogSearch,"zzz")
            assert(w.content.cardCount==0)
            typeText(w.catalogSearch,"next")
            local card=w.content.cards[1]
            assert(card:IsShown() and card.addon=="Next")
            click(card.star)
            assert(not NS.IsSubscribed("Next"))
            click(card)
            openMenu(w.content.folds[1].more)[1].action()
            assert(not NS.IsUnread("Next",40))
            openMenu(w.content.folds[1].more)[1].action()
            assert(NS.IsUnread("Next",40))
        """)

    def test_unsupported_catalog_is_local_read_only_and_searchable(self):
        self.open_ui()
        self.lua.execute("""
            local installed = {
                {name="Next"}, {name="TOCOnly", ["X-AddonGazette"]="1"},
                {name="QuestieDB", Group="Questie"},
                {name="Questie", title="Questie|cFF00FF00 v12.19.1|r", Version="12.19.1",
                    IconTexture="1234", notes="Quest helper |Htest"},
                {name="AudioPack", ["X-Part-Of"]="Questie"},
                {name="Internal", security="SECURE"}, {name="Blizzard_Test"},
                {name="Broken"}, {name="Archive"}, {name="Extra", title="Zed", reason="DISABLED"},
            }
            C_AddOns = {
                GetNumAddOns=function() return #installed end,
                GetAddOnInfo=function(id)
                    for i, a in ipairs(installed) do
                        if id==i or id==a.name then
                            return a.name, a.title or a.name, a.notes, not a.reason, a.reason, a.security
                        end
                    end
                end,
                GetAddOnMetadata=function(i,key) return installed[i][key] end,
            }
            assert(AddonGazette.Register("Archive",source(1,{1})))
            start(NS.DB)
            assert(AddonGazette.Register("Next",source(40,{40})))
            assert(not AddonGazette.Register("Broken",source(1,{})))
            NS.Open("catalog")
            local c, tab = w.content, w.catalogTabs[8]
            assert(c.cardCount==4 and tab:IsShown())
            click(tab)
            assert(w.catalogHeading.text=="Nicht unterstützte Add-ons" and c.cardCount==2)
            assert(c.labelCount==1 and c.labels[1].text:find("Entwickler"))
            local card = c.cards[1]
            assert(card.addon=="Questie" and card.label.text=="Questie" and card.logo.asset==1234)
            assert(card.info.text=="12.19.1" and c.cards[2].info.text=="Inaktiv")
            assert(not card.star:IsShown() and not card.star:IsEnabled())
            click(card)
            assert(not NS.UI.state.addon and not NS.IsSubscribed("Questie"))
            card.scripts.OnEnter(card)
            assert(GameTooltip.description=="Quest helper ||Htest")
            typeText(w.catalogSearch,"extra")
            assert(c.cardCount==1 and card.label.text=="Zed" and not GameTooltip:IsOwned(card))
            typeText(w.catalogSearch,"missing")
            assert(c.cardCount==0 and c.labels[1].text=="Keine passenden Addons gefunden.")
            typeText(w.catalogSearch,"quest")
            assert(c.cardCount==1 and #NS.Catalog()==4)
            assert(AddonGazette.Register("Questie",source(1,{1})))
            NS.Refresh()
            assert(c.cardCount==0)
            click(w.catalogTabs[2])
            assert(c.cardCount==1 and card.star:IsShown() and card.star:IsEnabled())
            assert(card.logo.asset==133741 and card:IsEnabled())
            click(card)
            assert(NS.UI.state.addon=="Questie")
            NS.Open("search")
            w.dropdowns.category:GenerateMenu()
            assert(not w.dropdowns.category.options["Nicht unterstützte Add-ons"])
        """)

    def test_unsupported_catalog_empty_and_hidden_in_demo(self):
        self.open_account()
        self.lua.execute("""
            NS.Open("catalog")
            click(w.catalogTabs[8])
            assert(w.content.cardCount==0 and w.content.labelCount==1)
            SlashCmdList.ADDONGAZETTE("demo")
            assert(not w.catalogTabs[8]:IsShown() and #w.catalogList.items==20)
            click(w.exitDemo)
            assert(w.catalogTabs[8]:IsShown())
        """)

    def test_unsupported_catalog_uses_character_state_and_native_atlas(self):
        self.lua.execute('function GetLocale() return "enUS" end')
        self.open_account()
        self.lua.execute("""
            function UnitGUID(unit) assert(unit=="player"); return "Character" end
            C_AddOns = {
                GetNumAddOns=function() return 1 end,
                GetAddOnInfo=function() return "Tool4","Tool4" end,
                GetAddOnMetadata=function(i,key)
                    return ({Version="4",IconAtlas="QuestNormal",Group="Tool4"})[key]
                end,
                IsAddOnLoadable=function(i,character)
                    assert(character=="Character")
                    return false,"DISABLED"
                end,
            }
            C_Texture={GetAtlasInfo=function(atlas) return atlas=="QuestNormal" end}
            NS.Open("catalog")
            local card=w.content.cards[1]
            card.logo.SetAtlas=function(self,atlas) self.atlas=atlas end
            click(w.unsupportedTab)
            assert(w.catalogHeading.text=="Unsupported Addons")
            assert(card.info.text=="4  ·  Inactive" and card.label.text=="Tool4")
            assert(card.logo.atlas=="QuestNormal" and w.content.labels[1].text:find("developer"))
        """)

    def test_catalog_alignment_and_patch_note_columns(self):
        self.open_ui()
        self.lua.execute("""
            NS.Open("catalog")
            local ui, w = NS.UI, AddonGazetteWindow
            local tab = w.catalogTabs[1]
            local edge = tab.point[3] - tab:GetHeight()
            assert(w.catalogSearch.point[5] == edge + tab:GetHeight()/2)
            assert(w.scroll.point[3] <= edge - 20)
            assert(w.catalogCount.point[2] == w.catalogHeading)

            local c = w.content
            ui.beginPage()
            ui.historyRow("Next", {id=1,version="1",headline="First release",
                lines={"First", "Second"}, kinds={"new", "improved"}}, true, "first")
            ui.endPage()
            local title, added, first, changed, second = unpack(c.labels, 1, 5)
            assert(c.labelCount==5 and title.text=="|cff70dd70First|r release")
            assert(added.text:find("Neu") and first.text=="|cff70dd70First|r")
            assert(changed.text:find("Geändert") and second.text=="Second")
            assert(title.point[5] > first.point[5] and first.point[5] > second.point[5])
            assert(added.point[4]==54 and added.point[5]==first.point[5])
            assert(first.point[4] > added.point[4]+added.width and first.point[4]==second.point[4])
            assert(first.width + first.point[4] <= ui.contentWidth - 12)
            ui.beginPage()
            ui.newsBody({lines={"First", "Second"},
                blocks={{markdown="**First**"},{markdown="**Second**"}}}, 54, "first")
            ui.endPage()
            assert(title.text=="|cff70dd70First|r" and added.text=="|cffffd100Second|r")
            assert(not first:IsShown() and not second:IsShown())
        """)

    def test_structured_changes_diagnostics_and_live_status(self):
        self.lua.execute("""
            local changes={{type="fixed",text="|Hliteral"}, {type="new",text="One tab"}}
            local p=source(1,function()
                return {{id=1,version="1",changes=changes,lines={"Legacy"}}}
            end)
            p.profile={title="Demo",author="Author",locale="deDE"}
            local db={}
            start(db,{{"Example",p}})
            assert(AddonGazette.apiVersion==1 and AddonGazette.apiMinorVersion==1 and AddonGazette.features.structuredChanges)
            assert(AddonGazette.features.providerMetadata and AddonGazette.features.diagnostics)
            local status=AddonGazette.GetStatus("Example")
            assert(status.state=="ready" and status.highest==1 and status.current==1)
            status.highest=33
            changes[1].type="unsupported"
            assert(AddonGazette.GetStatus("Example").highest==1)
            assert(NS.Profile("Example").author=="Author")
            assert(NS.Releases("Example")[1].kinds[1]=="fixed")
            assert(NS.Releases("Example")[1].kinds[2]=="added")
            assert(#NS.Search("literal",{kind="fixed"})==1)
            assert(#NS.Search("literal",{kind="new"})==0)
            start(db)
            assert(AddonGazette.GetStatus("Example").state=="archived")
            assert(NS.Profile("Example").locale=="deDE")
            assert(not AddonGazette.Register("Broken",p))
            assert(AddonGazette.GetStatus("Broken").error=="invalid_batch")
            assert(AddonGazette.GetStatus("Broken").detail=="changes[1]")
            changes[1].type="important"
            assert(NS.Retry("Broken") and AddonGazette.GetStatus("Broken").state=="ready")
            p.profile.locale="oops"
            assert(not AddonGazette.Register("Bad",p))
            assert(AddonGazette.GetStatus("Bad").error=="invalid_profile")
            assert(AddonGazette.GetStatus("missing").state=="unknown")
        """)

    def test_examples_from_github_docs(self):
        def snippet(section, file="API.md"):
            doc = (ROOT / "docs" / file).read_text()
            start = doc.index(section + "\n")
            return re.search(r"```lua\n(.*?)\n```", doc[start:], re.S)[1]

        template = (ROOT / "examples/Structured/GazetteProvider.lua").read_text()
        for queued in (False, True):
            with self.subTest(queued=queued):
                self.lua.execute("AddonGazette=nil; AddonGazettePendingV1=nil")
                if not queued:
                    self.lua.execute("start({})")
                self.lua.execute(template, "Sample")
                if queued:
                    self.lua.execute("start({},AddonGazettePendingV1)")
                self.lua.execute("""
                    assert(AddonGazette.GetStatus("Sample").state=="ready")
                    local list=NS.Releases("Sample")
                    assert(#list==2 and list[1].kinds[1]=="added")
                    assert(NS.Profile("Sample").locale=="enUS")
                """)
        self.lua.execute("print=function(name,state) assert(name=='Sample' and state=='ready') end")
        self.lua.execute(snippet("## Diagnostics"), "Sample")
        self.lua.execute(snippet("## Validate a batch"))
        self.lua.execute('assert(AddonGazette.GetStatus("MyAddon").state=="unknown")')
        self.lua.execute("\n".join(("local addonName='FromDocs'", snippet("## Quickstart"),
                         snippet("### The fetch callback"), snippet("## Registration"), "assert(ok and not code)")))
        self.lua.execute(snippet("### Structured changes") + """
            assert(#release.lines==4 and release.lines[3]==release.changes[3].text)
            assert(AddonGazette.Register("Typed",{
                schemaVersion=1.1,currentVersion=release.version,currentReleaseId=release.id,
                getReleases=function() return {release} end,
            }))
        """)
        self.lua.execute(snippet("### Formatted blocks") + "\n" + snippet("## Addon profile") + """
            local p=source(1,function() return {{id=1,version="1",blocks=blocks}} end)
            p.profile=profile
            assert(AddonGazette.Register("Styled",p))
        """)

    def test_position_scale_settings_and_search_debounce(self):
        self.open_ui()
        self.lua.execute("""
            w.cx,w.cy=1200,675
            w.scripts.OnDragStart(w)
            w.scripts.OnDragStop(w)
            assert(NS.DB.windowX==0.125 and NS.DB.windowY==0.125)
            NS.SetOption("scale",1.2)
            assert(w:GetScale()==1.2)
            NS.SetOption("forgetPosition",true)
            assert(NS.DB.windowX==nil and NS.DB.windowY==nil)
            UIParent.width=700
            NS.Refresh()
            assert(w:GetScale()<=700/1056)
            NS.SetOption("pageSize",0)
            assert(NS.DB.pageSize==5)
            NS.CycleOption("fontSize")
            assert(NS.DB.fontSize==16)
            NS.Open("search")
            local old, calls=NS.Search,0
            NS.Search=function(...) calls=calls+1; return old(...) end
            for _,text in ipairs({"C","Ch","Change"}) do
                w.search:SetText(text)
                w.search.scripts.OnTextChanged(w.search,true)
            end
            assert(calls==0)
            flush()
            assert(calls==1 and w.content.buttonCount==20)
            w.onlyUnread:SetChecked(true)
            click(w.onlyUnread)
            assert(w.content.buttonCount==1)
            assert(w.content.buttons[1].snippet.text:find("|cff70dd70Change|r",1,true))
            choose(w.dropdowns.addon,"Next")
            choose(w.dropdowns.sort,"Datum")
            assert(NS.UI.state.filters.addon=="Next" and NS.UI.state.filters.sort=="date")
        """)

    def test_cleanup_retains_unread_and_downgrade(self):
        self.lua.execute("""
            local db={}
            start(db)
            local ids={}
            for n=1,30 do ids[n]=n end
            assert(AddonGazette.Register("Demo",source(30,ids)))
            NS.SetUnread("Demo",2,true)
            db.autoClean=true
            start(db)
            assert(AddonGazette.Register("Demo",source(3,{})))
            assert(#NS.Releases("Demo")==22 and NS.IsUnread("Demo",2))
            assert(db.addons.Demo.releases[3] and db.addons.Demo.highest==30)
            assert(#calls==1 and NS.Prune(20,true)==0)
        """)

    def test_localized_notifications_and_mute(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text())
        self.lua.execute("""
            function IsLoggedIn() return true end
            combat=true
            function InCombatLockdown() return combat end
            AddonGazetteDB={chat=true,sound=true,subscriptions={A=true,B=true},muted={B=true}}
            AddonGazettePendingV1={{"A",source(2,{1,2})},{"B",source(1,{1})}}
            SOUNDKIT={MAP_PING=1}
            sounds,messages=0,0
            function PlaySound(id) assert(id==1); sounds=sounds+1 end
            function print(line) assert(line:find("1 ",1,true)); messages=messages+1 end
            Minimap=CreateFrame("Frame")
        """)
        self.load_window()
        for module in ("UI/Settings", "UI/Launcher", "GazetteProvider", "Core/Startup"):
            self.load(ADDON / f"{module}.lua", "AddonGazette")
        self.lua.execute("""
            dispatch("ADDON_LOADED","AddonGazette")
            flush()
            local button=AddonGazetteMinimapButton
            assert(button.badge.text=="2" and button.glow:IsShown() and sounds==0 and messages==0)
            button.scripts.OnEnter(button)
            assert(GameTooltip.lastRow[1]=="B" and GameTooltip.lastRow[2]=="1")
            combat=false
            dispatch("PLAYER_REGEN_ENABLED")
            dispatch("PLAYER_REGEN_ENABLED")
            assert(sounds==1 and messages==1)
            button.scripts.OnClick(button,"MiddleButton")
            assert(NS.UI.state.view=="catalog" and NS.IsOpen())
            NS.Open("news")
            markAll(AddonGazetteWindow)
            assert(not button.badge:IsShown() and not button.glow:IsShown())
        """)

    def test_long_translations_highlight_and_markup(self):
        self.open_ui()
        self.lua.execute("""
            local title=string.rep("Ä",48)
            local value=string.rep("界",300).."selten |Hitem:1|"..string.rep("ö",500)
            local p=source(1,function()
                return {{id=1,version="1",headline=string.rep("Ä",120),lines={value}}}
            end)
            p.profile={title=title}
            assert(AddonGazette.Register("Wide",p))
            NS.Open("catalog")
            typeText(w.catalogSearch,title)
            assert(w.content.cardCount==1)
            w.content.cards[1].scripts.OnEnter(w.content.cards[1])
            assert(GameTooltip.title==title)
            NS.Open("search")
            typeText(w.search,"selten")
            local row=w.content.buttons[1]
            excerpt=row.snippet.text
            assert(excerpt:find("||Hitem:1||",1,true))
            assert(#excerpt<200 and row.title.text:find(title,1,true))
            click(row)
            assert(w.content.labels[w.content.labelCount].text:find("|cff70dd70selten|r",1,true))
        """)
        # Lupa decodes to Unicode here, so broken UTF-8 at either edge fails.
        excerpt = self.lua.globals().excerpt
        self.assertTrue(excerpt.startswith("…界") and excerpt.endswith("ö…"))

    def test_date_fallback_and_extreme_payloads(self):
        self.lua.execute("""
            function date() return "2026-03-05" end
            start({})
            local entries={
                {id=1,version="1",date="Dec 11, 2025",lines={"a"}},
                {id=2,version="2",date="29.02.2024",lines={"b"}},
                {id=3,version="3",date="2025-02-29",lines={"c"}},
            }
            assert(AddonGazette.Register("Dates",source(3,function() return entries end)))
            local results=NS.Search("Dates",{sort="date"})
            assert(results[1].sortDate=="2026-03-05")
            assert(results[2].sortDate=="2025-12-11" and results[3].sortDate=="2024-02-29")
            local changes={}
            for n=1,192 do changes[n]={type="new",text=string.rep("a",2048)} end
            assert(not AddonGazette.Register("TooBig",source(2,function()
                return {{id=1,version="1",changes=changes},{id=2,version="2",changes=changes}}
            end)))
            assert(AddonGazette.GetStatus("TooBig").detail=="size" and #NS.Releases("TooBig")==0)
            changes[193]=changes[1]
            assert(not AddonGazette.Register("TooBig",source(1,function()
                return {{id=1,version="1",changes=changes,lines={"fallback"}}}
            end)))
            assert(AddonGazette.GetStatus("TooBig").detail=="changes")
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
        # Next! has a private namespace, including its own localization helpers.
        def load_next(file):
            self.lua.execute(
                'assert(loadstring(...))("QuestTargets", NextNS)',
                (addon / file).read_text(encoding="utf-8-sig"),
            )
            # Recent Next! versions register after loading their settings.
            if file == "GazetteProvider.lua":
                self.lua.execute("if NextNS.RegisterGazette then NextNS.RegisterGazette() end")

        self.lua.execute("""
            date = os.date
            NextNS = {}
            installed = "1.8.5-preview.test"
            C_AddOns = {GetAddOnMetadata=function(_,field)
                return field=="Version" and installed or "Next!"
            end}
            function GetLocale() return "deDE" end
        """)
        if (addon / "Locale.lua").is_file():
            load_next("Locale.lua")
        load_next("PatchNotesData.lua")
        load_next("GazetteProvider.lua")
        self.lua.execute("""
            local pending = AddonGazettePendingV1
            assert(pending[1][1] == "QuestTargets")
            start({}, pending)
            local entries = NS.Releases("QuestTargets")
            assert(#entries > 5 and entries[1].version == "1.8.5")
            assert(entries[1].lines[2]:find("Mrrml", 1, true))
            assert(entries[1].blocks[1].size == 16 and entries[1].blocks[2].markdown:find('**Next Intro:**', 1, true))
            saved={}
            start(saved)
        """)
        load_next("GazetteProvider.lua")
        self.lua.execute("""
            assert(NS.Releases("QuestTargets")[1].version == "1.8.5")
            installed = NextNS.PatchNotesData.deDE[1].version
            start(saved)
        """)
        load_next("GazetteProvider.lua")
        self.lua.execute("""
            assert(NS.Releases("QuestTargets")[1].version == installed)
            assert(#NS.Search("Mrrml")>0)
            NS.SetSubscribed("QuestTargets",true)
            local feed=NS.Feed()
            assert(#feed>0 and feed[1].release.version==installed)
            assert(feed[1].sortDate and feed[1].sortDate:match("^%d%d%d%d%-%d%d%-%d%d$"))
        """)

        self.lua.execute("""
            local entries=NS.Releases("QuestTargets")
            installed=entries[2].version
            anchor=entries[1].id
            NS.MarkRead(NS.News())
            NS.Prune(1)
            assert(#NS.Releases("QuestTargets")==1)
            start(saved)
        """)
        load_next("GazetteProvider.lua")
        self.lua.execute("""
            local entries=NS.Releases("QuestTargets")
            assert(#entries==2 and entries[2].version==installed, "Next! downgrade missing")
            assert(AddonGazette.GetStatus("QuestTargets").highest==anchor and #NS.News()==0)
        """)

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
        self.load(ADDON / "UI/Settings.lua", "AddonGazette")
        self.load(ADDON / "UI/Launcher.lua", "AddonGazette")
        self.load(ADDON / "GazetteProvider.lua", "AddonGazette")
        self.load(main, "AddonGazette")
        self.lua.execute("""
            local frame = frames[1]
            frame:handler("ADDON_LOADED", "AddonGazette")
            frame:handler("PLAYER_LOGIN")
            frame:handler("PLAYER_ENTERING_WORLD", true, false)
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

    def test_catalog_opens_recent_history_and_offers_version_overview(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text(encoding="utf-8"))
        self.lua.execute("""
            NS.DB = {}
            start(NS.DB)
            local provider = source(3, {1, 2, 3})
            provider.profile = {category="quests", description="Quest navigation", logo=1234}
            assert(AddonGazette.Register("Next", provider))
        """)
        self.load(ADDON / "Dev/Demo.lua", "AddonGazette")
        self.load_window()
        self.lua.execute("""
            NS.Open("catalog")
            local window = AddonGazetteWindow
            local function clickRow(index)
                local row = window.content.cards[index]
                if not row or not row:IsShown() then row = window.content.folds[index] end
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
            assert(window.content.cards[1].logo:GetWidth() == 48)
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
                "a three-release history should fit on the first page in descending order")
            assert(window.overview:IsShown())
            window.overview.scripts.OnClick(window.overview)
            local row=window.content.folds[1]
            assert(not textPosition("Change 3") and row.title.text=="3" and row.preview.text=="Change 3")
            clickRow(2)
            assert(window.content.foldCount==3 and textPosition("Change 2") and not textPosition("Change 3"))
            clickRow(2)
            assert(row.title.text=="3" and row.preview.text=="Change 3" and not textPosition("Change 2"))
            window.overview.scripts.OnClick(window.overview)
            assert(textPosition("Change 3") and textPosition("Change 1"))
            NS.SetSubscribed("Next", true)
            NS.Open("news")
            assert(window.content.folds[1].logo:IsShown() and window.content.folds[1].logo.asset == 1234)

            NS.ShowDemo(true)
            NS.Open("catalog")
            assert(#window.catalogList.items == 20 and window.content.cards[1]:IsShown())
            assert(window.content:GetHeight() > 500)
            assert(not window.previous:IsShown() and not window.next:IsShown() and not window.page:IsShown())
            window.scroll:SetVerticalScroll(240)
            questTab.scripts.OnClick(questTab)
            assert(window.content.cardCount == 4 and not window.content.cards[5]:IsShown())
            assert(window.scroll.scrollOffset == 0 and window.content:GetHeight() < 300)
            local subscriptionsTab, allTab = window.catalogTabs[1], window.catalogTabs[2]
            assert(window.subscriptionDivider:IsShown())
            subscriptionsTab.scripts.OnClick(subscriptionsTab)
            assert(window.catalogHeading.text == "Abonniert" and #window.catalogList.items == 15)
            local subscribedAddon = window.content.cards[1].addon
            clickRow(1)
            openMenu(window.subscribe)[2].action()
            window.back.scripts.OnClick(window.back)
            assert(#window.catalogList.items == 14 and not NS.IsSubscribed(subscribedAddon))
            allTab.scripts.OnClick(allTab)
            assert(#window.catalogList.items == 20)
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
        self.load_window()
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
            assert(first.align == "LEFT" and first.path == "Standard.ttf" and first.color[2] == 240/255)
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

    def test_demo_histories_are_distinct_and_localized_in_both_languages(self):
        self.load(ADDON / "Dev/Demo.lua", "AddonGazette")
        self.lua.execute("""
            start({})
            local english={}
            for _,locale in ipairs({"enUS","deDE"}) do
                function GetLocale() return locale end
                NS.ShowDemo(true)
                local versions, headlines, bodies, dates = {}, {}, {}, {}
                local total, dateCount = 0, 0
                for _,name in ipairs(NS.Catalog()) do
                    local profile, status, releases = NS.Profile(name), NS.Status(name), NS.Releases(name)
                    assert(profile.locale==locale and status.ready)
                    assert(status.version==releases[1].version and status.current==releases[1].id)
                    assert(not versions[status.version],"shared installed version "..status.version)
                    versions[status.version]=true
                    if not dates[releases[1].date] then dateCount=dateCount+1 end
                    dates[releases[1].date]=true
                    local seen={}
                    for i,r in ipairs(releases) do
                        assert(r.locale==locale and not seen[r.version])
                        seen[r.version]=true
                        assert(i==1 or (r.id < releases[i-1].id and r.date < releases[i-1].date))
                        local body=table.concat(r.lines," ")
                        assert(r.headline and not headlines[r.headline],"missing or repeated demo headline")
                        assert(not bodies[body] and body~=r.headline,"repeated demo text")
                        headlines[r.headline],bodies[body]=true,true
                        local key=name.."/"..r.version
                        if locale=="enUS" then
                            english[key]={date=r.date,headline=r.headline,body=body}
                        else
                            local en=assert(english[key])
                            assert(en.date==r.date and en.headline~=r.headline and en.body~=body,key)
                        end
                        total=total+1
                    end
                end
                assert(total==60 and dateCount>=10)
                local groups, unread = NS.Feed()
                assert(#groups==15 and unread==30)
                local sizes,formats,kinds={},{},{}
                for _,group in ipairs(groups) do
                    sizes[#group.releases]=true
                    local r=group.release
                    if r.kinds then
                        for _,kind in ipairs(r.kinds) do kinds[kind]=true end
                    elseif not r.blocks then formats.lines=true
                    elseif r.blocks[1].markdown then formats.markdown=true
                    else formats.blocks=true end
                end
                for i=1,5 do assert(sizes[i],"missing group size "..i) end
                assert(kinds.added and kinds.changed and kinds.fixed and kinds.important)
                assert(kinds.security and kinds.deprecated and kinds.removed)
                assert(formats.lines and formats.markdown and formats.blocks)
                NS.ShowDemo(false)
            end
        """)

    def test_demo_daily_news_separates_earlier_updates_from_read_history(self):
        self.open_account()
        self.lua.execute("""
            local live=NS.NewsCount(true)
            SlashCmdList.ADDONGAZETTE("demo")
            NS.Open("news")
            local c=w.content
            assert(w.headline.text==NS.NewsCaption(30,15) and not hasPanelButton(c))
            local group=NS.Feed()[1]
            assert(NS.Title(group.name)=="Quest Atlas" and #group.releases==5)
            local history=NS.Releases(group.name)
            assert(#history==6 and not NS.IsUnread(group.name,history[6].id))
            assert(c.folds[1].detail.text:find(history[1].version,1,true))
            click(c.folds[1])
            assert(c.labels[1].text==history[1].headline and c.folds[2].title.text:find("4"))
            click(c.folds[2])
            assert(c.folds[3].title.text:find(history[2].version,1,true))
            click(c.folds[3])
            assert(NS.NewsCount()==30 and not hasPanelButton(c) and c.folds[3].more:IsShown())
            openMenu(c.folds[3].more)[1].action()
            assert(NS.NewsCount()==29 and not NS.IsUnread(group.name,history[2].id))
            click(w.undo)
            assert(NS.NewsCount()==30 and NS.IsUnread(group.name,history[2].id))
            assert(#NS.Search("Quest",{addon=group.name,kind="fixed",unread=true})>0)
            click(w.newsExit)
            assert(NS.NewsCount()==live)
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
                assert(#releases >= 2)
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
            start({})
            Settings = {
                RegisterCanvasLayoutCategory = function(panel, title)
                    assert(title == "Addon Gazette")
                    return { panel = panel, GetID = function() return 42 end }
                end,
                RegisterAddOnCategory = function(category) settingsCategory = category end,
                OpenToCategory = function(id) openedCategory = id end,
            }
            NS.ToggleLive = function() openedGazette = true end
        """)
        launcher = ADDON / "UI/Launcher.lua"
        self.assertTrue(launcher.is_file(), "Gazette launcher is missing")
        self.load_window()
        self.load(ADDON / "UI/Settings.lua", "AddonGazette")
        self.load(launcher, "AddonGazette")
        self.lua.execute("""
            NS.SetupLauncher()
            local button = AddonGazetteMinimapButton
            assert(button:IsShown() and button.template == "MiniMapButtonTemplate")
            local icon = AddonGazetteMinimapButtonIcon
            assert(icon.asset=="Interface/AddOns/AddonGazette/Media/AddonGazette-Minimap.tga")
            assert(icon.width==24 and icon.height==24 and icon.mask.allPoints==icon)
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
            local ids={}
            for n=1,24 do ids[n]=n end
            assert(AddonGazette.Register("Archive",source(24,ids)))
            click(panel.clean)
            assert(panel.preview==4 and panel.cancel:IsShown() and #NS.Releases("Archive")==24)
            click(panel.cancel)
            assert(panel.preview==nil and #NS.Releases("Archive")==24)
            click(panel.clean)
            click(panel.clean)
            assert(#NS.Releases("Archive")==20 and not panel.cancel:IsShown())
        """)

    def test_v11_category_filters_in_both_languages_and_legacy_archive(self):
        self.lua.execute("""
            local kinds={"added","changed","deprecated","removed","fixed","security"}
            local labels={"Hinzugefügt","Geändert","Veraltet","Entfernt","Behoben","Sicherheit"}
            local rows={}
            for i,key in ipairs(kinds) do
                rows[i]={id=i,version=tostring(i),changes={{type=key,text="Entry"}}}
            end
            rows[7]={id=7,version="7",changes={{type="new",text="Earlier"}}}
            local p=source(7,function() return rows end)
            p.schemaVersion=1.1
            start({},{{"Sample",p}})
            assert(AddonGazette.apiVersion==1 and AddonGazette.apiMinorVersion==1)
            assert(AddonGazette.schemaVersion==1.1 and AddonGazette.features.keepAChangelog)
            assert(AddonGazette.GetStatus("Sample").state=="ready")
            for i,kind in ipairs(kinds) do
                assert(#NS.Search("Entry",{kind=kind})==1)
                assert(NS.Search("Entry",{kind=kind})[1].release.id==i)
                assert(#NS.Search(labels[i],{kind=kind})>0)
                assert(#NS.Search(kind,{kind=kind})>0)
            end
            assert(#NS.Search("Earlier",{kind="added"})==1)
            assert(#NS.Search("Sicherheit",{kind="removed"})==0)
            assert(#NS.Search("Entry",{kind="important"})==0)
        """)

    def test_yanked_status_in_history_cached_updates_and_atomic_validation(self):
        self.lua.execute("""
            local db={}
            start(db)
            local p=source(1,{1})
            assert(AddonGazette.Register("A",p))
            NS.SetSubscribed("A",true)
            assert(NS.NewsCount()==1)
            start(db)
            local update=source(3,{2})
            update.schemaVersion=1.1
            update.yankedIds={1}
            assert(not AddonGazette.Register("A",update))
            assert(not NS.GetRelease("A",1).yanked and NS.IsUnread("A",1))
            update.getReleases=function(after)
                assert(after==1)
                return {{id=2,version="2",yanked=true,lines={"Withdrawn"}},
                        {id=3,version="3",lines={"Current"}}}
            end
            assert(AddonGazette.Register("A",update))
            assert(NS.GetRelease("A",1).yanked and NS.GetRelease("A",2).yanked)
            assert(#NS.Search("Zurückgezogen")==2 and #NS.Search("yanked")==2)
            assert(NS.NewsCount()==1 and NS.IsUnread("A",3))
            NS.SetUnread("A",1,true)
            assert(not NS.IsUnread("A",1))
            start(db)
            assert(not AddonGazette.Register("A",p))
            assert(AddonGazette.GetStatus("A").issue.code=="yanked_current")
            local ok,err,detail=AddonGazette.Validate("A",p,{{id=1,version="1",yanked=true,lines={"Bad"}}})
            assert(not ok and detail.code=="yanked_current")
            for _,bad in ipairs({{1},{1,1},{[2]=1},{"x"}}) do
                p.yankedIds=bad
                assert(not AddonGazette.Validate("A",p,{{id=1,version="1",lines={"Bad"}}}))
            end
        """)

    def test_withdrawal_cancels_stale_undo_and_hides_unread_button(self):
        self.lua.execute((ROOT / "tests" / "wow_mock.lua").read_text())
        self.lua.execute("""
            start({})
            local p=source(2,{1,2})
            assert(AddonGazette.Register("Atlas",p))
            NS.SetSubscribed("Atlas",true)
            NS.SetUnread("Atlas",2,false)
            NS.SetUnread("Atlas",1,true)
            NS.MarkRead(NS.News(),true)
            assert(NS.CanUndo())
            p.yankedIds={1}
            assert(AddonGazette.Register("Atlas",p))
            assert(not NS.CanUndo() and NS.NewsCount()==0)
        """)
        self.load_window()
        self.lua.execute("""
            NS.Open("catalog")
            local window=AddonGazetteWindow
            local card=window.content.cards[1]
            card.scripts.OnClick(card)
            assert(window.content.folds[1].more:IsShown() and not window.content.folds[2].more:IsShown())
            window.overview.scripts.OnClick(window.overview)
            local old=window.content.folds[2]
            assert(old.title.text:find("Zurückgezogen",1,true))
            old.scripts.OnClick(old)
            assert(not hasPanelButton(window.content) and not old.more:IsShown())
            assert(window.content.folds[1].more:IsShown() and old.row.expanded)
        """)
