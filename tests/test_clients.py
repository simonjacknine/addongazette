"""Client-specific UI contracts. Rendering and actual TOC loading need a live client."""
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime

from tools import build

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "AddonGazette"
CLIENTS = ("Retail", "Era", "Anniversary", "Mists", "Forever")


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
