-- XML templates are gated by Blizzard's per-client load lists. Even when
-- a template exists, its regions and mixin methods can differ.
local _, NS = ...
local UI = NS.UI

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
    return tab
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

function UI.categoryTab(parent, icon, label, height)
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
        -- Mists loads the text-only template. Probe it just once per window.
        tab:Hide()
        parent.simpleCategoryTabs = true
    end
    local tab = iconTab(parent, icon, label, 28)
    tab:SetSize(44, height)
    return tab
end
