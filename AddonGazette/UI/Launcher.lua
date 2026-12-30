-- Minimap launcher and Settings canvas. Both use account-wide preferences
-- initialized by Startup.lua.
local _, NS = ...
local UI, L = NS.UI, NS.L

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
    local template = "MiniMapButtonTemplate"
    local button = CreateFrame("Button", "AddonGazetteMinimapButton", Minimap,
        UI.hasTemplate(template) and template or nil)
    button:SetSize(34, 34)
    button:SetFrameLevel(Minimap:GetFrameLevel() + 8)
    button:RegisterForClicks("LeftButtonUp", "RightButtonUp", "MiddleButtonUp")
    button:RegisterForDrag("LeftButton")

    -- MiniMapButtonTemplate uses the named Icon region for its pressed offset.
    local icon = button:CreateTexture("AddonGazetteMinimapButtonIcon", "ARTWORK")
    icon:SetTexture(NS.UI.media .. "AddonGazette-Minimap.tga")
    icon:SetSize(24, 24)
    icon:SetPoint("CENTER", button, "CENTER")
    local mask = button:CreateMaskTexture()
    mask:SetTexture("Interface/CharacterFrame/TempPortraitAlphaMask", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
    mask:SetAllPoints(icon)
    icon:AddMaskTexture(mask)

    local border = button:CreateTexture(nil, "OVERLAY")
    local atlas = "ui-hud-minimap-frame-cycle-c60"
    if UI.hasAtlas(atlas) then
        border:SetAtlas(atlas)
        border:SetAllPoints()
    else
        border:SetTexture("Interface/Minimap/MiniMap-TrackingBorder")
        border:SetSize(54, 54)
        border:SetPoint("TOPLEFT", 0, 0)
    end
    local function glow(layer)
        local texture = button:CreateTexture(nil, layer)
        texture:SetTexture("Interface/Buttons/UI-ActionButton-Border")
        texture:SetBlendMode("ADD")
        texture:SetVertexColor(1, 0.72, 0.10)
        texture:SetSize(56,56)
        texture:SetPoint("CENTER")
        return texture
    end
    glow("HIGHLIGHT")
    button.glow = glow("OVERLAY")
    button.glow:SetAlpha(0.55)
    button.badge = button:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    button.badge:SetPoint("BOTTOMRIGHT", 2, -2)
    button.badge:SetShadowColor(0,0,0,1)
    button.badge:SetShadowOffset(1,-1)
    button:SetScript("OnClick", function(_, mouseButton)
        if mouseButton == "RightButton" then openSettings()
        elseif mouseButton == "MiddleButton" then
            if NS.IsDemo() then NS.ShowDemo(false) end
            NS.Open("catalog")
        else NS.ToggleLive() end
    end)
    button:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_LEFT")
        GameTooltip:SetText("Addon Gazette")
        local posts, count = NS.News(true)
        GameTooltip:AddLine(L("%d unread",count), 1, 0.82, 0)
        for i, post in ipairs(posts) do
            if i > 8 then GameTooltip:AddLine("…"); break end
            GameTooltip:AddDoubleLine(NS.SafeText(NS.Title(post.name, true)), tostring(#post.releases), 1,1,1, 1,0.82,0)
        end
        for _, line in ipairs({"Left-click to open Gazette", "Right-click for options",
            "Middle-click for the catalog", "Drag to move"}) do
            GameTooltip:AddLine(L(line), 1, 1, 1)
        end
        GameTooltip:Show()
    end)
    button:SetScript("OnLeave", UI.hideTooltip)
    button:SetScript("OnDragStart", function(self)
        UI.hideTooltip(self)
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

local launcher
function NS.ResetLauncher()
    if not launcher then return end
    launcher:SetScript("OnUpdate", nil)
    positionButton(launcher)
    NS.UpdateLauncher()
end

function NS.UpdateLauncher()
    if not launcher then return end
    local count = NS.NewsCount(true)
    launcher:SetShown(not NS.DB.hideMinimap)
    launcher.glow:SetShown(count > 0 and not NS.DB.hideGlow)
    launcher.badge:SetShown(count > 0 and not NS.DB.hideCount)
    launcher.badge:SetText(count > 99 and "99+" or tostring(count))
end

function NS.SetupLauncher()
    local category = NS.SetupSettings()
    if Minimap then
        launcher = createMinimapButton(function()
            if not (category and category.GetID and Settings and Settings.OpenToCategory) then return end
            if InCombatLockdown() then
                print("|cffffd100Addon Gazette|r · " .. L("Right-click again after combat to open options."))
                return
            end
            Settings.OpenToCategory(category:GetID())
        end)
        NS.UpdateLauncher()
    end
end
