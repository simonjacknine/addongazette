-- Minimap launcher and Settings canvas. Both use account-wide preferences
-- initialized by Startup.lua.
local _, NS = ...
local ICON = 133741
local de = GetLocale() == "deDE"

local function tr(english, german)
    return de and german or english
end

local function positionButton(button)
    local angle = NS.DB.minimapAngle
    if type(angle) ~= "number" or angle < 0 or angle >= 360 then angle = 215 end
    local radians = math.rad(angle)
    button:ClearAllPoints()
    button:SetPoint("CENTER", Minimap, "CENTER",
        math.cos(radians) * (Minimap:GetWidth() / 2 + 3),
        math.sin(radians) * (Minimap:GetHeight() / 2 + 3))
end

local function createMinimapButton(openSettings)
    local button = CreateFrame("Button", "AddonGazetteMinimapButton", Minimap, "MiniMapButtonTemplate")
    button:SetSize(34, 34)
    button:SetFrameLevel(Minimap:GetFrameLevel() + 8)
    button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    button:RegisterForDrag("LeftButton")

    -- MiniMapButtonTemplate uses the named Icon region for its pressed offset.
    local icon = button:CreateTexture("AddonGazetteMinimapButtonIcon", "ARTWORK")
    icon:SetTexture(ICON)
    icon:SetSize(24, 24)
    icon:SetPoint("CENTER", button, "CENTER")
    local mask = button:CreateMaskTexture()
    mask:SetTexture("Interface/CharacterFrame/TempPortraitAlphaMask", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
    mask:SetAllPoints(icon)
    icon:AddMaskTexture(mask)

    local border = button:CreateTexture(nil, "OVERLAY")
    border:SetAtlas("ui-hud-minimap-frame-cycle-c60")
    border:SetAllPoints()
    local hover = button:CreateTexture(nil, "HIGHLIGHT")
    hover:SetAtlas("ui-hud-minimap-frame-cycle-c60")
    hover:SetAllPoints()
    hover:SetBlendMode("ADD")
    hover:SetAlpha(0.4)

    button:SetScript("OnClick", function(_, mouseButton)
        if mouseButton == "RightButton" then openSettings() else NS.ToggleLive() end
    end)
    button:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_LEFT")
        GameTooltip:SetText("Addon Gazette")
        GameTooltip:AddLine(tr("Left-click to open Gazette", "Linksklick öffnet Gazette"), 1, 1, 1)
        GameTooltip:AddLine(tr("Right-click for options", "Rechtsklick öffnet die Optionen"), 1, 1, 1)
        GameTooltip:Show()
    end)
    button:SetScript("OnLeave", function() GameTooltip:Hide() end)
    button:SetScript("OnDragStart", function(self)
        GameTooltip:Hide()
        self:SetScript("OnUpdate", function()
            local cx, cy = Minimap:GetCenter()
            if not cx or not cy then return end
            local scale = Minimap:GetEffectiveScale()
            local x, y = GetCursorPosition()
            NS.DB.minimapAngle = math.deg(math.atan2(y / scale - cy, x / scale - cx)) % 360
            positionButton(button)
        end)
    end)
    local function stopDrag(self) self:SetScript("OnUpdate", nil) end
    button:SetScript("OnDragStop", stopDrag)
    button:HookScript("OnHide", stopDrag)
    Minimap:HookScript("OnSizeChanged", function() positionButton(button) end)

    positionButton(button)
    button:SetShown(not NS.DB.hideMinimap)
    return button
end

local function createCheckbox(panel, text, x, y, onClick)
    local check = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
    check:SetPoint("TOPLEFT", x, y)
    check:SetScript("OnClick", onClick)
    local label = check:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    label:SetPoint("LEFT", check, "RIGHT", 3, 0)
    label:SetText(text)
    return check
end

function NS.SetupLauncher()
    local category, button
    if Settings and Settings.RegisterCanvasLayoutCategory then
        local panel = CreateFrame("Frame")
        local icon = panel:CreateTexture(nil, "ARTWORK")
        icon:SetSize(24, 24)
        icon:SetPoint("TOPLEFT", 16, -16)
        icon:SetTexture(ICON)
        local title = panel:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
        title:SetPoint("LEFT", icon, "RIGHT", 8, 0)
        title:SetText("Addon Gazette")

        panel.minimapToggle = createCheckbox(panel, tr("Show minimap icon", "Minimap-Symbol anzeigen"), 12, -53,
            function(self)
                NS.DB.hideMinimap = not self:GetChecked() or nil
                if button then button:SetShown(not NS.DB.hideMinimap) end
            end)
        local auto = createCheckbox(panel, tr("Open unread news at login", "Ungelesene Meldungen beim Login öffnen"), 12, -87,
            function(self) NS.DB.autoOpen = self:GetChecked() and true or nil end)
        panel:SetScript("OnShow", function()
            panel.minimapToggle:SetChecked(not NS.DB.hideMinimap)
            auto:SetChecked(NS.DB.autoOpen == true)
        end)
        category = Settings.RegisterCanvasLayoutCategory(panel, "Addon Gazette")
        Settings.RegisterAddOnCategory(category)
    end

    if Minimap then
        button = createMinimapButton(function()
            if category then Settings.OpenToCategory(category:GetID()) end
        end)
    end
end