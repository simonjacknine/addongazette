"""Client-specific UI contracts. Rendering and actual TOC loading need a live client."""
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime

from tools import build

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "AddonGazette"
CLASSIC_CLIENTS = ("Era", "Anniversary", "Mists")
SHARED_CATALOG = ("Retail", *CLASSIC_CLIENTS)
CLIENTS = (*SHARED_CATALOG, "Forever")


def session(client, prepare=""):
    lua = LuaRuntime()
    lua.execute((ROOT / "tests/wow_mock.lua").read_text())
    lua.execute((ROOT / "tests/client_mock.lua").read_text(), client)
    lua.execute(prepare)
    for name in (ADDON / "AddonGazette.toc").read_text().splitlines():
        if name.endswith(".lua"):
            lua.execute('local src, path = ...; assert(loadstring(src, "@"..path))("AddonGazette", NS)',
                        (ADDON / name).read_text(), name)
    return lua


def login(lua, reload=False):
    lua.execute("""
        local reload=...
        dispatch("ADDON_LOADED","AddonGazette")
        dispatch("PLAYER_ENTERING_WORLD",not reload,reload)
        flush()
        assert(AddonGazette.GetStatus("AddonGazette").state=="ready")
        SlashCmdList.ADDONGAZETTE("")
        w=AddonGazetteWindow
        assert(w:IsShown())
    """, reload)


class ClientTests(unittest.TestCase):
    def check_shared_clients(self, script, prepare=""):
        for client in SHARED_CATALOG:
            with self.subTest(client=client):
                lua = session(client, prepare)
                login(lua)
                lua.execute(script)

    def test_options_tooltips_wrap_titles_and_keep_the_archive_detail(self):
        self.check_shared_clients("""
            panel.scripts.OnShow(panel)
            local menu=panel.newsLayout
            menu.scripts.OnEnter(menu)
            assert(GameTooltip.title=="Tagesmeldungen" and GameTooltip.description:find("Scrollen"))
            menu.scripts.OnLeave(menu)
            for label,help in pairs(menu.tooltips) do
                help(GameTooltip)
                assert(GameTooltip.title==label and #GameTooltip.description>0)
            end
            -- Blizzard provides its own title formatting on current clients.
            NORMAL_FONT_COLOR={}
            function GameTooltip_SetTitle(tooltip,title,color,wrap)
                assert(tooltip==GameTooltip and color==NORMAL_FONT_COLOR and wrap==true)
                tooltip:SetText(title)
                tooltip.usedTitle=true
            end
            panel.clean.scripts.OnEnter(panel.clean)
            assert(GameTooltip.usedTitle and #GameTooltip.lines==2 and GameTooltip.lines[2]:find("20"))
            panel.clean.scripts.OnLeave(panel.clean)
        """, 'function GetLocale() return "deDE" end')

    def test_catalog_uses_shared_window_and_keeps_navigation(self):
        self.check_shared_clients("""
            panel.scripts.OnShow(panel)
            assert(not panel.catalogTheme and not AddonGazetteDB.catalogTheme)
            SlashCmdList.ADDONGAZETTE("demo")
            assert(not w.catalogPaper and not w.catalogHeader and not w.catalogSlices)
            assert(w.catalogEdge:IsShown() and w.catalogEdge.parent==w)
            assert(w.catalogEdge.atlas=="_GeneralFrame-HorizontalBar")
            assert(NS.UI.catalogContentTop==90 and w.catalogSearch.point[5]==-60)
            assert(w.catalogTabs[1].point[3]==-40 and w.catalogTabs[2].point[2]==138)
            assert(w.catalogTabs[3].point[2]==188 and w.unsupportedTab.point[2]==450)
            local c=w.content
            assert(c.cardCount==20 and c:GetHeight()>w.scroll:GetHeight())
            assert(c:GetWidth()==NS.UI.contentWidth and w.catalogHeading.color[1]>0.75)
            assert(c.cards[1].label.color[1]>0.75 and c.cards[1].info.color[1]>0.75)
            assert(c.cards[1].star.outline)
            local card=c.cards[1]
            card.scripts.OnEnter(card)
            assert(card.backplate.alpha==0.18)
            card.scripts.OnLeave(card)
            assert(card.backplate.alpha==0)
            w.scroll:SetVerticalScroll(180)
            click(c.cards[7])
            assert(not w.catalogEdge:IsShown())
            click(w.back)
            assert(w.catalogEdge:IsShown() and w.scroll:GetVerticalScroll()==180)
            typeText(w.catalogSearch,"nonexistent")
            assert(c.cardCount==0 and c.labels[1].color[1]>0.75 and w.scroll:GetVerticalScroll()==0)
            selectView(3)
            assert(not w.catalogEdge:IsShown())
            selectView(1)
            assert(not w.catalogEdge:IsShown())
        """, 'AddonGazetteDB={catalogTheme="parchment"}')

    def test_forever_keeps_the_spellbook_catalog(self):
        lua = session("Forever")
        login(lua)
        lua.execute("""
            selectView(2)
            assert(w.catalogPaper.atlas=="spellbook-Page-Right-C60" and not w.catalogEdge)
            assert(w.catalogTabs[1].template=="TabSystemTopButtonTemplate")
            assert(w.catalogTabs[1].point[3]==-75 and w.catalogTabs[1]:GetHeight()==34)
            assert(w.catalogTabs[2].point[2]==134 and w.content.cards[1].backplate.alpha==0.25)
            assert(w.unsupportedTab.Icon.asset==1505925 and w.catalogHeading.color[1]<0.3)
        """)

    def test_classic_icons_fit_native_frames_during_press_and_selection(self):
        for client in CLASSIC_CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    selectView(2)
                    for _,tab in ipairs(w.catalogTabs) do
                        local icon=tab.gazetteIcon
                        assert(icon and icon.mask and icon.mask.asset==4626072)
                        local frame=tab.selection.allPoints
                        assert(frame.atlas=="ui-hud-actionbar-iconframe")
                        assert(tab.selection.atlas=="ui-hud-actionbar-iconframe-down")
                        local function fits()
                            local mask=icon.mask
                            assert(mask.point[2]==frame and icon.point[2]==frame)
                            -- The 64px native mask opens over 41px inside the 46x45 frame.
                            assert(math.abs(mask:GetWidth()*46/64-frame:GetWidth())<0.01)
                            assert(math.abs(mask:GetHeight()*45/64-frame:GetHeight())<0.01)
                            assert(icon:GetWidth()>=mask:GetWidth()*42/64)
                            assert(icon:GetHeight()>=mask:GetHeight()*42/64)
                        end
                        fits()
                        local normal=frame:GetWidth()
                        tab.scripts.OnMouseDown(tab,"LeftButton")
                        assert(frame:GetWidth()<normal and icon.alpha<1)
                        fits()
                        tab.scripts.OnMouseUp(tab,"LeftButton")
                        assert(frame:GetWidth()==normal and icon.alpha==1)
                        fits()
                    end
                    assert(w.unsupportedTab.gazetteIcon.asset==134329)
                    local all,quests=w.catalogTabs[2],w.catalogTabs[3]
                    assert(all.selection:IsShown() and not quests.selection:IsShown())
                    click(quests)
                    assert(not all.selection:IsShown() and quests.selection:IsShown())
                """)

    def test_retail_icon_and_feedback_fit_the_same_tab_in_all_states(self):
        lua = session("Retail")
        login(lua)
        lua.execute("""
            selectView(2)
            for _,tab in ipairs(w.catalogTabs) do
                local icon=tab.gazetteIcon
                assert(icon.mask, "a rectangular icon covers the chamfered corners")
                local frame=icon.mask.allPoints
                assert(frame and frame.atlas=="common-sidetab")
                assert(icon.mask.rotation==frame.rotation and frame.rotation==math.pi/2)
                assert(tab.selection.allPoints==frame and tab.selection.layer=="OVERLAY")
                local function fits()
                    -- Retail's 45x60 tab mask opens at x=2..37 and y=8..52.
                    -- After a quarter turn the opening sits below the centre.
                    local size=frame:GetWidth()
                    local centre=size/2-icon.point[5]
                    assert(icon.point[2]==frame and icon.point[4]==0)
                    assert(icon:GetWidth()>=size*44/60)
                    assert(centre-icon:GetHeight()/2<=size*8/45)
                    assert(centre+icon:GetHeight()/2>=size*43/45)
                end
                fits()
                local normal=frame:GetWidth()
                tab.scripts.OnMouseDown(tab,"LeftButton")
                assert(frame:GetWidth()<normal)
                fits()
                tab.scripts.OnMouseUp(tab,"LeftButton")
                assert(frame:GetWidth()==normal)
                fits()
            end
            local all,quests=w.catalogTabs[2],w.catalogTabs[3]
            assert(all.selection:IsShown() and not quests.selection:IsShown())
            click(quests)
            assert(not all.selection:IsShown() and quests.selection:IsShown())
            assert(quests.gazetteIcon.mask.allPoints==quests.selection.allPoints)
        """)

    def test_long_unsupported_list_and_missing_art(self):
        self.check_shared_clients("""
            C_AddOns={
                GetNumAddOns=function() return 301 end,
                GetAddOnInfo=function(i) return "Test"..i,"Test "..i end,
                GetAddOnMetadata=function() end,
            }
            selectView(2)
            click(w.unsupportedTab)
            local c=w.content
            assert(c.cardCount==301 and c:GetHeight()>12000)
            assert(c.labels[1].color[1]>0.75 and c.cards[301].info.color[1]>0.75)
            assert(not c.cards[301].star:IsShown() and not w.catalogPaper)
            w.scroll:SetVerticalScroll(c:GetHeight()-w.scroll:GetHeight())
            click(w.catalogTabs[2])
            assert(w.scroll:GetVerticalScroll()==0 and c.cardCount==1)
            assert(c.cards[1].star:GetText()=="Subscribe")
        """, "C_Texture.GetAtlasInfo=function() return nil end")

    def test_schema_fixtures_in_both_load_orders_and_saved_profile(self):
        names = ("GazetteTestV1", "GazetteTestV11")
        providers = dict(build.fixture_files())
        for name in names:
            toc = providers[f"{name}/{name}.toc"].decode().splitlines()
            self.assertIn("GazetteProvider.lua", toc)
            self.assertIn("## Version: 1.0.0", toc)
            self.assertCountEqual([int(x) for x in toc[0].split(":")[1].split(",")],
                                  [120107, 11509, 20506, 50504, 16001])

        def copy_saved(value):
            if hasattr(value, "items"):
                return {k: copy_saved(v) for k, v in value.items()}
            return value

        for client in CLIENTS:
            for early, late in (names, names[::-1]):
                with self.subTest(client=client, early=early):
                    saved = None
                    for reload in (False, True):
                        lua = session(client)
                        if reload:
                            lua.globals().AddonGazetteDB = lua.table_from(saved, recursive=True)
                        lua.execute(providers[f"{early}/GazetteProvider.lua"], early)
                        login(lua, reload)
                        lua.execute(providers[f"{late}/GazetteProvider.lua"], late)
                        lua.execute("""
                            flush()
                            assert(AddonGazette.GetQueueStatus().registered==1)
                            assert(AddonGazette.GetStatus("GazetteTestV1").state=="ready")
                            assert(AddonGazette.GetStatus("GazetteTestV11").state=="ready")
                            selectView(3)
                            typeText(w.search,"Orchid")
                            assert(w.content.buttonCount==2)
                            choose(w.dropdowns.kind,"Fixed")
                            assert(w.content.buttonCount==1)
                            click(w.content.buttons[1])
                            assert(NS.UI.state.addon=="GazetteTestV11")
                            assert(NS.GetRelease("GazetteTestV1",1).lines[1]=="Orchid legacy notes")
                            if ... then
                                assert(NS.IsSubscribed("GazetteTestV1") and NS.IsSubscribed("GazetteTestV11"))
                                assert(NS.NewsCount()==0 and not NS.CanUndo() and NS.DB.pageSize==10)
                            else
                                NS.SetSubscribed("GazetteTestV1",true)
                                NS.SetSubscribed("GazetteTestV11",true)
                                NS.DB.pageSize=10
                                selectView(1)
                                assert(NS.NewsCount()==2)
                                markAll(w)
                                assert(NS.NewsCount()==0)
                            end
                        """, reload)
                        saved = copy_saved(lua.globals().AddonGazetteDB)

    def test_slash_command_is_available_before_optional_ui_and_hidden_minimap(self):
        lua = session("Retail", """
            AddonGazetteDB={hideMinimap=true}
            local register=Settings.RegisterCanvasLayoutCategory
            Settings.RegisterCanvasLayoutCategory=function(...)
                assert(type(SlashCmdList.ADDONGAZETTE)=="function")
                return register(...)
            end
        """)
        login(lua)
        lua.execute("assert(not AddonGazetteMinimapButton:IsShown() and NS.IsOpen())")

    def test_catalog_without_blizzard_parchment_or_stars(self):
        lua = session("Forever", "C_Texture.GetAtlasInfo=function() return nil end")
        login(lua)
        lua.execute("""
            selectView(2)
            local card=w.content.cards[1]
            assert(card.star:GetText()=="Subscribe")
            click(card.star)
            assert(card.star:GetText()=="Subscribed")
            click(card.star)
            assert(not NS.IsSubscribed("AddonGazette"))
        """)

    def test_minimap_book_and_slash_command_with_no_external_providers(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    assert(#NS.Catalog()==1 and NS.NewsCount()==0)
                    assert(w.newsLinks[3].text=="Try the demo")
                    local book=AddonGazetteMinimapButton
                    click(book)
                    assert(not NS.IsOpen())
                    book.scripts.OnClick(book,"RightButton")
                    assert(opened==27)
                    book.scripts.OnClick(book,"MiddleButton")
                    assert(NS.IsOpen() and NS.UI.state.view=="catalog")
                    click(w.content.cards[1].star)
                    assert(NS.IsSubscribed("AddonGazette") and NS.NewsCount()==1)
                """)

    def test_news_reading_layout_with_one_and_multiple_earlier_releases(self):
        for client in CLIENTS:
            for locale in ("enUS", "deDE"):
                with self.subTest(client=client, locale=locale):
                    lua = session(client, f'function GetLocale() return "{locale}" end')
                    login(lua)
                    lua.execute("""
                        mockWrap=true
                        local german=GetLocale()=="deDE"
                        local provider={
                            schemaVersion=1.1, currentVersion="3.0", currentReleaseId=3,
                            profile={title="Compass", locale=GetLocale()},
                            getReleases=function()
                                return {
                                    {id=3,version="3.0",date="2026-12-15",changes={
                                        {type="fixed",text=string.rep("Gamepad ",17)}}},
                                    {id=2,version="2.0",lines={"Previous"}},
                                    {id=1,version="1.0",lines={"First"}},
                                }
                            end,
                        }
                        assert(AddonGazette.Register("Compass",provider))
                        NS.SetSubscribed("Compass",true)
                        NS.SetSubscribed("AddonGazette",true)
                        NS.SetUnread("Compass",2,true)
                        NS.SetUnread("Compass",1,true)
                        local prior=NS.Releases("AddonGazette")[2]
                        NS.SetUnread("AddonGazette",prior.id,true)
                        flush()
                        NS.Open("news")
                        local c=w.content
                        for _,size in ipairs({14,16,18}) do
                            NS.SetOption("fontSize",size)
                            assert(not hasPanelButton(c) and w.approve.template==nil)
                            assert(w.headline.text==NS.NewsCaption(5,2))
                            assert(c.foldCount==4 and c.folds[1].logo.width==30)
                            assert(c.folds[1].detail.size==12 and not c.folds[1].count:IsShown())
                            assert(c.folds[1].detail.text:find(german and "15. Dez. 2026" or "Dec 15, 2026",1,true))
                            assert(not c.folds[1].detail.text:find(GetLocale()))
                            c.folds[1].scripts.OnEnter(c.folds[1])
                            assert(GameTooltip.lines[1]:find(GetLocale()))
                            c.folds[1].scripts.OnLeave(c.folds[1])
                            assert(c.labels[1].size==size+5 and c.labels[2].size==size)
                            assert(c.labels[2].text:find(german and "Neu" or "Added"))
                            assert(c.labels[4].text:find(german and "Behoben" or "Fixed"))
                            assert(c.labels[4].text:find("Gamepad") and c.labelCount==4)
                            assert(c.labels[1].point[4]==c.labels[4].point[4] and c.labels[4].width>750)
                            assert(c.folds[2].title.text:find(prior.headline,1,true))
                            assert(c.folds[4].title.text==(german and "2 frühere Updates" or "2 earlier updates"))
                            assert(not c.folds[4].more:IsShown())
                            if size==14 then assert(c:GetHeight()<=w.scroll:GetHeight()) end
                        end
                        click(c.folds[2])
                        assert(c.labels[4].text==prior.headline and NS.NewsCount()==5)
                        local menu=openMenu(c.folds[2].more)
                        assert(menu[1].text:find(prior.version,1,true))
                        assert(menu[2].text:find("Addon Gazette") and menu[2].text:find("2"))
                        menu[1].action()
                        assert(NS.UnreadCount("AddonGazette")==1 and c.folds[2].key=="Compass")
                        click(w.undo)
                        assert(c.labels[4].text==prior.headline and NS.NewsCount()==5)
                        openMenu(w.newsView)[1].action()
                        assert(c.labelCount==4 and c.foldCount==4 and NS.DB.newsLayout=="automatic")
                        click(c.folds[3])
                        assert(c.folds[3].preview.text:find("Gamepad") and c.folds[3].count:IsShown())
                        assert(NS.NewsCount()==5)
                    """)

    def test_catalog_reader_shares_news_layout_and_limits_actions_to_this_addon(self):
        for client in CLIENTS:
            for locale in ("enUS", "deDE"):
                with self.subTest(client=client, locale=locale):
                    lua = session(client, f'function GetLocale() return "{locale}" end')
                    login(lua)
                    lua.execute("""
                        mockWrap=true
                        local notes={}
                        for i=1,7 do
                            notes[i]={id=i,version=tostring(i),lines={"Release "..i}}
                        end
                        notes[7]={id=7,version="7",date="2026-12-15",headline="Direction",
                            changes={{type="fixed",text=string.rep("Gamepad ",20)}}}
                        assert(AddonGazette.Register("Compass",{
                            schemaVersion=1.1, currentVersion="7", currentReleaseId=7,
                            profile={title="Compass",author="Ada",description="Directions",locale=GetLocale()},
                            getReleases=function() return notes end,
                        }))
                        for i=1,7 do NS.SetUnread("Compass",i,true) end
                        NS.SetSubscribed("AddonGazette",true)
                        flush()
                        NS.Open("catalog")
                        local c=w.content
                        assert(c.cards[2].addon=="Compass")
                        click(c.cards[2])
                        assert(w.newsHeader:IsShown() and w.newsFooter:IsShown() and not w.headline:IsShown())
                        assert(not w.newsLogin:IsShown() and not w.newsView:IsShown() and not w.subscribe.arrow:IsShown())
                        for _,b in ipairs({w.overview,w.back,w.subscribe,w.approve}) do
                            assert(b:IsShown() and not b.template)
                        end
                        click(w.subscribe)
                        assert(NS.NewsCount()==8 and w.subscribe.arrow:IsShown())
                        openMenu(w.subscribe)[1].action()
                        assert(NS.IsMuted("Compass") and NS.IsSubscribed("Compass"))
                        openMenu(w.subscribe)[1].action()
                        assert(not NS.IsMuted("Compass"))
                        local first=c.folds[1]
                        for _,size in ipairs({14,16,18}) do
                            NS.SetOption("fontSize",size)
                            assert(c.logos[1].width==30 and c.labels[1].text=="Compass")
                            assert(c.labels[2].text:find("Ada") and c.labels[2].text:find("7"))
                            assert(c.labels[3].text=="Directions" and c.labels[4].text=="Direction")
                            assert(c.labels[4].size==size+5 and c.labels[5].size==size)
                            assert(c.labels[5].text:find("Gamepad") and c.labels[5].width>750)
                            assert(c.labels[5].point[4]==c.labels[4].point[4] and c.labels[6].text=="Release 6")
                            assert(c.foldCount==5 and first.row.expanded and first.more:IsShown())
                            assert(first.detail.size==12 and not first.detail.text:find(GetLocale()))
                            assert(first.count:IsShown() and w.approve:GetText():find("7"))
                        end
                        local stale=openMenu(first.more)[1]
                        w.scroll:SetVerticalScroll(18)
                        stale.action()
                        click(first)
                        assert(not first.row.expanded and first.title.text:find("Direction"))
                        assert(c.labels[4].text=="Release 6" and NS.NewsCount()==8)
                        click(w.overview)
                        assert(c.foldCount==7 and c.labelCount==3)
                        click(c.folds[2])
                        assert(c.foldCount==1 and not w.approve:IsShown() and c.labels[4].text=="Release 6")
                        click(w.back)
                        click(w.overview)
                        assert(not first.row.expanded and w.scroll:GetVerticalScroll()==18)
                        openMenu(first.more)[1].action()
                        assert(not first.count:IsShown() and NS.NewsCount()==7 and w.undo:IsShown())
                        openMenu(first.more)[1].action()
                        assert(first.count:IsShown() and NS.NewsCount()==8 and not w.undo:IsShown())
                        local all=openMenu(first.more)[2]
                        assert(all.text:find("7") and all.text:find("Compass"))
                        NS.SetUnread("Compass",2,false)
                        all.action()
                        assert(NS.NewsCount()==7 and w.approve:GetText():find("6"))
                        -- Equal unread counts can still refer to different versions.
                        NS.SetUnread("Compass",2,true)
                        NS.SetUnread("Compass",1,false)
                        click(w.approve)
                        assert(NS.NewsCount()==7 and not NS.CanUndo() and NS.IsUnread("Compass",2))
                        openMenu(first.more)[2].action()
                        assert(NS.NewsCount()==1 and NS.UnreadCount("Compass")==0 and w.undo:IsShown())
                        click(w.undo)
                        assert(NS.NewsCount()==7 and not NS.IsUnread("Compass",1))
                        click(w.next)
                        markAll(w)
                        assert(NS.NewsCount()==1 and NS.UnreadCount("Compass")==0 and w.undo:IsShown())
                        click(w.undo)
                        assert(NS.NewsCount()==7 and not NS.IsUnread("Compass",1) and w.page.text=="2 / 2")
                        local staleAll=openMenu(first.more)[2]
                        click(w.back)
                        staleAll.action()
                        assert(not w.newsHeader:IsShown() and NS.NewsCount()==7)
                        selectView(1)
                        assert(w.newsView:IsShown() and w.headline:IsShown() and not w.subscribe:IsShown())
                        assert(w.newsLogin:IsShown() and not w.newsLogin.template and #openMenu(w.newsView)==3)
                        click(w.newsLogin)
                        assert(w.newsLogin.check:IsShown() and NS.DB.autoOpen and NS.NewsCount()==7)
                        assert(c.folds[1].logo:IsShown() and not c.folds[1].row.history)
                    """)

    def test_demo_tabs_folds_filters_and_read_undo(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    SlashCmdList.ADDONGAZETTE("demo")
                    assert(NS.IsDemo() and w.content.cardCount==20 and NS.NewsCount()==30)
                    click(w.catalogTabs[3])
                    assert(w.content.cardCount==4 and NS.UI.state.category=="quests")
                    selectView(1)
                    assert(w.newsList and w.content.foldCount>0)
                    assert(#openMenu(w.newsView)==3 and not w.newsLogin:IsShown() and w.newsExit:IsShown())
                    click(w.content.folds[1])
                    assert(w.newsList.rows[1].expanded and not hasPanelButton(w.content))
                    local menu=openMenu(w.content.folds[1].more)
                    assert(#menu==3 and menu[3].text=="Version history")
                    markAll(w)
                    assert(NS.NewsCount()==0 and not w.newsView:IsShown() and not w.newsLogin:IsShown())
                    click(w.undo)
                    assert(NS.NewsCount()==30)
                    selectView(3)
                    choose(w.dropdowns.kind,"Fixed")
                    assert(w.content.buttonCount>0)
                    click(w.content.buttons[1])
                    assert(w.content.labels[1].text:len()>0)
                    click(w.back)
                    assert(NS.UI.state.view=="search")
                    click(w.exitDemo)
                    assert(not NS.IsDemo() and NS.NewsCount()==0 and not NS.UI.state.filters.kind)
                    selectView(2)
                    assert(w.content.cardCount==1)
                """)

    def test_no_template_or_atlas_lookup_and_partial_optional_apis(self):
        lua = session("Era", """
            C_XMLUtil=nil
            C_Texture={}
            C_AddOns={GetNumAddOns=function() return 1 end}
            Settings.RegisterAddOnCategory=nil
        """)
        login(lua)
        lua.execute("""
            selectView(2)
            assert(w.content.cardCount==1)
            click(w.unsupportedTab)
            assert(w.content.cardCount==0)
            click(w.catalogTabs[2])
            local button=w.content.cards[1].star
            assert(button:GetText()=="Subscribe")
            click(button)
            assert(button:GetText()=="Subscribed" and NS.IsSubscribed("AddonGazette"))
            selectView(1)
            assert(w.newsLogin.check.asset and not w.newsLogin.check:IsShown())
            click(w.newsLogin)
            assert(w.newsLogin.check:IsShown() and NS.DB.autoOpen)
            local output={}
            function print(s) output[#output+1]=s end
            SlashCmdList.ADDONGAZETTE("check Missing")
            assert(output[1]:find("unknown",1,true))
        """)
