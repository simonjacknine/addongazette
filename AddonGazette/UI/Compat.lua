-- XML templates are gated by Blizzard's per-client load lists. Even when
-- a template exists, its regions and mixin methods can differ.
local _, NS = ...
local UI = NS.UI
local project = WOW_PROJECT_ID
UI.isClassic = project ~= nil and (project == WOW_PROJECT_CLASSIC
    or project == WOW_PROJECT_BURNING_CRUSADE_CLASSIC or project == WOW_PROJECT_MISTS_CLASSIC)
UI.sharedCatalog = UI.isClassic or (project ~= nil and project == WOW_PROJECT_MAINLINE)

function UI.hasTemplate(name)
    return C_XMLUtil and C_XMLUtil.GetTemplateInfo and C_XMLUtil.GetTemplateInfo(name)
end

function UI.hasAtlas(name)
    return C_Texture and C_Texture.GetAtlasInfo and C_Texture.GetAtlasInfo(name)
end

-- A late leave, click or drag can run after another control claimed the tooltip.
function UI.hideTooltip(owner)
    if GameTooltip:IsOwned(owner) then GameTooltip:Hide() end
end

-- Use the same click targets, tooltip text and selection feedback without
-- depending on tab textures from another game client.
local function iconTab(parent, icon, label, size)
    local tab = CreateFrame("Button", nil, parent)
    local base = tab:CreateTexture(nil, "BACKGROUND")
    base:SetAllPoints()
    base:SetColorTexture(0.09, 0.13, 0.15, 1)
    local image = tab:CreateTexture(nil, "ARTWORK")
    image:SetPoint("CENTER")
    image:SetSize(size, size)
    image:SetTexture(icon)
    local highlight = tab:CreateTexture(nil, "HIGHLIGHT")
    highlight:SetAllPoints()
    highlight:SetColorTexture(1, 0.86, 0.52, 0.22)
    tab:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText(label)
        GameTooltip:Show()
    end)
    tab:SetScript("OnLeave", UI.hideTooltip)
    tab:SetScript("OnHide", UI.hideTooltip)
    function tab:SetGazetteSelected(selected)
        if selected then base:SetColorTexture(1, 0.81, 0.38, 1)
        else base:SetColorTexture(0.09, 0.13, 0.15, 1) end
        image:SetAlpha(selected and 1 or 0.75)
    end
    return tab, base, image, highlight
end

function UI.sideTab(parent, data)
    local function open() UI.navigate(data.key) end
    local template = "LargeSideTabButtonTemplate"
    if UI.hasTemplate(template) then
        local tab = CreateFrame("Frame", nil, parent, template)
        if tab.Icon and tab.SetFillToInterior and tab.SetCustomOnMouseUpHandler and tab.SetChecked then
            tab:EnableMouse(true)
            tab.Icon:SetTexture(data.icon)
            tab:SetFillToInterior(true)
            tab.tooltipText = data.label
            tab:SetCustomOnMouseUpHandler(function(_, button, inside)
                if button == "LeftButton" and inside then open() end
            end)
            tab.SetGazetteSelected = tab.SetChecked
            return tab
        end
        tab:Hide()
    end
    local tab = iconTab(parent, data.icon, data.label, 42)
    tab:SetSize(52, 52)
    tab:SetScript("OnClick", open)
    return tab
end

-- Classic has no CommonSideTab art. Use its native action button surround,
-- keeping the same hit area, spacing and feedback as the rotated Retail tab.
local function sharedCategoryTab(parent, icon, label, height)
    local tab, base, image, highlight = iconTab(parent, icon, label, 28)
    tab:SetSize(44, height)
    local classic = UI.isClassic
    local frame = classic and "ui-hud-actionbar-iconframe" or "common-sidetab"
    local hover = frame .. (classic and "-mouseover" or "-hover")
    local checked = frame .. (classic and "-down" or "-selected")
    if not UI.hasAtlas(frame) or not UI.hasAtlas(hover) or not UI.hasAtlas(checked) then return tab end

    local mask = tab:CreateMaskTexture()
    local maskFile = classic and 4626072 or 8269862
    if mask:SetTexture(maskFile, "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE") == false then return tab end
    local selected = tab:CreateTexture(nil, "OVERLAY")
    base:ClearAllPoints()
    base:SetAtlas(frame, false)
    selected:SetAtlas(checked, false)
    selected:SetAllPoints(base)
    highlight:ClearAllPoints()
    highlight:SetAtlas(hover, false)
    highlight:SetAllPoints(base)
    if classic then
        -- The action button is a transparent rim drawn over the icon.
        base:SetDrawLayer("ARTWORK", 1)
        mask:SetPoint("CENTER", base, "CENTER")
    else
        mask:SetAllPoints(base)
        for _, layer in ipairs({base, mask, selected, highlight}) do
            layer:SetRotation(math.pi / 2)
        end
        selected:SetBlendMode("ADD")
    end
    image:AddMaskTexture(mask)
    image:SetTexCoord(0.03125, 0.96875, 0.03125, 0.96875)
    highlight:SetBlendMode("ADD")
    highlight:SetAlpha(0.55)
    tab.selection, tab.gazetteIcon = selected, image
    local fade = selected:CreateAnimationGroup()
    local alpha = fade:CreateAnimation("Alpha")
    alpha:SetFromAlpha(0.2)
    alpha:SetToAlpha(1)
    alpha:SetDuration(0.12)

    local function layout(pressed)
        local size = pressed and height-3 or height
        base:SetPoint("CENTER", tab, "CENTER", 0, pressed and -2 or tab.chosen and 2 or 0)
        if classic then
            -- The 46x45 action frame has less padding than the Retail tab.
            -- Preserve the native 64x64 mask's scale relative to that frame.
            local side = size * 0.9
            base:SetSize(side, side)
            mask:SetSize(side * 64 / 46, side * 64 / 45)
            image:SetSize(side * 0.94, side * 0.94)
            image:SetPoint("CENTER", base, "CENTER")
        else
            base:SetSize(size, size)
            -- The 45x60 opening is three pixels left of centre before rotation.
            image:SetSize(size * 0.82, size * 0.82)
            image:SetPoint("CENTER", base, "CENTER", 0, -size * 3 / 45)
        end
        image:SetAlpha(pressed and 0.7 or 1)
    end
    function tab:SetGazetteSelected(chosen)
        if self.chosen == chosen then return end
        self.chosen = chosen
        selected:SetShown(chosen)
        fade:Stop()
        if chosen then fade:Play() end
        layout(false)
    end
    tab:HookScript("OnMouseDown", function(_, key) if key == "LeftButton" then layout(true) end end)
    tab:HookScript("OnMouseUp", function() layout(false) end)
    tab:HookScript("OnHide", function() layout(false) end)
    tab:SetGazetteSelected(false)
    return tab
end

-- Forever's SetSquareMode writes TabSideExtraSpacing shared with
-- PlayerSpellsFrame (#9). Only configure this button's artwork.
local squareArt = {
    SquareBackground = "spellbook-Tab-Frame-C60",
    SquareBackgroundActive = "spellbook-Tab-Frame-Glow-C60",
    SquareBackgroundActiveGlow = "spellbook-Tab-Frame-glow-gradient-C60",
}

local function setupSquareTab(tab)
    if not (tab.Icon and tab.IconMask and tab.RotatedTextures
        and tab.SetTooltipText and tab.SetTabSelected) then return false end
    for region, atlas in pairs(squareArt) do
        if not tab[region] or not UI.hasAtlas(atlas) then return false end
        tab[region]:SetAtlas(atlas, true)
    end
    for _, texture in ipairs(tab.RotatedTextures) do texture:Hide() end
    tab.squareMode = true
    tab:SetTabSelected(false)
    return true
end

function UI.categoryTab(parent, icon, label, height)
    if UI.sharedCatalog then return sharedCategoryTab(parent, icon, label, height) end
    local template = "TabSystemTopButtonTemplate"
    if not parent.simpleCategoryTabs and UI.hasTemplate(template) then
        local tab = CreateFrame("Button", nil, parent, template)
        if setupSquareTab(tab) then
            tab:SetSize(44, height)
            tab.Icon:SetTexture(icon)
            tab.Icon:Show()
            tab.IconMask:Show()
            tab:SetTooltipText(label)
            tab.SetGazetteSelected = tab.SetTabSelected
            return tab
        end
        -- Probe an incomplete template just once per window.
        tab:Hide()
        parent.simpleCategoryTabs = true
    end
    local tab = iconTab(parent, icon, label, 28)
    tab:SetSize(44, height)
    return tab
end

-- Forever's MenuProxy callbacks enter the protected gamepad binding stack
-- (WoWUIBugs #896). Check the active UI each time a menu opens.
local forever = project and project == WOW_PROJECT_CAMELOT
local transitionEvent = forever and "INPUT_DEVICE_INTERFACE_TRANSITION"
if transitionEvent and C_EventUtils and C_EventUtils.IsEventValid
    and not C_EventUtils.IsEventValid(transitionEvent) then transitionEvent = nil end

function UI.useGamepadMenu()
    return forever and InputUtil and InputUtil.IsGamepadUIEnabled and InputUtil.IsGamepadUIEnabled()
end

-- Forever's menu manager dismisses a mouse menu when its owner becomes
-- invisible. Give it a child we can hide without hiding or rebinding the row.
function UI.readerMenuAnchor(owner)
    if not forever then return end
    local anchor = owner.gazetteMenuAnchor
    if not anchor then
        anchor = CreateFrame("Frame", nil, owner)
        anchor:SetAllPoints(owner)
        if transitionEvent then
            anchor:SetScript("OnEvent", function(self) self:Hide() end)
            anchor:SetScript("OnHide", function(self) self:UnregisterEvent(transitionEvent) end)
        end
        owner.gazetteMenuAnchor = anchor
    end
    if transitionEvent then anchor:RegisterEvent(transitionEvent) end
    anchor:Show()
    return anchor
end

-- The reader, search and settings share a small subset of the menu API.
-- Collect choices afresh on each open. Keep only one page of real buttons.
local pageSize = 8
local function collectChoices(owner, generate)
    local items, selected, root = {}, 1, {}
    function root:CreateButton(caption, action)
        items[#items + 1] = {caption=caption, action=action}
    end
    function root:CreateDivider()
        items.divider = #items
    end
    function root:CreateRadio(caption, isSelected, action)
        self:CreateButton(caption, action)
        local item = items[#items]
        item.checked = isSelected()
        if item.checked then selected = #items end
        function item:SetTooltip(fill) self.tooltip = fill end
        return item
    end
    generate(owner, root)
    return items, math.ceil(selected / pageSize)
end

local function choiceButton(popup)
    local button = CreateFrame("Button", nil, popup)
    local label = button:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    button.label = label
    label:SetJustifyH("LEFT")
    label:SetNonSpaceWrap(true)
    label:SetMaxLines(2)
    button:SetFontString(label)
    button:SetPushedTextOffset(0, -1)
    local highlight = button:CreateTexture(nil, "HIGHLIGHT")
    highlight:SetAllPoints()
    highlight:SetColorTexture(1, 0.82, 0.48, 0.14)
    button.ring = button:CreateTexture(nil, "ARTWORK")
    button.ring:SetAtlas("common-dropdown-tickradial", true)
    button.ring:SetPoint("LEFT", 4, 0)
    button.dot = button:CreateTexture(nil, "OVERLAY")
    button.dot:SetAtlas("common-dropdown-icon-radialtick-yellow", true)
    button.dot:SetPoint("TOPLEFT", button.ring)
    button:SetScript("OnEnter", function(self)
        local item = self.item
        if not item or not (item.tooltip or label:IsTruncated()) then return end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        if item.tooltip then item.tooltip(GameTooltip) else GameTooltip:SetText(item.caption) end
        GameTooltip:Show()
    end)
    button:SetScript("OnLeave", UI.hideTooltip)
    button:SetScript("OnHide", UI.hideTooltip)
    -- A press can span a page change, a scroll or a different menu.
    button:SetScript("OnMouseDown", function(self) self.press = popup.revision end)
    button:SetScript("OnClick", function(self)
        local press, item = self.press, self.item
        self.press = nil
        if not item or (press and press ~= popup.revision) then return end
        -- Reader actions (including View radios) must validate their token
        -- before hiding the popup. Only dropdowns have a field to regenerate.
        if popup.closed then return item.action() end
        local dropdown = popup.owner
        popup:Hide()
        item.action()
        dropdown:GenerateMenu() -- Refresh the native closed field's selected text.
    end)
    return button
end

local function clearChoices(popup)
    for _, button in ipairs(popup.buttons) do
        UI.hideTooltip(button)
        button.item = nil
        button:Hide()
    end
end

local function showPage(popup, page)
    local items = popup.items
    local pages = math.ceil(#items / pageSize)
    if page < 1 or page > pages then return end
    popup.page, popup.revision = page, popup.revision + 1
    clearChoices(popup)
    popup.divider:Hide()
    local first = (page - 1) * pageSize
    local width, top = math.max(144, popup.owner:GetWidth() - 16), 8
    for i = 1, math.min(pageSize, #items - first) do
        if items.divider == first + i - 1 then
            popup.divider:SetPoint("TOPLEFT", 14, -top - 4)
            popup.divider:Show()
            top = top + 9
        end
        local item = items[first + i]
        local button = popup.buttons[i] or choiceButton(popup)
        popup.buttons[i], button.item = button, item
        local radio = item.checked ~= nil
        button.ring:SetShown(radio)
        button.dot:SetShown(item.checked == true)
        local left = radio and 26 or 10
        local label = button.label
        label:SetPoint("LEFT", left, 0)
        label:SetWidth(0)
        button:SetText(item.caption)
        local size = math.min(420, math.ceil(label:GetStringWidth()))
        width = math.max(width, left + size + 10)
        label:SetWidth(size)
        button:SetHeight(math.max(28, math.ceil(label:GetStringHeight()) + 10))
        button:SetPoint("TOPLEFT", 8, -top)
        top = top + button:GetHeight()
        button:Show()
    end
    for _, button in ipairs(popup.buttons) do button:SetWidth(width) end
    popup.divider:SetWidth(width - 12)
    popup.previous:SetShown(pages > 1)
    popup.next:SetShown(pages > 1)
    popup.counter:SetShown(pages > 1)
    if pages > 1 then
        popup.previous:SetEnabled(page > 1)
        popup.next:SetEnabled(page < pages)
        popup.counter:SetText(("%d / %d"):format(page, pages))
        top = top + 32
    end
    popup:SetSize(width + 16, top + 8)
end

function UI.hideGamepadMenu(parent)
    local popup = parent and parent.gazettePopup
    if popup then popup:Hide() end
end

local function createPopup(parent)
    local popup = CreateFrame("Frame", nil, parent, "TooltipBackdropTemplate")
    popup:Hide()
    popup:SetClampedToScreen(true)
    popup:EnableMouse(true)
    popup:EnableMouseWheel(true)
    popup.buttons, popup.revision = {}, 0
    popup.divider = popup:CreateTexture(nil, "ARTWORK")
    popup.divider:SetColorTexture(0.82, 0.64, 0.37, 0.45)
    popup.divider:SetHeight(1)
    popup.previous = CreateFrame("Button", nil, popup, "PagingControlsPrevPageButtonTemplate")
    popup.next = CreateFrame("Button", nil, popup, "PagingControlsNextPageButtonTemplate")
    popup.previous:SetPoint("BOTTOMLEFT", 8, 8)
    popup.next:SetPoint("BOTTOMRIGHT", -8, 8)
    popup.counter = popup:CreateFontString(nil, "ARTWORK", "GameFontNormal")
    popup.counter:SetPoint("BOTTOM", 0, 17)
    local function step(delta)
        if popup.items then showPage(popup, popup.page + delta) end
    end
    popup.previous:SetScript("OnClick", function() step(-1) end)
    popup.next:SetScript("OnClick", function() step(1) end)
    popup:SetScript("OnMouseWheel", function(_, delta) step(delta > 0 and -1 or 1) end)
    popup:SetScript("OnEvent", function(self, event)
        if event == transitionEvent
            or (not self:IsMouseOver() and not self.owner:IsMouseOver()) then self:Hide() end
    end)
    popup:SetScript("OnHide", function(self)
        self:UnregisterEvent("GLOBAL_MOUSE_DOWN")
        if transitionEvent then self:UnregisterEvent(transitionEvent) end
        local closed = self.closed
        self.items, self.owner, self.closed = nil, nil, nil
        clearChoices(self)
        if closed then closed() end
    end)
    parent:HookScript("OnHide", UI.hideGamepadMenu)
    parent.gazettePopup = popup
    return popup
end

function UI.openGamepadMenu(parent, owner, generate, closed)
    local popup = parent.gazettePopup or createPopup(parent)
    local dismiss = popup.owner == owner
    popup:Hide()
    if dismiss then return end
    UI.hideTooltip(owner)
    popup.owner, popup.closed = owner, closed
    popup.items, popup.page = collectChoices(owner, generate)
    showPage(popup, popup.page)
    popup:SetFrameLevel(owner:GetFrameLevel() + 10)
    popup:ClearAllPoints()
    local _, y = owner:GetCenter()
    local _, middle = parent:GetCenter()
    if y and middle and y < middle then
        popup:SetPoint("BOTTOMRIGHT", owner, "TOPRIGHT", 0, 2)
    else
        popup:SetPoint("TOPRIGHT", owner, "BOTTOMRIGHT", 0, -2)
    end
    popup:RegisterEvent("GLOBAL_MOUSE_DOWN")
    if transitionEvent then popup:RegisterEvent(transitionEvent) end
    popup:Show()
    return popup
end

function UI.dropdown(parent, width, defaultText, generate, scrollHeight)
    local menu = CreateFrame("DropdownButton", nil, parent, "WowStyle1DropdownTemplate")
    menu:SetWidth(width)
    if defaultText then menu:SetDefaultText(defaultText) end
    menu:SetupMenu(function(owner, root)
        generate(owner, root)
        if scrollHeight then root:SetScrollMode(scrollHeight) end
    end)
    if forever then
        -- The intrinsic mouse-down calls OpenMenu before OnClick. Route only
        -- this Gazette instance, keeping Blizzard's template and label.
        local nativeOpen = menu.OpenMenu
        function menu:OpenMenu(...)
            if not UI.useGamepadMenu() then
                UI.hideGamepadMenu(parent)
                return nativeOpen(self, ...)
            end
            if self:IsEnabled() == false then return end
            UI.openGamepadMenu(parent, self, generate)
        end
        menu:HookScript("OnHide", function(self)
            if parent.gazettePopup and parent.gazettePopup.owner == self then UI.hideGamepadMenu(parent) end
        end)
    end
    return menu
end
