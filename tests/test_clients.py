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


def missing_texture(asset):
    return """
        local make=CreateFrame
        function CreateFrame(...)
            local frame=make(...)
            local texture=frame.CreateTexture
            function frame:CreateTexture(...)
                local t=texture(self,...)
                local set=t.SetTexture
                function t:SetTexture(path)
                    if type(path)=="string" and path:find("%s") then return false end
                    return set(self,path)
                end
                return t
            end
            return frame
        end
    """ % asset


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

    def test_close_button_and_escape_keep_gazette_out_of_the_panel_manager(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client, """
                    function HideUIPanel() error("Gazette entered the Blizzard panel manager") end
                """)
                login(lua)
                lua.execute("""
                    SlashCmdList.ADDONGAZETTE("demo")
                    selectView(1)
                    for _,locked in ipairs({true, false}) do
                        combat=locked
                        openMenu(w.newsView)
                        click(w.CloseButton)
                        assert(not NS.IsOpen() and not NS.IsDemo() and not MenuUtil.current)
                        SlashCmdList.ADDONGAZETTE("demo")
                        -- Escape closes visible frames registered in UISpecialFrames.
                        for _,name in ipairs(UISpecialFrames) do _G[name]:Hide() end
                        assert(not NS.IsOpen() and not NS.IsDemo())
                        SlashCmdList.ADDONGAZETTE("demo")
                        SlashCmdList.ADDONGAZETTE("")
                        assert(not NS.IsDemo())
                        SlashCmdList.ADDONGAZETTE("")
                        assert(not NS.IsOpen())
                        SlashCmdList.ADDONGAZETTE("demo")
                        selectView(1)
                    end
                """)

    def test_title_bar_sizes_work_across_views_without_blizzard_settings(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client, "Settings=nil")
                login(lua)
                lua.execute("""
                    local font,scale=w.fontSize,w.windowScale
                    local function expect(size,percent)
                        assert(font:IsShown() and scale:IsShown())
                        assert(AddonGazetteDB.fontSize==size and AddonGazetteDB.scale==percent/100)
                        assert(font.value:GetText():find(tostring(size),1,true))
                        assert(scale.value:GetText()==percent.."%" and w:GetScale()==percent/100)
                        assert(font.minus:IsEnabled()==(size>10) and font.plus:IsEnabled()==(size<18))
                        assert(scale.minus:IsEnabled()==(percent>80) and scale.plus:IsEnabled()==(percent<120))
                    end
                    expect(14,100)
                    click(font.minus)
                    expect(12,100)
                    click(font.minus)
                    click(font.minus)
                    expect(10,100)
                    click(font.value)
                    expect(14,100)
                    combat=true
                    click(font.plus)
                    click(scale.minus)
                    expect(16,90)
                    selectView(2)
                    click(font.plus)
                    click(scale.minus)
                    expect(18,80)
                    click(font.plus)
                    click(scale.minus)
                    expect(18,80)
                    selectView(3)
                    click(font.minus)
                    click(scale.value)
                    expect(16,100)
                    combat=false
                    SlashCmdList.ADDONGAZETTE("demo")
                    click(scale.plus)
                    click(scale.plus)
                    click(w.exitDemo)
                    click(w.CloseButton)
                    NS.Open("news")
                    expect(16,120)
                    UIParent.width=792
                    dispatch("DISPLAY_SIZE_CHANGED")
                    assert(w:GetScale()==0.75 and AddonGazetteDB.scale==1.2)
                    UIParent.width=1920
                    dispatch("UI_SCALE_CHANGED")
                    expect(16,120)
                    click(font.value)
                    click(scale.value)
                    expect(14,100)
                """)

    def test_minimap_only_blocks_settings_in_combat_and_never_queues_them(self):
        for client in CLIENTS:
            for locale, keyword in (("enUS", "combat"), ("deDE", "Kampf")):
                with self.subTest(client=client, locale=locale):
                    lua = session(client, f'function GetLocale() return "{locale}" end')
                    login(lua)
                    lua.execute("""
                        local mini=AddonGazetteMinimapButton
                        local function press(key) mini.scripts.OnClick(mini,key) end
                        local hint
                        function print(line) hint=line end
                        press("RightButton")
                        assert(opened==27 and not hint)
                        opened, combat=nil, true
                        press("RightButton")
                        assert(not opened, "requested settings during combat")
                        assert(hint and hint:find(...))
                        press("LeftButton")
                        assert(not NS.IsOpen())
                        press("MiddleButton")
                        assert(NS.IsOpen() and NS.UI.state.view=="catalog")
                        mini.scripts.OnDragStart(mini)
                        assert(mini.scripts.OnUpdate)
                        mini.scripts.OnDragStop(mini)
                        assert(not mini.scripts.OnUpdate)
                        combat=false
                        dispatch("PLAYER_REGEN_ENABLED")
                        flush()
                        assert(not opened, "opened settings without a new click")
                        press("RightButton")
                        assert(opened==27)
                        Settings.OpenToCategory=nil
                        press("RightButton")
                    """, keyword)

    def test_tooltip_cleanup_respects_the_current_owner(self):
        for client in CLIENTS:
            for control, event in (("mini", "OnLeave"), ("mini", "OnDragStart"),
                                   ("star", "OnLeave"), ("star", "OnClick"),
                                   ("card", "OnClick"), ("tab", "OnLeave")):
                with self.subTest(client=client, control=control, event=event):
                    lua = session(client, """
                        local template=C_XMLUtil.GetTemplateInfo
                        function C_XMLUtil.GetTemplateInfo(name)
                            if name~="LargeSideTabButtonTemplate" then return template(name) end
                        end
                    """)
                    login(lua)
                    lua.execute("""
                        local control,event=...
                        local other=CreateFrame("Frame")
                        for _,replaced in ipairs({true,false}) do
                            selectView(2)
                            local card=w.content.cards[1]
                            local controls={mini=AddonGazetteMinimapButton, tab=NS.UI.tabs[1].frame,
                                card=card, star=card.star}
                            local owner=controls[control]
                            owner.scripts.OnEnter(owner)
                            assert(GameTooltip:IsOwned(owner))
                            if replaced then GameTooltip:SetOwner(other,"ANCHOR_LEFT") end
                            owner.scripts[event](owner,"LeftButton")
                            assert(not GameTooltip:IsOwned(owner), "own tooltip left behind")
                            assert(GameTooltip:IsOwned(other)==replaced, "hid a replacement tooltip")
                            if event=="OnDragStart" then owner.scripts.OnDragStop(owner) end
                        end
                    """, control, event)

    def test_card_leave_preserves_the_star_tooltip_until_the_card_is_hidden(self):
        lua = session("Retail")
        login(lua)
        lua.execute("""
            selectView(2)
            local card=w.content.cards[1]
            card.scripts.OnEnter(card)
            card.star.scripts.OnEnter(card.star)
            card.scripts.OnLeave(card)
            assert(GameTooltip:IsOwned(card.star))
            card:Hide()
            assert(not GameTooltip:IsOwned(card.star))
        """)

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
            assert(#w.catalogList.items==20 and c.cardCount>0 and c:GetHeight()>w.scroll:GetHeight())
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

    def test_forever_input_switch_retires_mouse_actions_before_the_next_menu_update(self):
        lua = session("Forever", """
            InputUtil={IsGamepadUIEnabled=function() return gamepad end}
            combat=true
        """)
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(1)
            local stale=openMenu(w.content.folds[1].more)[1]
            local native=MenuUtil.menu
            function native:Close() error("explicit native close in gamepad mode") end
            gamepad=true
            dispatch("INPUT_DEVICE_INTERFACE_TRANSITION")
            stale.action()
            assert(NS.NewsCount()==30, "old mouse action ran after switching to gamepad")
            -- A new action menu can open before Blizzard retires its old proxy.
            click(w.newsView)
            native:update()
            local popup=w.gazettePopup
            assert(not native:IsShown() and popup:IsShown())
            click(popup.buttons[2])
            assert(NS.UI.state.news.mode=="all")
            click(w.content.folds[1].more)
            local old=popup.buttons[1]
            gamepad=false
            dispatch("INPUT_DEVICE_INTERFACE_TRANSITION")
            old.scripts.OnClick(old)
            assert(not popup:IsShown() and NS.NewsCount()==30)
            assert(not events.GLOBAL_MOUSE_DOWN and not events.INPUT_DEVICE_INTERFACE_TRANSITION)
            -- Switching alone must dismiss a native menu, even if the user
            -- never clicks or scrolls again.
            openMenu(w.newsView)
            gamepad=true
            dispatch("INPUT_DEVICE_INTERFACE_TRANSITION")
            MenuUtil.menu:update()
            assert(not MenuUtil.current and w.newsView:IsShown())
            assert(not events.INPUT_DEVICE_INTERFACE_TRANSITION)
            gamepad=false
            local entries=openMenu(w.newsView)
            entries[3].action()
            assert(NS.UI.state.news.mode=="collapsed")
        """)

    def test_forever_reader_cleanup_after_switch_without_transition_event(self):
        for cleanup in ("NS.Refresh()", "w.scroll:SetVerticalScroll(450)", "click(w.CloseButton)"):
            with self.subTest(cleanup=cleanup):
                lua = session("Forever", """
                    InputUtil={IsGamepadUIEnabled=function() return gamepad end}
                    C_EventUtils={IsEventValid=function() return false end}
                    combat=true
                """)
                login(lua)
                lua.execute("""
                    SlashCmdList.ADDONGAZETTE("demo")
                    selectView(1)
                    stale=openMenu(w.content.folds[1].more)[1]
                    assert(not events.INPUT_DEVICE_INTERFACE_TRANSITION)
                    function MenuUtil.menu:Close() error("explicit native close in gamepad mode") end
                    gamepad=true
                """)
                lua.execute(cleanup)
                lua.execute("""
                    MenuUtil.menu:update()
                    assert(not MenuUtil.current)
                    stale.action()
                """)
                closed = cleanup == "click(w.CloseButton)"
                self.assertEqual(lua.eval("NS.IsDemo()"), not closed)
                self.assertEqual(lua.eval("NS.NewsCount()"), 0 if closed else 30)

    def test_forever_reader_cleanup_leaves_reassigned_menu_alone(self):
        lua = session("Forever", "InputUtil={IsGamepadUIEnabled=function() return false end}")
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(1)
            local stale=openMenu(w.content.folds[1].more)[1]
            local other=CreateFrame("Button")
            function MenuUtil.menu:GetOwnerRegion() return other end
            stale.action()
            assert(NS.NewsCount()==30, "a different menu owns the proxy")
            NS.Refresh()
            MenuUtil.menu:update()
            stale.action()
            assert(MenuUtil.menu:IsShown() and NS.NewsCount()==30)
        """)

    def test_forever_first_mouse_click_reopens_after_a_missed_gamepad_transition(self):
        lua = session("Forever", """
            InputUtil={IsGamepadUIEnabled=function() return gamepad end}
            C_EventUtils={IsEventValid=function() return false end}
        """)
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(1)
            gamepad=true
            local owner=w.content.folds[1].more
            click(owner)
            gamepad=false
            click(w.gazettePopup.buttons[1])
            assert(NS.NewsCount()==30)
            openMenu(owner)
            assert(not w.gazettePopup:IsShown())
        """)

    def test_view_survives_reload_with_the_saved_layout_not_the_resolved_mode(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                initial = "AddonGazetteDB={subscriptions={AddonGazette=true}}"
                lua = session(client, initial)
                login(lua)
                lua.execute("""
                    assert(NS.UI.state.news.mode=="latest" and openMenu(w.newsView)[4].checked)
                    openMenu(w.newsView)[1].action()
                    assert(AddonGazetteDB.newsLayout=="latest")
                """)
                # Start with a fresh Lua state so in-memory rows cannot preserve the choice.
                reloaded = session(client, initial)
                reloaded.globals().AddonGazetteDB.newsLayout = lua.globals().AddonGazetteDB.newsLayout
                login(reloaded, reload=True)
                reloaded.execute("""
                    assert(w.newsView:GetText()=="View  ·  Show latest")
                    local menu=openMenu(w.newsView)
                    assert(menu[1].checked and not menu[4].checked)
                    local stale=menu[3]
                    selectView(2)
                    stale.action()
                    assert(AddonGazetteDB.newsLayout=="latest" and NS.NewsCount()==1)
                """)

    def test_forever_gamepad_reader_actions_avoid_blizzard_menu_focus(self):
        lua = session("Forever", """
            InputUtil={IsGamepadUIEnabled=function() return gamepad end}
            local native=MenuUtil.CreateContextMenu
            function MenuUtil.CreateContextMenu(...)
                assert(not gamepad, "native menu would transfer focus to Blizzard's gamepad UI")
                return native(...)
            end
        """)
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(1)
            openMenu(w.newsView)[1].action()
            gamepad=true
            local function pick(owner, index, label)
                click(owner)
                local menu=w.gazettePopup
                assert(menu:IsShown() and menu.buttons[index]:GetText()==label)
                if owner==w.newsView then
                    for i,key in ipairs({"latest","all","collapsed","automatic"}) do
                        local row=menu.buttons[i]
                        assert(row.ring:IsShown() and row.dot:IsShown()==(NS.DB.newsLayout==key))
                    end
                else
                    assert(not menu.buttons[index].ring:IsShown() and not menu.buttons[index].dot:IsShown())
                end
                click(menu.buttons[index])
                assert(not menu:IsShown() and not events.GLOBAL_MOUSE_DOWN)
                if owner==w.newsView then
                    assert(owner:GetText():find(label,1,true) and not owner.options)
                end
            end
            pick(w.newsView, 3, "Collapse all")
            assert(not w.newsList.rows[1].expanded)
            pick(w.newsView, 2, "Expand all")
            assert(w.newsList.rows[1].expanded and NS.UI.state.news.mode=="all")
            pick(w.newsView, 1, "Show latest")
            assert(NS.UI.state.news.mode=="latest" and NS.NewsCount()==30)
            local name=w.newsList.groups[1].name
            pick(w.content.folds[1].more, 3, "Version history")
            assert(NS.UI.state.addon==name)
            click(w.subscribe)
            assert(not w.gazettePopup.buttons[3]:IsShown())
            click(w.gazettePopup.buttons[1])
            assert(NS.IsMuted(name) and not w.gazettePopup:IsShown())
            pick(w.subscribe, 1, "Enable alerts")
            assert(not NS.IsMuted(name))
            selectView(1)
            gamepad=false
            assert(openMenu(w.newsView)[1].checked and not w.gazettePopup:IsShown())
        """)

    def test_forever_gamepad_dismisses_reader_actions_before_row_reuse(self):
        lua = session("Forever", "InputUtil={IsGamepadUIEnabled=function() return true end}")
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(1)
            click(w.newsView)
            assert(not MenuUtil.current, "View used the native menu in gamepad mode")
            local menu=w.gazettePopup
            click(w.newsView)
            assert(not menu:IsShown())
            click(w.newsView)
            menu.IsMouseOver=function() return true end
            dispatch("GLOBAL_MOUSE_DOWN")
            assert(menu:IsShown())
            menu.IsMouseOver=function() return false end
            dispatch("GLOBAL_MOUSE_DOWN")
            assert(not menu:IsShown())
            -- The first scroll stays within the buffer and keeps the page revision.
            for _,offset in ipairs({1,450}) do
                click(w.content.folds[1].more)
                local action=menu.buttons[1]
                action.scripts.OnMouseDown(action)
                w.scroll:SetVerticalScroll(offset)
                assert(not menu:IsShown() and not events.GLOBAL_MOUSE_DOWN)
                click(w.content.folds[2].more)
                action.scripts.OnClick(action,"LeftButton")
                assert(NS.NewsCount()==30, "a stale press marked another release read")
                action.scripts.OnMouseDown(action)
                click(action)
                assert(NS.NewsCount()==29 and not menu:IsShown())
                click(w.undo)
                assert(NS.NewsCount()==30)
            end
            click(w.newsView)
            w:Hide()
            assert(not menu:IsShown() and not events.GLOBAL_MOUSE_DOWN)
        """)

    def test_other_clients_keep_native_context_menus_with_gamepad(self):
        self.check_shared_clients("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(1)
            assert(#openMenu(w.newsView)==4 and not w.gazettePopup)
        """, "InputUtil={IsGamepadUIEnabled=function() return true end}")

    def test_forever_gamepad_search_filters_labels_and_input_switch(self):
        lua = session("Forever", "InputUtil={IsGamepadUIEnabled=function() return gamepad end}")
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(3)
            local menus=w.dropdowns
            local function press(menu) menu.scripts.OnMouseDown(menu,"LeftButton") end
            press(menus.category)
            assert(menus.category.nativeOpens==1)
            gamepad=true
            local function pick(key, caption, expected)
                local menu=menus[key]
                local before=menu.nativeOpens
                press(menu)
                assert(menu.nativeOpens==before, "Blizzard opened the "..key.." menu")
                local popup=w.gazettePopup
                assert(popup:IsShown() and popup.buttons[1].dot:IsShown())
                for _,b in ipairs(popup.buttons) do
                    if b:IsShown() and b:GetText()==caption then
                        click(b)
                        assert(not popup:IsShown() and NS.UI.state.filters[key]==expected)
                        assert(menu:GetText()==caption)
                        return
                    end
                end
                error("missing choice "..caption)
            end
            pick("category","Quests & Leveling","quests")
            pick("kind","Fixed","fixed")
            pick("sort","Date","date")
            assert(w.content.buttonCount>0)
            press(menus.category)
            local popup=w.gazettePopup
            assert(popup.buttons[2].dot:IsShown() and not popup.buttons[1].dot:IsShown())
            click(popup.buttons[1])
            assert(not NS.UI.state.filters.category and menus.category:GetText()=="All categories")
            press(menus.kind)
            press(menus.kind)
            assert(not popup:IsShown())
            press(menus.kind)
            selectView(2)
            assert(not popup:IsShown())
            selectView(3)
            press(menus.sort)
            gamepad=false
            dispatch("INPUT_DEVICE_INTERFACE_TRANSITION")
            assert(not popup:IsShown() and not events.GLOBAL_MOUSE_DOWN)
            press(menus.category)
            assert(menus.category.nativeOpens==2)
        """)

    def test_forever_gamepad_long_addon_list_and_archive_switch(self):
        lua = session("Forever", "InputUtil={IsGamepadUIEnabled=function() return true end}")
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            selectView(3)
            local menu=w.dropdowns.addon
            menu:OpenMenu()
            assert(not menu.nativeOpens, "addon names opened the native Blizzard menu")
            local popup=w.gazettePopup
            local first=popup.buttons[1]
            local seen={}
            first.scripts.OnMouseDown(first)
            click(popup.next)
            first.scripts.OnClick(first,"LeftButton")
            assert(popup:IsShown() and not NS.UI.state.filters.addon)
            popup.scripts.OnMouseWheel(popup,1)
            assert(first:GetText()=="All addons")
            repeat
                for _,button in ipairs(popup.buttons) do
                    if button:IsShown() then seen[button:GetText()]=true end
                end
                if not popup.next:IsEnabled() then break end
                click(popup.next)
            until false
            assert(#popup.buttons<20 and seen["All addons"])
            for _,name in ipairs(NS.Catalog()) do assert(seen[NS.Title(name)]) end
            local last=first:GetText()
            click(first)
            assert(menu:GetText()==last and NS.UI.state.filters.addon and w.content.buttonCount>0)
            menu:OpenMenu()
            assert(first.dot:IsShown() and first:GetText()==last)
            click(w.searchControls[#w.searchControls])
            assert(not popup:IsShown() and menu:GetText()=="All addons")
            menu:OpenMenu()
            NS.ToggleLive()
            assert(not popup:IsShown() and not NS.IsDemo())
            selectView(3)
            menu:OpenMenu()
            assert(not popup.next:IsShown() and not popup.buttons[3]:IsShown())
            assert(popup.buttons[2]:GetText()=="Addon Gazette")
        """)

    def test_forever_gamepad_layout_settings_keep_tooltips_without_main_window(self):
        lua = session("Forever", """
            InputUtil={IsGamepadUIEnabled=function() return true end}
            function GetLocale() return "deDE" end
        """)
        lua.execute("""
            dispatch("ADDON_LOADED","AddonGazette")
            panel.scripts.OnShow(panel)
            local layout=panel.newsLayout
            layout.scripts.OnMouseDown(layout,"LeftButton")
            assert(not layout.nativeOpens,"settings opened the native Blizzard menu")
            local popup=panel.gazettePopup
            for i,mode in ipairs({"automatic","latest","collapsed","all"}) do
                if i>1 then layout:OpenMenu() end
                local b=popup.buttons[i]
                b.scripts.OnEnter(b)
                assert(GameTooltip.title==b:GetText() and #GameTooltip.description>0)
                click(b)
                assert(not popup:IsShown() and not GameTooltip:IsOwned(b))
                assert(NS.DB.newsLayout==mode and layout:GetText()==b:GetText())
            end
            local animation=panel.openingAnimation
            for i,label in ipairs({"Nie","Bei Login","Jedes Mal"}) do
                animation:OpenMenu()
                assert(not animation.nativeOpens and popup:IsShown())
                local b=popup.buttons[i]
                b.scripts.OnEnter(b)
                assert(GameTooltip.title==label and #GameTooltip.description>0)
                click(b)
                assert(not popup:IsShown() and animation:GetText()==label)
            end
            layout:OpenMenu()
            panel:Hide()
            assert(not popup:IsShown() and not events.GLOBAL_MOUSE_DOWN)
            assert(not AddonGazetteWindow)
        """)

    def test_other_clients_keep_native_dropdowns_with_gamepad(self):
        self.check_shared_clients("""
            selectView(3)
            for _,menu in pairs(w.dropdowns) do
                menu:OpenMenu()
                assert(menu.nativeOpens==1 and menu.scrollHeight==330)
            end
            panel.newsLayout:OpenMenu()
            assert(panel.newsLayout.nativeOpens==1 and not panel.newsLayout.scrollHeight)
            panel.openingAnimation:OpenMenu()
            assert(panel.openingAnimation.nativeOpens==1)
        """, "InputUtil={IsGamepadUIEnabled=function() return true end}")

    def test_forever_gamepad_menu_still_works_without_optional_transition_event(self):
        lua = session("Forever", """
            InputUtil={IsGamepadUIEnabled=function() return true end}
            C_EventUtils={IsEventValid=function(name) return name~="INPUT_DEVICE_INTERFACE_TRANSITION" end}
        """)
        login(lua)
        lua.execute("""
            selectView(3)
            w.dropdowns.sort:OpenMenu()
            assert(not events.INPUT_DEVICE_INTERFACE_TRANSITION)
            click(w.gazettePopup.buttons[2])
            assert(w.dropdowns.sort:GetText()=="Date")
        """)

    def test_forever_gamepad_ui_warning_diagnostics_are_local_and_on_demand(self):
        lua = session("Forever", "InputUtil={IsGamepadUIEnabled=function() return true end}")
        login(lua)
        lua.execute("""
            local output={}
            function print(s) output[#output+1]=s end
            selectView(3)
            dispatch("ADDON_ACTION_BLOCKED","AddonGazette","Previous()")
            dispatch("ADDON_ACTION_FORBIDDEN","AddonGazette","SetPreferredGamepadInteractTarget()")
            dispatch("ADDON_ACTION_BLOCKED","Other","Unrelated()")
            assert(#output==0)
            SlashCmdList.ADDONGAZETTE("check Other")
            assert(not table.concat(output):find("ADDON_ACTION"))
            SlashCmdList.ADDONGAZETTE("check AddonGazette")
            local report=table.concat(output)
            assert(report:find("ADDON_ACTION_FORBIDDEN") and report:find("SetPreferredGamepadInteractTarget"))
            assert(report:find("gamepad") and report:find("search"))
            assert(not report:find("Previous") and not report:find("Unrelated"))
        """)

    def test_forever_gamepad_navigation_and_settings_keep_normal_controls(self):
        lua = session("Forever", """
            InputUtil={IsGamepadUIEnabled=function() return true end}
            local function unexpected() error("unexpected native panel or menu") end
            MenuUtil.CreateContextMenu,ShowUIPanel,HideUIPanel=unexpected,unexpected,unexpected
        """)
        login(lua)
        lua.execute("""
            local mini=AddonGazetteMinimapButton
            mini.scripts.OnClick(mini,"RightButton")
            assert(opened==27)
            mini.scripts.OnClick(mini,"LeftButton")
            assert(not w:IsShown())
            mini.scripts.OnClick(mini,"MiddleButton")
            assert(w:IsShown() and NS.UI.state.view=="catalog")
            click(w.unsupportedTab)
            click(w.catalogTabs[2])
            typeText(w.catalogSearch,"Gazette")
            click(w.content.cards[1].star)
            click(w.content.cards[1])
            click(w.overview)
            click(w.overview)
            click(w.subscribe)
            assert(w.gazettePopup:IsShown())
            click(w.back)
            assert(not w.gazettePopup:IsShown())
            selectView(1)
            markAll(w)
            click(w.undo)
            selectView(3)
            typeText(w.search,"Gazette")
            w.onlySubscribed:SetChecked(true)
            click(w.onlySubscribed)
            w.onlyUnread:SetChecked(true)
            click(w.onlyUnread)
            click(w.content.buttons[1])
            click(w.back)
            assert(NS.UI.state.view=="search" and not MenuUtil.current)
        """)

    def test_forever_opening_gazette_leaves_blizzard_tab_spacing_alone(self):
        lua = session("Forever", """
            local create = CreateFrame
            function CreateFrame(...)
                local frame = create(...)
                if frame.template == "TabSystemTopButtonTemplate" then
                    -- Both branches write the upvalue used by Blizzard's UpdateTabWidth.
                    function frame:SetSquareMode()
                        error("Gazette changed Blizzard's shared tab spacing")
                    end
                end
                return frame
            end
        """)
        login(lua)  # Daily News already constructs the hidden catalog.
        lua.execute("""
            selectView(2)
            local all, quests = w.catalogTabs[2], w.catalogTabs[3]
            for _, tab in ipairs(w.catalogTabs) do
                for _, strip in ipairs(tab.RotatedTextures) do assert(not strip:IsShown()) end
                assert(tab.SquareBackground.atlas == "spellbook-Tab-Frame-C60")
                assert(tab.SquareBackgroundActive.atlas == "spellbook-Tab-Frame-Glow-C60")
                assert(tab.SquareBackgroundActiveGlow.atlas == "spellbook-Tab-Frame-glow-gradient-C60")
            end
            assert(all.SquareBackgroundActive:IsShown() and quests.SquareBackground:IsShown())
            click(quests)
            assert(all.SquareBackground:IsShown() and not all.SquareBackgroundActive:IsShown())
            assert(quests.SquareBackgroundActiveGlow:IsShown() and not quests.SquareBackground:IsShown())
            assert(w.catalogHeading:GetText() == "Quests & Leveling")
        """)

    def test_forever_catalog_still_filters_when_square_art_is_missing(self):
        lua = session("Forever", """
            function C_Texture.GetAtlasInfo(name)
                if name ~= "spellbook-Tab-Frame-glow-gradient-C60" then return {} end
            end
        """)
        login(lua)
        lua.execute("""
            SlashCmdList.ADDONGAZETTE("demo")
            click(w.catalogTabs[3])
            assert(w.catalogHeading:GetText() == "Quests & Leveling" and w.content.cardCount == 4)
        """)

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
            assert(#w.catalogList.items==301 and c:GetHeight()>12000 and c.cardCount<30)
            assert(c.labels[1].color[1]>0.75 and c.cards[1].addon==w.catalogList.items[1].name)
            w.scroll:SetVerticalScroll(c:GetHeight()-w.scroll:GetHeight())
            local last=c.cards[c.cardCount]
            assert(last:IsShown() and last.addon==w.catalogList.items[301].name)
            assert(last.info.color[1]>0.75 and not last.star:IsShown() and not w.catalogPaper)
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

    def test_account_erasure_resets_launcher_and_reader_without_reloading(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client, """
                    AddonGazetteDB={minimapAngle=0, hideMinimap=true, windowX=0.1, fontSize=16, scale=0.9,
                        openingAnimation="always", subscriptions={AddonGazette=true}}
                    function ReloadUI() error("Unexpected UI reload") end
                """)
                login(lua)
                lua.execute("""
                    local icon=AddonGazetteMinimapButton
                    assert(not icon:IsShown() and icon.point[4]>0)
                    dispatch("ADDON_ACTION_BLOCKED","AddonGazette","Previous()")
                    panel.scripts.OnShow(panel)
                    assert(panel.erase:GetText()=="Erase all Gazette data…")
                    click(panel.erase)
                    click(panel.confirmErase)
                    flush()
                    assert(icon:IsShown() and icon.point[4]<0 and not icon.badge:IsShown())
                    assert(w:IsShown() and w:GetScale()==1 and w.fontSize.value:GetText()=="Aa 14")
                    assert(not w.newsList and not w.undo:IsShown() and not w.approve:IsShown())
                    assert(not w.opening or not w.opening:IsShown())
                    assert(not AddonGazetteDB.windowX and not AddonGazetteDB.minimapAngle)
                    assert(not AddonGazetteDB.hideMinimap and not NS.HasSubscriptions())
                    assert(not next(AddonGazetteDB.addons))
                    function print(line) assert(not line:find("Previous",1,true)) end
                    SlashCmdList.ADDONGAZETTE("check AddonGazette")
                """)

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

    def test_first_open_is_consumed_even_when_interrupted_and_survives_reload(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    assert(w.opening and w.opening:IsShown())
                    dispatch("GLOBAL_MOUSE_DOWN")
                    assert(w:GetAlpha()==1 and not w.opening:IsShown())
                    NS.Toggle()
                    mockTime=mockTime+10
                    click(AddonGazetteMinimapButton)
                    assert(w:IsShown() and not w.opening:IsShown(), "intro played twice")
                    panel.scripts.OnShow(panel)
                    assert(panel.openingAnimation:GetText()=="Never")
                """)
                reloaded = session(client, "AddonGazetteDB={}")
                for key, value in lua.globals().AddonGazetteDB.items():
                    if isinstance(value, (str, bool, int, float)):
                        reloaded.globals().AddonGazetteDB[key] = value
                login(reloaded, reload=True)
                reloaded.execute("assert(not w.opening and w:GetAlpha()==1)")

    def test_existing_profiles_and_explicit_never_skip_the_intro(self):
        for saved in ("{dbVersion=1}", "{skipOpeningAnimation=true}", "{openingAnimation='never'}",
                      "{openingAnimation='invalid'}", "{welcomed=true}"):
            with self.subTest(saved=saved):
                lua = session("Retail", "AddonGazetteDB="+saved)
                login(lua)
                lua.execute("""
                    assert(not w.opening and w:GetAlpha()==1, "an update replayed the intro")
                    panel.scripts.OnShow(panel)
                    assert(panel.openingAnimation:GetText()=="Never")
                """)

    def test_selecting_never_before_first_open_cancels_the_intro(self):
        lua = session("Forever")
        lua.execute("""
            dispatch("ADDON_LOADED","AddonGazette")
            panel.scripts.OnShow(panel)
            assert(panel.openingAnimation, "missing animation menu")
            choose(panel.openingAnimation,"Never")
            dispatch("PLAYER_ENTERING_WORLD",true,false)
            flush()
            SlashCmdList.ADDONGAZETTE("")
            assert(not AddonGazetteWindow.opening and AddonGazetteWindow:GetAlpha()==1)
        """)

    def test_login_animation_waits_for_first_open_and_ignores_reload_and_zone_changes(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                setup = 'AddonGazetteDB={openingAnimation="login"}'
                lua = session(client, setup)
                lua.execute("""
                    dispatch("ADDON_LOADED","AddonGazette")
                    dispatch("PLAYER_ENTERING_WORLD",true,false)
                    flush()
                    assert(not NS.IsOpen(), "animation forced the window open")
                    click(AddonGazetteMinimapButton)
                    local w=AddonGazetteWindow
                    assert(w.opening and w.opening:IsShown())
                    w:Hide()
                    mockTime=mockTime+10
                    dispatch("PLAYER_ENTERING_WORLD",false,false)
                    SlashCmdList.ADDONGAZETTE("")
                    assert(w:IsShown() and not w.opening:IsShown(), "login animation repeated")
                """)
                reloaded = session(client, setup)
                login(reloaded, reload=True)
                reloaded.execute("assert(not w.opening and w:GetAlpha()==1)")

    def test_quill_leaves_the_inkwell_and_spills_twice_before_writing(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client, "AddonGazetteDB={openingAnimation='always'}")
                login(lua)
                lua.execute("""
                    local p=w.opening
                    local title=p.title
                    local well=assert(title.well)
                    local first,second=unpack(well.blots)
                    assert(#well.blots==2 and well.back.asset==NS.UI.media.."TravelInkwell.tga")
                    assert(well.back.layer=="ARTWORK" and well.lip.layer=="OVERLAY")
                    assert(well.layer.allPoints==title and well.lip.point[2]==well.back)
                    local function tick(time)
                        mockTime=100+time
                        p.scripts.OnUpdate(p)
                    end
                    local function start()
                        local nib=title.pen.vertices[LOWER_LEFT_VERTEX]
                        assert(title.pen:GetAlpha()==1 and nib[1]<40 and nib[2]<-500)
                        assert(well.back:GetAlpha()==1 and well.lip:GetAlpha()==1)
                        assert(not well.drop:IsShown() and not title.ink:IsShown())
                        assert(not first.region:IsShown() and not second.region:IsShown())
                        return nib
                    end
                    local nib=start()
                    tick(.5)
                    local still=start()
                    assert(nib[1]==still[1] and nib[2]==still[2])
                    -- Count actual returns into the bottle. The initial
                    -- resting pose and final departure are not dips.
                    local raised, dips = false, 0
                    for frame=31,75 do
                        tick(frame/60)
                        local tip=title.pen.vertices[LOWER_LEFT_VERTEX]
                        assert(math.abs(tip[1]-nib[1])<7 and not well.drop:IsShown())
                        assert(not title.ink:IsShown() and title.blank:IsShown())
                        if tip[2]>nib[2]+25 then
                            raised=true
                        elseif raised and tip[2]<nib[2]+4 then
                            raised=false
                            dips=dips+1
                        end
                    end
                    assert(dips==2 and not raised)
                    local launch=1.25
                    tick(launch+.24)
                    assert(well.drop:IsShown())
                    local beadY=well.drop.point[5]
                    tick(launch+.35)
                    assert(well.drop:IsShown() and not first.region:IsShown())
                    tick(launch+.43)
                    assert(well.drop.point[5]<beadY)
                    tick(launch+.6)
                    assert(not well.drop:IsShown() and first.region:IsShown() and not second.region:IsShown())
                    tick(launch+.83)
                    assert(well.drop:IsShown() and not second.region:IsShown())
                    tick(launch+1.11)
                    assert(not well.drop:IsShown() and first.region:IsShown() and second.region:IsShown())
                    assert(not title.ink:IsShown() and title.blank:IsShown())
                    assert(first.region.point[5]<second.region.point[5])
                    local x=first.region.point[4]
                    tick(title.approach+.27)
                    assert(title.ink:IsShown() and first.region.point[4]==x)
                    tick(p.prelude+.72)
                    assert(first.region:IsShown() and first.region.point[4]<x)
                    tick(p.prelude+1.2)
                    assert(not first.region:IsShown() and not second.region:IsShown())
                    NS.Toggle()
                    mockTime=mockTime+1
                    NS.Open()
                    start()
                    -- A hitch can skip both impacts. The stains still belong on the page.
                    mockTime=mockTime+2.5
                    p.scripts.OnUpdate(p)
                    assert(first.region:IsShown() and second.region:IsShown() and not well.drop:IsShown())
                    assert(first.region.point[4]==x)
                """)

    def test_quill_finishes_the_whole_title_before_the_page_turns(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    local p=assert(w.opening, "missing paper layer")
                    assert(p.independentAlpha and p:IsShown() and w:GetAlpha()==0)
                    local function tick(time)
                        mockTime=100+time
                        p.scripts.OnUpdate(p)
                    end
                    local title=assert(p.title)
                    assert(title:IsShown() and not p.front[1]:IsShown())
                    assert(title.pen.asset==NS.UI.media.."TravelQuill.tga")
                    assert(title.ink.asset==NS.UI.media.."TravelInk.tga")
                    assert(not title.ink:IsShown() and title.blank:IsShown())
                    tick(.14)
                    assert(not p.right:IsShown() and p:GetAlpha()>.5 and p:GetAlpha()<.55)
                    assert(title.approach==2.48 and p.duration==6.75)
                    tick(title.approach+.05)
                    assert(title.pen:GetAlpha()==1 and title.ink:IsShown())
                    local first=title.pen.vertices[LOWER_LEFT_VERTEX][1]
                    local tiles={}
                    for n=1,240 do
                        tick(title.approach+.05+n*.009)
                        assert(not p.front[1]:IsShown() and not p.right:IsShown() and w:GetAlpha()==0)
                        assert(title.written:GetWidth()>0)
                        local total=title.written:GetWidth()
                        for _,region in ipairs({title.ink,title.blank}) do
                            if region:IsShown() then
                                local uv=region.texCoord
                                assert(0<=uv[1] and uv[1]<uv[2] and uv[2]<=1)
                                assert(0<=uv[3] and uv[3]<uv[4] and uv[4]<=1)
                                total=total+region:GetWidth()
                            end
                        end
                        assert(math.abs(total-NS.UI.width/2)<.001, "gap in masthead")
                        if title.ink:IsShown() then
                            local uv=title.ink.texCoord
                            tiles[uv[3]*1024*512+uv[1]*512]=true
                        end
                    end
                    local count=0
                    for _ in pairs(tiles) do count=count+1 end
                    assert(count>100 and title.pen.vertices[LOWER_LEFT_VERTEX][1]>first+400)
                    assert(not title.ink:IsShown() and not title.blank:IsShown())
                    tick(p.prelude-.001)
                    assert(title:IsShown() and title.pen:GetAlpha()<.01)
                    assert(title.well.back:GetAlpha()<.01 and title.well.lip:GetAlpha()<.01)
                    tick(p.prelude)
                    assert(not title:IsShown() and p:GetAlpha()==1)
                    assert(p.front[1]:IsShown() and not p.right:IsShown())
                """)

    def test_paper_moves_around_a_fixed_spine_without_scaling_window_children(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client, "AddonGazetteDB={openingAnimation='always',scale=0.8,windowX=0.04,windowY=-0.08}")
                login(lua)
                lua.execute("""
                    local p=assert(w.opening)
                    local title=assert(p.title)
                    local x,y,scale=w.point[4],w.point[5],w:GetScale()
                    local function tick(time)
                        mockTime=100+time
                        p.scripts.OnUpdate(p)
                        assert(w.point[4]==x and w.point[5]==y and w:GetScale()==scale)
                        assert(w:GetWidth()==NS.UI.width and w:GetHeight()==NS.UI.height)
                    end
                    tick(.8)
                    tick(p.prelude)
                    assert(p.right.asset==NS.UI.media.."TravelSpread.tga" and p.right.texCoord[1]==0.5)
                    assert(p.front[1].asset==NS.UI.media.."TravelCover.tga")
                    assert(p.front[1]:IsShown() and not p.inside[1]:IsShown())
                    tick(p.prelude+.72)
                    assert(p.right:IsShown())
                    assert(p.right.gradient[1]=="HORIZONTAL" and p.right.gradient[2]<p.right.gradient[3])
                    assert(p.front[1].vertices[1][1]==0 and p.front[1].vertices[2][1]==0)
                    local edge=p.front[#p.front]
                    assert(edge.vertices[3][1]<0 and edge.vertices[3][2]>0)
                    assert(edge.vertices[4][1]>edge.vertices[3][1],"lower corner should trail")
                    tick(p.prelude+1.2)
                    assert(p.inside[1]:IsShown() and not p.front[1]:IsShown())
                    assert(p.inside[1].asset==p.right.asset and p.inside[1].texCoord[2]==0.5)
                    tick(p.prelude+1.5)
                    assert(math.abs(w:GetAlpha()-.5)<.001)
                    tick(p.prelude+1.64)
                    assert(w:GetAlpha()==1 and p:GetAlpha()>0.8)
                    assert(p.right.gradient[2]>.99)
                    tick(p.duration-.001)
                    assert(p:IsShown() and p:GetAlpha()>0 and p:GetAlpha()<.01)
                    tick(p.duration)
                    assert(w:GetAlpha()==1 and not p:IsShown())
                    assert(not p.scripts.OnUpdate and not events.GLOBAL_MOUSE_DOWN)
                    NS.Refresh()
                    selectView(3)
                    NS.Open("catalog")
                    assert(not p:IsShown())
                    NS.Toggle()
                    click(AddonGazetteMinimapButton)
                    assert(p:IsShown() and w:GetAlpha()==0, "every time includes immediate reopen")
                    NS.Toggle()
                    mockTime=mockTime+1
                    click(AddonGazetteMinimapButton)
                    assert(p==w.opening and p:IsShown() and title:IsShown() and not p.front[1]:IsShown())
                    assert(title.blank:IsShown() and not title.ink:IsShown())
                    mockTime=mockTime+.8
                    p.scripts.OnUpdate(p)
                    dispatch("GLOBAL_MOUSE_DOWN")
                    assert(not p:IsShown() and w:GetAlpha()==1 and not p.scripts.OnUpdate)
                    for _,event in ipairs({"drag","scroll","hide","disable"}) do
                        w:Hide()
                        mockTime=mockTime+2
                        SlashCmdList.ADDONGAZETTE("")
                        assert(p:IsShown())
                        mockTime=mockTime+p.prelude+.6
                        p.scripts.OnUpdate(p)
                        assert(not title:IsShown() and p.front[1]:IsShown())
                        if event=="drag" then w.scripts.OnDragStart(w); w.scripts.OnDragStop(w)
                        elseif event=="scroll" then w.scroll.scripts.OnMouseWheel(w.scroll,-1)
                        elseif event=="disable" then
                            choose(panel.openingAnimation,"Never")
                            assert(not p:IsShown())
                            choose(panel.openingAnimation,"Every time")
                        else w:Hide() end
                        assert(not p:IsShown() and w:GetAlpha()==1 and not events.GLOBAL_MOUSE_DOWN)
                    end
                    w:Hide()
                    mockTime=mockTime+2
                    w:SetAlpha(.85)
                    NS.Open()
                    assert(p:IsShown())
                    mockTime=mockTime+p.duration+.06
                    flush()
                    assert(not p:IsShown() and w:GetAlpha()==.85 and not p.scripts.OnUpdate)
                """)

    def test_missing_inkwell_keeps_the_original_writing_animation(self):
        lua = session("Forever", missing_texture("TravelInkwell"))
        login(lua)
        lua.execute("""
            local p=w.opening
            assert(p.title and not p.title.well and p.duration==4.5)
            mockTime=100.28
            p.scripts.OnUpdate(p)
            assert(p.title.ink:IsShown() and p.title.pen:GetAlpha()==1)
            mockTime=102.5
            p.scripts.OnUpdate(p)
            assert(p.front[1]:IsShown() and not p.title:IsShown())
        """)

    def test_missing_lettering_keeps_the_two_second_page_turn(self):
        for asset in ("TravelInk", "TravelQuill"):
            with self.subTest(asset=asset):
                lua = session("Forever", missing_texture(asset))
                login(lua)
                lua.execute("""
                    local p=assert(w.opening)
                    assert(not p.title and p.front[1]:IsShown())
                    mockTime=101.2
                    p.scripts.OnUpdate(p)
                    assert(p.inside[1]:IsShown() and not p.front[1]:IsShown())
                    mockTime=102
                    p.scripts.OnUpdate(p)
                    assert(not p:IsShown() and w:GetAlpha()==1 and not events.GLOBAL_MOUSE_DOWN)
                """)

    def test_disabled_or_unavailable_opening_art_never_hides_the_window(self):
        for setup in ("AddonGazetteDB={skipOpeningAnimation=true}", missing_texture("TravelSpread")):
            lua = session("Forever", setup)
            login(lua)
            lua.execute("""
                assert(w:GetAlpha()==1 and not events.GLOBAL_MOUSE_DOWN)
                assert(not w.opening or not w.opening:IsShown())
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

    def test_watermark_only_appears_on_empty_daily_news(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client, 'AddonGazetteDB={openingAnimation="never"}')
                login(lua)
                lua.execute("""
                    local c,art=w.content,w.newsWatermark
                    assert(art.parent==c and art.layer=="BACKGROUND" and art:IsShown())
                    assert(art.asset==NS.UI.media.."NewsWatermark.tga")
                    assert(art:GetWidth()==3*art:GetHeight() and art:GetHeight()>0)
                    assert(art:GetAlpha()>0 and art:GetAlpha()<.5)
                    assert(w.newsLinks[1]:IsShown() and not w.manageNews:IsShown())
                    assert(w.newsLinks[1].point[4]<0 and not w.newsLinks[2]:IsShown() and w.newsLinks[3].point[4]>0)
                    click(w.newsLinks[1])
                    assert(NS.UI.state.addon=="AddonGazette" and not NS.HasSubscriptions())
                    click(w.subscribe)
                    selectView(1)
                    assert(w.newsList and not art:IsShown())
                    markAll(w)
                    assert(art:IsShown() and w.manageNews:IsShown() and w.undo:IsShown())
                    assert(c.labels[1].text=="All caught up!" and c.labels[1].align=="CENTER")
                    click(w.undo)
                    assert(w.newsList and not art:IsShown() and not w.manageNews:IsShown())
                    markAll(w)
                    click(w.manageNews)
                    assert(NS.UI.state.view=="catalog" and not art:IsShown())
                    selectView(1)
                    assert(art:IsShown() and w.newsWatermark==art)
                    selectView(3)
                    assert(not art:IsShown())
                    selectView(1)
                    NS.SetSubscribed("AddonGazette",false)
                    NS.Refresh()
                    assert(art:IsShown() and w.headline.text=="No subscribed addons.")
                    assert(w.manageNews:IsShown() and not w.newsLinks[1]:IsShown())
                    NS.SetSubscribed("Late",true)
                    assert(AddonGazette.Register("Late",{
                        schemaVersion=1.1, currentVersion="1", currentReleaseId=1,
                        getReleases=function() return {{id=1,version="1",lines={"News"}}} end,
                    }))
                    flush()
                    assert(w.newsList and not art:IsShown() and c.labels[1].align=="LEFT")
                """)

    def test_empty_news_layout_scales_and_missing_art_keeps_actions(self):
        for missing in (False, True):
            with self.subTest(missing=missing):
                setup = 'function GetLocale() return "deDE" end\nmockWrap=true\n'
                lua = session("Forever", setup + (missing_texture("NewsWatermark") if missing else ""))
                login(lua)
                lua.execute("""
                    local missing=...
                    local c,art=w.content,w.newsWatermark
                    local function check(button)
                        assert(art:IsShown()==not missing and button:IsShown())
                        assert(c:GetHeight()<=w.scroll:GetHeight() and w.scroll:GetVerticalScroll()==0)
                        if not missing then
                            assert(-art.point[5]>=0 and -art.point[5]+art:GetHeight()<-c.labels[1].point[5])
                        end
                        assert(-button.point[5]>=-c.labels[1].point[5]+c.labels[1]:GetStringHeight())
                    end
                    NS.SetOption("fontSize",18)
                    check(w.newsLinks[1])
                    click(w.newsLinks[1])
                    assert(NS.UI.state.addon=="AddonGazette" and not NS.HasSubscriptions())
                    click(w.subscribe)
                    selectView(1)
                    markAll(w)
                    for _,size in ipairs({10,12,14,16,18}) do
                        NS.SetOption("fontSize",size)
                        assert(c.labels[1].text=="Alles gelesen!" and c.labels[1].size==NS.UI.readerSize(19))
                        for _,scale in ipairs({.8,.9,1,1.1,1.2}) do
                            NS.SetOption("scale",scale)
                            check(w.manageNews)
                        end
                    end
                    click(w.manageNews)
                    assert(NS.UI.state.view=="catalog" and not art:IsShown())
                """, missing)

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
                        -- Keep the wrapping and row positions independent of Gazette's own releases.
                        local prior={id=1,version="1.0",headline="Saved routes",lines={"Previous"}}
                        local latest={id=2,version="2.0",date="2026-12-16",headline="Route planning",
                            changes={
                                {type="fixed",text=string.rep("Route ",20)},
                                {type="added",text=string.rep("Tracker ",16)},
                            }}
                        assert(AddonGazette.Register("Atlas",{
                            schemaVersion=1.1, currentVersion=latest.version, currentReleaseId=latest.id,
                            profile={title="Atlas Guide", locale=GetLocale(), logo="Media/Atlas.tga"},
                            getReleases=function() return {latest,prior} end,
                        }))
                        NS.SetSubscribed("Compass",true)
                        NS.SetSubscribed("Atlas",true)
                        NS.SetUnread("Compass",2,true)
                        NS.SetUnread("Compass",1,true)
                        NS.SetUnread("Atlas",prior.id,true)
                        flush()
                        NS.Open("news")
                        local c=w.content
                        for _,size in ipairs({10,12,14,16,18}) do
                            NS.SetOption("fontSize",size)
                            assert(not hasPanelButton(c) and w.approve.template==nil)
                            assert(w.headline.text==NS.NewsCaption(5,2))
                            assert(c.foldCount==4 and c.folds[1].logo.width==30)
                            local delta=(size-14)/2
                            assert(c.folds[1].detail.size==12+delta and not c.folds[1].count:IsShown())
                            assert(c.folds[1].title.size==16+delta and c.folds[2].title.size==13+delta)
                            assert(c.folds[1].detail.text:find(german and "16. Dez. 2026" or "Dec 16, 2026",1,true))
                            assert(not c.folds[1].detail.text:find(GetLocale()))
                            c.folds[1].scripts.OnEnter(c.folds[1])
                            assert(GameTooltip.lines[1]:find(GetLocale()))
                            c.folds[1].scripts.OnLeave(c.folds[1])
                            assert(c.labels[1].size==19+delta and c.labels[3].size==size)
                            assert(c.labels[2].text:find(german and "Behoben" or "Fixed"))
                            assert(c.labels[4].text:find(german and "Neu" or "Added"))
                            assert(c.labels[6].text:find(german and "Behoben" or "Fixed"))
                            assert(c.labels[7].text:find("Gamepad") and c.labelCount==7)
                            assert(c.labels[1].point[4]==c.labels[6].point[4] and c.labels[7].width<=40*size)
                            assert(c.labels[3].point[4]==c.labels[7].point[4] and c.labels[7].point[4]>54)
                            assert(c.folds[2].title.text:find(prior.headline,1,true))
                            assert(c.folds[4].title.text==(german and "2 frühere Updates" or "2 earlier updates"))
                            assert(not c.folds[4].more:IsShown())
                            if size==14 then assert(c:GetHeight()<=w.scroll:GetHeight()) end
                        end
                        click(c.folds[2])
                        assert(c.labels[6].text==prior.headline and NS.NewsCount()==5)
                        local menu=openMenu(c.folds[2].more)
                        assert(menu[1].text:find(prior.version,1,true))
                        assert(menu[2].text:find("Atlas Guide") and menu[2].text:find("2"))
                        menu[1].action()
                        assert(NS.UnreadCount("Atlas")==1 and c.folds[2].key=="Compass")
                        click(w.undo)
                        assert(c.labels[6].text==prior.headline and NS.NewsCount()==5)
                        openMenu(w.newsView)[1].action()
                        assert(c.labelCount==7 and c.foldCount==4 and NS.DB.newsLayout=="latest")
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
                        for _,size in ipairs({10,12,14,16,18}) do
                            NS.SetOption("fontSize",size)
                            assert(c.logos[1].width==30 and c.labels[1].text=="Compass")
                            assert(c.labels[2].text:find("Ada") and c.labels[2].text:find("7"))
                            assert(c.labels[3].text=="Directions" and c.labels[4].text=="Direction")
                            local delta=(size-14)/2
                            assert(c.labels[1].size==16+delta and c.labels[2].size==12+delta)
                            assert(c.labels[3].size==13+delta and c.labels[4].size==19+delta)
                            assert(c.labels[5].size==13+delta and c.labels[6].size==size)
                            assert(c.labels[6].text:find("Gamepad") and c.labels[6].width<=40*size)
                            assert(c.labels[4].point[4]==c.labels[6].point[4] and c.labels[7].text=="Release 6")
                            assert(c.foldCount==5 and first.row.expanded and first.more:IsShown())
                            assert(first.title.size==14+delta and first.detail.size==12+delta)
                            assert(not first.detail.text:find(GetLocale()) and not first.preview:IsShown())
                            assert(first.count:IsShown() and w.approve:GetText():find("7"))
                        end
                        local stale=openMenu(first.more)[1]
                        w.scroll:SetVerticalScroll(18)
                        stale.action()
                        click(first)
                        assert(not first.row.expanded and first.title.text=="7" and first.preview:IsShown())
                        assert(first.preview.text:find("Direction") and first.preview.text:find("Gamepad"))
                        assert(c.labels[4].text=="Release 6" and NS.NewsCount()==8)
                        click(w.overview)
                        assert(c.foldCount==7 and c.labelCount==3)
                        local caption=w.overview:GetText()
                        click(c.folds[2])
                        assert(c.foldCount==7 and w.overview:GetText()==caption,
                            "opening a preview left the version overview")
                        assert(c.folds[1].preview:IsShown() and not c.folds[2].preview:IsShown())
                        assert(c.folds[3].preview:IsShown() and c.labels[4].text=="Release 6")
                        assert(w.approve:IsShown() and NS.NewsCount()==8)
                        click(c.folds[2])
                        assert(c.foldCount==7 and c.labelCount==3 and c.folds[2].preview:IsShown(),
                            "closing a preview left only the selected version")
                        assert(w.overview:GetText()==caption and NS.NewsCount()==8)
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
                        assert(w.newsLogin:IsShown() and not w.newsLogin.template and #openMenu(w.newsView)==4)
                        click(w.newsLogin)
                        assert(w.newsLogin.check:IsShown() and NS.DB.autoOpen and NS.NewsCount()==7)
                        assert(c.folds[1].logo:IsShown() and not c.folds[1].row.history)
                    """)

    def test_history_preview_and_expanded_notes_share_the_same_left_edge(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    mockWrap=true
                    local ui,c=NS.UI,w.content
                    local changes={id=1,version="1.9.17",date="2026-12-21",headline="Tracking",
                        kinds={"changed","changed","fixed"},lines={string.rep("RareScanner ",20),"B","C"}}
                    local plain={id=2,version="1.9.18",lines={"Questie"}}
                    local markdown={id=3,version="1.9.19",lines={"Maps"},blocks={{markdown="Maps"}}}
                    local styled={id=4,version="1.9.20",lines={"Note","Right","Center"},
                        blocks={{size=16},{align="right"},{align="center"}}}
                    local function draw(expanded)
                        ui.beginPage()
                        for _,r in ipairs({changes,plain,markdown,styled}) do
                            ui.historyRow("Next",r,expanded)
                        end
                        ui.endPage()
                    end
                    for _,size in ipairs({10,12,14,16,18}) do
                        NS.SetOption("fontSize",size)
                        for _,scale in ipairs({1,0.8,0.9,1.1,1.2}) do
                            NS.SetOption("scale",scale)
                            draw(false)
                            local first=c.folds[1]
                            local versionX=first.point[4]+first.title.point[2]
                            local previewX=first.point[4]+first.preview.point[2]
                            for _,row in ipairs(c.folds) do
                                if row:IsShown() then
                                    assert(row.point[4]+row.preview.point[2]==previewX)
                                    if scale==0.8 then
                                        assert(previewX==versionX)
                                        local gap=row.title.point[3]-row.preview.point[3]
                                        assert(gap>(row.title:GetStringHeight()+row.preview:GetStringHeight())/2)
                                    else
                                        assert(versionX+row.title.width<previewX)
                                    end
                                end
                            end
                            draw(true)
                            for _,i in ipairs({1,3,4,6,7,8,9}) do
                                local line=c.labels[i]
                                assert(line.point[4]==previewX and line.align=="LEFT",
                                    line.text.." moved when expanding at "..size.." / "..scale)
                                assert(line.point[4]+line.width<=ui.contentWidth)
                            end
                            assert(c.labels[2].point[4]==versionX and c.labels[5].point[4]==versionX)
                            assert(c.labels[10].align=="RIGHT" and c.labels[11].align=="CENTER")
                        end
                    end
                """)

    def test_version_overview_uses_two_lines_and_distinguishes_import_dates(self):
        for client in CLIENTS:
            for locale in ("enUS", "deDE"):
                with self.subTest(client=client, locale=locale):
                    lua = session(client, f'function GetLocale() return "{locale}" end')
                    login(lua)
                    lua.execute(r"""
                        mockWrap=true
                        local german=GetLocale()=="deDE"
                        local ui,c=NS.UI,w.content
                        local longText=string.rep("Überlang |Hliteral ",90)
                        local title="Macros"
                        local old={id=1,version="1.0",importedOn="2026-03-04",headline=title,lines={longText}}
                        local dup={id=2,version="2.0",date="2026-03-01",headline=title,lines={title}}
                        local long={id=3,version=string.rep("v",80),lines={longText}}
                        local date=german and "4. März 2026" or "Mar 4, 2026"
                        local imported=german and "Importiert am " or "Imported on "
                        for _,size in ipairs({10,12,14,16,18}) do
                            NS.SetOption("fontSize",size)
                            ui.beginPage()
                            for _,release in ipairs({old,dup,long}) do
                                ui.historyRow("Atlas",release,false)
                            end
                            ui.endPage()
                            local first,second,third=unpack(c.folds,1,3)
                            assert(first.detail.text==imported..date)
                            assert(second.detail.text==(german and "1. März 2026" or "Mar 1, 2026"))
                            assert(third.detail.text=="")
                            assert(first.preview.text==title.."\n"..NS.SafeText(longText))
                            assert(second.preview.text==title and third.preview.text==NS.SafeText(longText))
                            assert(first.height>second.height)
                            for _,row in ipairs({first,second,third}) do
                                local preview=row.preview
                                assert(preview.wordWrap and preview.maxLines==2 and preview.size==13+(size-14)/2)
                                assert(preview:GetStringHeight()<=2*preview.size+preview.spacing)
                                assert(row.height>=preview:GetStringHeight() and row.height>=row.title:GetStringHeight())
                                assert(row.detail.align=="RIGHT" and row.detail.point[1]=="RIGHT")
                                assert(row.detail.point[2]==first.detail.point[2])
                                assert(row.title.point[2]+row.title.width<preview.point[2])
                                assert(preview.point[2]==first.preview.point[2])
                                assert(preview.point[2]+preview.width+row.detail.width<row.width)
                            end
                            first.scripts.OnEnter(first)
                            assert(GameTooltip.lines[2]==first.preview.text)
                            first.scripts.OnLeave(first)
                        end
                        NS.SetSubscribed("AddonGazette",true)
                        NS.Open("news")
                        openMenu(w.newsView)[3].action()
                        local row=c.folds[1]
                        assert(row.logo:IsShown() and row.preview:IsShown() and row.detail.align=="LEFT")
                        assert(row.preview.maxLines==1 and not row.preview.wordWrap and row.preview.spacing==0)
                    """)

    def test_demo_tabs_folds_filters_and_read_undo(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                lua = session(client)
                login(lua)
                lua.execute("""
                    SlashCmdList.ADDONGAZETTE("demo")
                    assert(NS.IsDemo() and #w.catalogList.items==20 and NS.NewsCount()==30)
                    click(w.catalogTabs[3])
                    assert(w.content.cardCount==4 and NS.UI.state.category=="quests")
                    selectView(1)
                    assert(w.newsList and w.content.foldCount>0)
                    assert(#openMenu(w.newsView)==4 and not w.newsLogin:IsShown() and w.newsExit:IsShown())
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
