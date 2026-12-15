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
    tab:SetScript("OnLeave", function() GameTooltip:Hide() end)
    tab:SetScript("OnHide", function(self)
        if GameTooltip:IsOwned(self) then GameTooltip:Hide() end
    end)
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

function UI.categoryTab(parent, icon, label, height)
    if UI.sharedCatalog then return sharedCategoryTab(parent, icon, label, height) end
    local template = "TabSystemTopButtonTemplate"
    if not parent.simpleCategoryTabs and UI.hasTemplate(template) then
        local tab = CreateFrame("Button", nil, parent, template)
        if tab.Icon and tab.IconMask and tab.SetSquareMode and tab.HandleRotation
            and tab.SetTooltipText and tab.SetTabSelected then
            tab:SetSize(44, height)
            tab:HandleRotation()
            tab.Icon:SetTexture(icon)
            tab.Icon:Show()
            tab.IconMask:Show()
            tab:SetSquareMode(true)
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
