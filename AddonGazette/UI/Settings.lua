local _, NS = ...
local UI, L = NS.UI, NS.L

local function cleanupSummary(plan)
    local names, entries = {}, {}
    for name in pairs(plan.byAddon) do names[#names + 1] = name end
    table.sort(names)
    for i = 1, math.min(3, #names) do
        local name = names[i]
        entries[i] = ("%s (%d)"):format(name, plan.byAddon[name])
    end
    if #names > 3 then entries[4] = "+" .. (#names - 3) end
    return table.concat(entries, ", ")
end

function NS.SetupSettings()
    if not Settings or not Settings.RegisterCanvasLayoutCategory then return end
    local panel = CreateFrame("Frame")
    local checks = {}
    local function heading(label, top)
        local title = panel:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
        title:SetPoint("TOPLEFT", 16, -top)
        title:SetText(label)
    end
    local function toggle(key, label, left, top, inverse)
        local check = UI.check(panel, L(label), function(value)
            if inverse then value = not value end
            NS.SetOption(key, value)
        end)
        check:SetPoint("TOPLEFT", left, -top)
        checks[key] = {button=check, inverse=inverse == true}
        return check
    end
    local function option(key, width, left)
        local button = UI.button(panel, width, function() NS.CycleOption(key) end)
        button:SetPoint("TOPLEFT", left, -224)
        return button
    end
    heading("Addon Gazette  ·  1.0.0", 16)
    panel.minimapToggle = toggle("hideMinimap", "Show minimap icon", 12, 44, true)
    toggle("hideCount", "Show unread count", 12, 77, true)
    toggle("hideGlow", "Glow for unread news", 12, 110, true)
    toggle("chat", "Chat notification", 12, 143)
    toggle("sound", "Notification sound", 12, 176)
    toggle("autoOpen", "Open unread news at login", 290, 44)
    toggle("latestOnly", "Latest unread version per addon", 290, 77)
    toggle("collapse", "Collapse notes in Daily News", 290, 110)
    toggle("forgetPosition", "Remember window position", 290, 143, true)
    local center = UI.button(panel, 185, NS.CenterWindow, L("Center window"))
    center:SetPoint("TOPLEFT", 298, -181)
    local font = option("fontSize", 130, 16)
    local scale = option("scale", 148, 153)
    local page = option("pageSize", 222, 308)

    heading(L("Archive"), 280)
    local autoClean = toggle("autoClean", "Keep 20 recent versions per addon on registration", 12, 306)
    local info = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    info:SetWidth(510)
    info:SetPoint("TOPLEFT", 18, -348)
    info:SetJustifyH("LEFT")
    info:SetText(L("Cleanup keeps the installed version, the 20 newest versions, unread notes and any notes covered by Undo."))
    local message = panel:CreateFontString(nil, "ARTWORK", "GameFontNormal")
    panel.cleanupMessage = message
    message:SetPoint("TOPLEFT", info, "BOTTOMLEFT", 0, -50)
    message:SetWidth(510)
    message:SetJustifyH("LEFT")
    message:SetMaxLines(3)
    message:SetNonSpaceWrap(true)

    local pending
    local function reset()
        pending, panel.preview = nil, nil
        panel.clean:SetText(L("Clean up archive"))
        panel.cancel:Hide()
        local demo = NS.IsDemo()
        panel.clean:SetEnabled(not demo)
        autoClean:SetEnabled(not demo)
        message:SetText(demo and L("Exit the demo to manage account cleanup.") or "")
    end
    panel.clean = UI.button(panel, 248, function()
        if NS.IsDemo() then return reset() end
        local count, plan = NS.Prune(20, not pending, pending)
        if count == 0 then
            reset()
            message:SetText(L("Nothing to remove."))
        elseif not plan then
            reset()
            message:SetText(L("Removed: %d", count))
        else
            local warning = pending and L("The selection changed. Check the affected addons again.")
                or L("This permanently removes read notes from your account.")
            message:SetText(warning .. "\n" .. cleanupSummary(plan))
            pending, panel.preview = plan, count
            panel.clean:SetText(L("Permanently remove %d?", count))
            panel.cancel:Show()
        end
    end)
    panel.clean:SetPoint("TOPLEFT", info, "BOTTOMLEFT", 0, -15)
    panel.cancel = UI.button(panel, 125, reset, L("Cancel"))
    panel.cancel:SetPoint("LEFT", panel.clean, "RIGHT", 8, 0)
    function NS.RefreshSettings()
        for key, entry in pairs(checks) do entry.button:SetChecked((NS.DB[key] == true) ~= entry.inverse) end
        font:SetText(L("Font: %d", NS.DB.fontSize))
        scale:SetText(L("Window: %d%%", math.floor(NS.DB.scale * 100 + 0.5)))
        page:SetText(L("Releases per page: %d", NS.DB.pageSize))
        reset()
    end
    panel:SetScript("OnShow", NS.RefreshSettings)
    panel:SetScript("OnHide", reset)
    local category = Settings.RegisterCanvasLayoutCategory(panel, "Addon Gazette")
    Settings.RegisterAddOnCategory(category)
    return category
end
