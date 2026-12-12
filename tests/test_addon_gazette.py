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
            flush()
            SlashCmdList.ADDONGAZETTE("")
            local w=AddonGazetteWindow
            assert(w.content.actions[1].text=="Try the demo")
            click(w.content.actions[1])
            assert(NS.IsDemo() and w.content.cardCount==20 and #NS.Search("preview")>0)
            NS.UI.tabs[3].frame.activate(nil,"LeftButton",true)
            choose(w.dropdowns.kind,"Fixed")
            assert(w.content.buttonCount==5)
            click(w.content.buttons[1])
            assert(w.content.labels[1].text:len()>0)
            click(w.exitDemo)
            assert(not NS.IsDemo() and w.content.cardCount==0 and NS.NewsCount()==0)
            assert(not NS.UI.state.filters.kind)
            dispatch("DISPLAY_SIZE_CHANGED")
            assert(w:GetWidth()==940 and w:GetHeight()==620)
        """)

    def load_window(self):
        for module in ("Navigation", "PatchNotes", "Catalog", "DailyNews", "Search", "Window"):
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

    def test_only_confirm_rendered_news(self):
        self.open_ui()
        self.lua.execute("""
            assert(AddonGazette.Register("Late",source(1,{1})))
            click(w.approve)
            assert(#NS.News()==1 and NS.News()[1].name=="Late")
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
            click(w.back)
            assert(w.search:IsShown() and w.search:GetText()=="Next")
            assert(w.content.buttons[1].title.text==hit and w.scroll:GetVerticalScroll()==38)
            NS.Open("catalog")
            w.scroll:SetVerticalScroll(20)
            click(w.content.cards[1])
            click(w.overview)
            click(w.next)
            local version=w.content.buttons[1].title.text
            click(w.content.buttons[1])
            click(w.back)
            assert(w.content.buttons[1].title.text==version and w.page.text:sub(1,1)=="2")
            click(w.back)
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


    def test_paginated_history_and_news_bound_widgets(self):
        self.open_ui()
        self.lua.execute("""
            local batch = {}
            for i=1,256 do
                local blocks={}
                for j=1,100 do blocks[j]={text="Note "..j} end
                batch[i]={id=i,version=tostring(i),blocks=blocks}
            end
            assert(AddonGazette.Register("Big",source(256,function() return batch end)))
            NS.Open("catalog")
            click(w.content.cards[1])
            assert(w.page.text=="1 / 52" and w.content.labelCount < 520)
            for i=1,51 do click(w.next) end
            assert(#w.content.labels < 520 and w.page.text=="52 / 52")
            assert(w.content.labels[3].text=="1")
            NS.SetSubscribed("Big",true)
            for i=1,256 do NS.SetUnread("Big",i,true) end
            NS.Open("news")
            assert(#w.displayedNews==5 and #w.content.labels<530)
            click(w.approve)
            assert(NS.UnreadCount("Big")==251 and NS.UnreadCount("Next")==1)
            click(w.undo)
            assert(NS.UnreadCount("Big")==256)
            click(w.content.actions[1])
            assert(#w.displayedNews==4)
            click(w.approve)
            assert(NS.IsUnread("Big",256))
            NS.SetOption("latestOnly",true)
            assert(#NS.Feed()==2)
            click(w.content.actions[4])
            assert(NS.UnreadCount("Big")==0 and NS.UnreadCount("Next")==1)
            click(w.undo)
            assert(NS.UnreadCount("Big")==252)
        """)

    def test_welcome_catalog_filter_and_star(self):
        self.open_ui()
        self.lua.execute("""
            NS.SetSubscribed("Next",false)
            NS.SetSubscribed("Late",false)
            NS.Open("news")
            assert(w.content.actionCount==3)
            click(w.content.actions[1])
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
            click(w.content.actions[1])
            assert(not NS.IsUnread("Next",40))
            click(w.content.actions[1])
            assert(NS.IsUnread("Next",40))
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
            assert(AddonGazette.apiVersion==1 and AddonGazette.features.structuredChanges)
            assert(AddonGazette.features.providerMetadata and AddonGazette.features.diagnostics)
            local status=AddonGazette.GetStatus("Example")
            assert(status.state=="ready" and status.highest==1 and status.current==1)
            status.highest=33
            changes[1].type="unsupported"
            assert(AddonGazette.GetStatus("Example").highest==1)
            assert(NS.Profile("Example").author=="Author")
            assert(NS.Releases("Example")[1].kinds[1]=="fixed")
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
        def snippets(path):
            return re.findall(r"```lua\n(.*?)\n```", (ROOT / "docs" / path).read_text(), re.S)

        api = snippets("API.md")
        template = snippets("PROVIDER_TEMPLATE.md")[0]
        for example in (*api, template):
            self.lua.execute("assert(loadstring(...))", example)
        for example, expected in ((api[0], 1), (template, 2)):
            for queued in (False, True):
                with self.subTest(releases=expected, queued=queued):
                    self.lua.execute("AddonGazette=nil; AddonGazettePendingV1=nil")
                    if not queued:
                        self.lua.execute("start({})")
                    self.lua.execute(example, "Sample")
                    if queued:
                        self.lua.execute("start({},AddonGazettePendingV1)")
                    self.lua.execute("""
                        assert(AddonGazette.GetStatus("Sample").state=="ready")
                        local list=NS.Releases("Sample")
                        assert(#list==... and list[1].kinds[1]=="new")
                        assert(NS.Profile("Sample").locale=="enUS")
                    """, expected)
        self.lua.execute("print=function(name,state) assert(name=='Sample' and state=='ready') end")
        self.lua.execute(api[-1], "Sample")
        self.lua.execute("local addonName='FromDocs'\n" + api[2] + api[1] + "assert(ok and not code)")
        self.lua.execute(api[3] + """
            assert(#release.lines==4 and release.lines[3]==release.changes[3].text)
            assert(AddonGazette.Register("Typed",{
                schemaVersion=1,currentVersion=release.version,currentReleaseId=release.id,
                getReleases=function() return {release} end,
            }))
        """)
        self.lua.execute(api[4] + api[5] + """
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
        for module in ("UI/Settings", "UI/Launcher", "Core/Startup"):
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
            click(AddonGazetteWindow.approve)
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
            assert(w.content.labels[4].text:find("|cff70dd70selten|r",1,true))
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

        self.lua.execute("""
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
            assert(not textPosition("Change 3") and window.content.buttons[1].title.text == "3")
            clickRow(2)
            assert(textPosition("Change 2") and not textPosition("Change 3"))
            window.back.scripts.OnClick(window.back)
            assert(window.content.buttons[1].title.text == "3" and not textPosition("Change 2"))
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
