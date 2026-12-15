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
                    assert(w.content.actions[3].text=="Try the demo")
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
                    click(w.content.folds[1])
                    assert(w.newsList.rows[1].expanded)
                    markAll(w)
                    assert(NS.NewsCount()==0)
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
            local output={}
            function print(s) output[#output+1]=s end
            SlashCmdList.ADDONGAZETTE("check Missing")
            assert(output[1]:find("unknown",1,true))
        """)
