-- Main frame, common controls and view dispatch. Each view draws one page
-- into the shared scroll child and owns its controls outside that child.
local _, NS = ...
local UI, L = NS.UI, NS.L
local state, w = UI.state
local offsetX, offsetY

function UI.button(parent, width, handler, label)
    local button = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
    button:SetSize(width, 24)
    if handler then button:SetScript("OnClick", handler) end
    if label then button:SetText(label) end
    return button
end

function UI.fillHelp(tooltip, title, description, detail)
    -- Retail's numeric SetText overload interprets the fifth argument as alpha.
    if GameTooltip_SetTitle then
        GameTooltip_SetTitle(tooltip, title, NORMAL_FONT_COLOR, true)
    else
        tooltip:SetText(title)
    end
    tooltip:AddLine(description, 1, 1, 1, true)
    if detail then tooltip:AddLine(detail, 1, 0.82, 0, true) end
end

local function showHelp(control)
    GameTooltip:SetOwner(control, "ANCHOR_RIGHT")
    local help = control.gazetteHelp
    UI.fillHelp(GameTooltip, help.title, help.text, help.detail)
    GameTooltip:Show()
end

-- A button can change its action while the cursor is still over it.
-- Install hooks once and refresh only the tooltip that belongs to it.
function UI.setHelp(control, title, description, detail)
    if not control.gazetteHelp then
        control.gazetteHelp = {}
        control:HookScript("OnEnter", showHelp)
        control:HookScript("OnLeave", UI.hideTooltip)
        control:HookScript("OnHide", UI.hideTooltip)
    end
    local help = control.gazetteHelp
    help.title, help.text, help.detail = title, description, detail
    if GameTooltip:IsOwned(control) then showHelp(control) end
end

function UI.check(parent, text, onClick, labelLimit)
    local check = CreateFrame("CheckButton", nil, parent, "UICheckButtonTemplate")
    check.label = check:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    check.label:SetPoint("LEFT", check, "RIGHT", 3, 0)
    check.label:SetText(text)
    if labelLimit then
        local width = math.min(check.label:GetStringWidth(), labelLimit)
        check.label:SetJustifyH("LEFT")
        check.label:SetWidth(width + 1)
        check:SetHitRectInsets(0, -width - 4, 0, 0)
    end
    check:SetScript("OnClick", function(self) onClick(self:GetChecked() == true) end)
    return check
end

local function position()
    local width, height = UIParent:GetWidth(), UIParent:GetHeight()
    local scale = math.min(NS.DB.scale, width / (UI.width+116), height / (UI.height+40))
    w:SetScale(scale)
    w:ClearAllPoints()
    local x = offsetX and offsetX * width / scale or -26
    local y = offsetY and offsetY * height / scale or 0
    w:SetPoint("CENTER", UIParent, "CENTER", x, y)
end

function NS.CenterWindow()
    offsetX, offsetY = nil, nil
    NS.DB.windowX, NS.DB.windowY = nil, nil
    if w then position() end
end

local function stopDrag(self)
    if not self.dragging then return end
    self:StopMovingOrSizing()
    self.dragging = nil
    local x, y = self:GetCenter()
    if x and y then
        local scale = self:GetScale()
        offsetX = x * scale / UIParent:GetWidth() - 0.5
        offsetY = y * scale / UIParent:GetHeight() - 0.5
        if not NS.DB.forgetPosition then
            NS.DB.windowX, NS.DB.windowY = offsetX, offsetY
        end
    end
end

-- Draw the small signs and window outline without client-specific atlases.
local function goldMark(button, x, y, width, height)
    local mark = button:CreateTexture(nil, "ARTWORK")
    mark:SetSize(width, height)
    mark:SetPoint("CENTER", x, y)
    mark:SetColorTexture(0.92, 0.77, 0.53, 1)
end

local function sizeControl(parent, key, width)
    local group = CreateFrame("Frame", nil, parent)
    group:SetSize(width + 44, 20)
    group.key = key
    local function adjust(button)
        if button.target and button.target ~= NS.DB[key] then
            NS.SetOption(key, button.target)
        end
    end
    local function sign(side)
        local button = UI.newsButton(group, 22, "", adjust)
        button:SetHeight(20)
        button:SetPoint(side)
        button:SetMotionScriptsWhileDisabled(true)
        goldMark(button, 0, 0, 10, 2)
        if side == "RIGHT" then goldMark(button, 0, 0, 2, 10) end
        return button
    end
    group.minus, group.plus = sign("LEFT"), sign("RIGHT")
    local value = UI.newsButton(group, width, "", adjust)
    group.value = value
    value:SetHeight(20)
    value:SetPoint("CENTER")
    if key == "scale" then
        value.label:ClearAllPoints()
        value.label:SetPoint("CENTER", 9, 0)
        goldMark(value, -20, 4, 14, 2)
        goldMark(value, -20, -4.5, 14, 1)
        goldMark(value, -26.5, 0, 1, 10)
        goldMark(value, -13.5, 0, 1, 10)
    end
    return group
end

local function refreshSize(group)
    local key, text = group.key, NS.SettingsText
    local current = NS.DB[key]
    -- Keep the saved preference visible even if the screen temporarily
    -- limits the window. Show the effective percentage in the tooltip.
    local actual = key == "scale" and math.floor(w:GetScale() * 100 + 0.5)
    if group.current == current and group.actual == actual then return end
    group.current, group.actual = current, actual
    local smaller, default, larger = NS.OptionSteps(key)
    local detail, caption
    if key == "scale" then
        current = math.floor(current * 100 + 0.5)
        if actual < current then detail = text.fittedScale:format(actual) end
        caption = current .. "%"
    else
        caption = "Aa " .. current
    end
    group.value:SetText(caption)
    group.minus.target, group.value.target, group.plus.target = smaller, default, larger
    local title = text[key].label:format(current)
    local reset = key == "scale" and math.floor(default * 100 + 0.5) .. "%" or tostring(default)
    local tip = text.sizeControls:format(reset)
    for _, button in ipairs({group.minus, group.value, group.plus}) do
        button:SetEnabled(button.target ~= nil)
        button:SetAlpha(button.target and 1 or 0.35)
        UI.setHelp(button, title, tip, detail)
    end
end

local function createSizeControls(w)
    -- Align with the native close button across all portrait templates. The
    -- title is shared by every tab and stays clear of the varying footer.
    local title = w.TitleContainer or w
    w.windowScale = sizeControl(title, "scale", 64)
    w.windowScale:SetPoint("RIGHT", w.CloseButton, "LEFT", -8, 0)
    w.fontSize = sizeControl(title, "fontSize", 48)
    w.fontSize:SetPoint("RIGHT", w.windowScale, "LEFT", -16, 0)
    local divider = w.windowScale:CreateTexture(nil, "ARTWORK")
    divider:SetSize(1, 12)
    divider:SetPoint("RIGHT", w.windowScale, "LEFT", -8, 0)
    divider:SetColorTexture(0.82, 0.64, 0.37, 0.6)
end

local function createTabs(w)
    for i, data in ipairs(UI.tabs) do
        local tab = UI.sideTab(w, data)
        data.frame = tab
        tab:SetFrameLevel(w:GetFrameLevel() + 2)
        if i == 1 then
            tab:SetPoint("TOPLEFT", w, "TOPRIGHT", 0, -58)
        else
            tab:SetPoint("TOPLEFT", UI.tabs[i-1].frame, "BOTTOMLEFT", 0, -2)
        end
    end
    w.badge = UI.tabs[1].frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    w.badge:SetPoint("BOTTOMRIGHT", -5, 6)
    w.badge:SetShadowOffset(1, -1)
    w.badge:SetShadowColor(0,0,0,1)
end

local function createWindow()
    local w = CreateFrame("Frame", "AddonGazetteWindow", UIParent, "PortraitFrameTemplate")
    w:Hide()
    -- This standalone window can close in combat without going through HideUIPanel.
    w.CloseButton:SetScript("OnClick", function() w:Hide() end)
    w:SetSize(UI.width, UI.height)
    w:SetFrameStrata("DIALOG")
    w:EnableMouse(true)
    w:SetMovable(true)
    w:SetClampedToScreen(true)
    w:SetClampRectInsets(0, 62, 0, 0)
    w:RegisterForDrag("LeftButton")
    w:SetScript("OnDragStart", function(self) self.dragging = true; self:StartMoving() end)
    w:SetScript("OnDragStop", stopDrag)
    w:HookScript("OnHide", stopDrag)
    w:HookScript("OnHide", function(self)
        NS.searchCache = nil
        -- Hiding UIParent temporarily does not close this window.
        if not self:IsShown() and NS.IsDemo() then
            NS.ShowDemo(false)
            self.demo, self.demoFromWelcome = nil, nil -- start a fresh navigation path on the next open
        end
    end)
    if w.SetPortraitTextureRaw then w:SetPortraitTextureRaw(UI.media .. "AddonGazette.tga") end
    createSizeControls(w)
    createTabs(w)

    local scroll = CreateFrame("ScrollFrame", "AddonGazetteScrollFrame", w, "ScrollFrameTemplate")
    if scroll.ScrollBar and scroll.ScrollBar.SetHideIfUnscrollable then
        scroll.ScrollBar:SetHideIfUnscrollable(true)
    end
    scroll:SetPoint("TOPLEFT", 30, -90)
    scroll:SetPoint("BOTTOMRIGHT", -48, 58)
    scroll:EnableMouseWheel(true)
    local c = CreateFrame("Frame", nil, scroll)
    c:SetSize(UI.contentWidth, 1)
    c.labels, c.buttons, c.cards, c.logos, c.rules, c.folds = {}, {}, {}, {}, {}, {}
    scroll:SetScrollChild(c)
    w.scroll, w.content = scroll, c
    UI.createNews(w)
    UI.createCatalog(w)
    UI.createSearch(w)
    w.exitDemo = UI.button(w, 145, NS.ToggleLive, L("Exit demo"))
    w.exitDemo:SetPoint("BOTTOMLEFT", 20, 19)
    w.previous = CreateFrame("Button", nil, w, "PagingControlsPrevPageButtonTemplate")
    w.previous:SetScript("OnClick", function() UI.changePage(-1) end)
    w.next = CreateFrame("Button", nil, w, "PagingControlsNextPageButtonTemplate")
    w.next:SetScript("OnClick", function() UI.changePage(1) end)
    w.next:SetPoint("BOTTOMRIGHT", -38, 18)
    w.previous:SetPoint("RIGHT", w.next, "LEFT", -5, 0)
    w.page = w:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    w.page:SetPoint("RIGHT", w.previous, "LEFT", -10, 0)
    -- A running client may still have the previous TOC cached on /reload.
    if UI.attachOpening then UI.attachOpening(w) end
    tinsert(UISpecialFrames, w:GetName())
    return w
end

function UI.refresh(resetScroll)
    if state.releaseId and not NS.GetRelease(state.addon, state.releaseId) then return UI.back() end
    local index = state.view == "catalog" and not state.addon
    local news = state.view == "news"
    local reading = news or (state.view == "catalog" and state.addon ~= nil)
    UI.detachNews()
    w.welcomeSelection, w.catalogList, w.historyLines = nil, nil, nil
    refreshSize(w.fontSize)
    refreshSize(w.windowScale)
    UI.beginPage()
    if w.catalogPaper then w.catalogPaper:SetShown(index) end
    if w.catalogEdge then w.catalogEdge:SetShown(index) end
    w.subscriptionDivider:SetShown(index)
    w.catalogHeading:SetShown(index)
    w.catalogCount:SetShown(index)
    w.catalogDivider:SetShown(index)
    w.catalogSearch:SetShown(index)
    for _, button in ipairs(w.catalogTabs) do button:SetShown(index) end
    w.unsupportedTab:SetShown(index and not NS.IsDemo())
    for _, control in ipairs(w.searchControls) do control:SetShown(state.view == "search") end
    for _, key in ipairs({"back","overview","subscribe","retry","previous","next","page",
        "newsView","approve","undo","manageNews","newsWatermark"}) do w[key]:Hide() end
    for _, link in ipairs(w.newsLinks) do link:Hide() end
    w.exitDemo:SetShown(NS.IsDemo() and not reading)
    w.newsHeader:SetShown(reading)
    w.headline:SetShown(news)
    w.newsFooter:SetShown(reading)
    w.newsLogin:SetShown(news and not NS.IsDemo())
    w.newsExit:SetShown(reading and NS.IsDemo())
    local top = state.view == "search" and 126 or index and UI.catalogContentTop or 90
    w.scroll:SetPoint("TOPLEFT", 30, -top)
    local count = NS.NewsCount()
    w.badge:SetShown(count > 0 and not NS.DB.hideCount)
    w.badge:SetText(tostring(count))
    for _, tab in ipairs(UI.tabs) do
        local selected = tab.key == state.view
        tab.frame:SetGazetteSelected(selected)
        if selected then
            local title = NS.IsDemo() and "Addon Gazette · " .. L("Demo") or "Addon Gazette"
            w:SetTitle(title .. "  ·  " .. tab.label)
        end
    end
    if news then UI.drawNews()
    elseif state.view == "catalog" then UI.drawCatalog()
    else UI.drawSearch() end
    if not w.newsList then
        UI.endPage()
        -- Back can replace a short version index with a long page. Update
        -- the native scroll range before restoring its previous offset.
        if state.scroll then w.scroll:UpdateScrollChildRect() end
        if resetScroll or news then w.scroll:SetVerticalScroll(0) end
    end
    if NS.UpdateLauncher then NS.UpdateLauncher() end
end

function NS.IsOpen()
    return w and w:IsShown()
end

function NS.Refresh()
    if NS.IsOpen() then
        if not w.dragging then position() end
        UI.refresh()
    end
end

function NS.Open(view)
    if not w then
        w = createWindow()
        UI.window = w
    end
    local opening = not w:IsShown()
    if view == "news" or (opening and state.view == "news") then state.news = nil end
    if opening then
        offsetX, offsetY = NS.DB.windowX, NS.DB.windowY
        position()
    end
    if w.demo ~= NS.IsDemo() then
        w.demo = NS.IsDemo()
        w.demoFromWelcome = nil
        UI.reset()
        view = view or "news"
    end
    if view == "catalog" then
        state.category, state.catalogQuery = "all", ""
        w.catalogSearch:SetText("")
    end
    if view then UI.navigate(view) else UI.refresh() end
    w:Show()
    if opening and w.playOpening then w.playOpening() end
end

function NS.Toggle()
    if NS.IsOpen() then w:Hide() else NS.Open() end
end
