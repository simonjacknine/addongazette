local _, NS = ...
local UI, text = NS.UI, NS.SettingsText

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

local function describe(button, entry, number, detail)
    local title = number and entry.label:format(number) or entry.label
    button:SetText(title)
    UI.setHelp(button, title, entry.tip, detail)
end

local function animationChoice(root, mode)
    local entry = text[mode]
    local radio = root:CreateRadio(entry.label, function()
        return not NS.DB.firstOpeningPending and NS.DB.openingAnimation == mode
    end, function()
        NS.SetOption("openingAnimation", mode)
        if mode == "never" and UI.window and UI.window.stopOpening then UI.window.stopOpening() end
    end)
    radio:SetTooltip(function(tooltip) UI.fillHelp(tooltip, entry.label, entry.tip) end)
end

function NS.SetupSettings()
    if not Settings or not Settings.RegisterCanvasLayoutCategory or not Settings.RegisterAddOnCategory then return end
    local panel = CreateFrame("Frame")
    local checks = {}
    local function heading(label, top, left)
        local title = panel:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
        title:SetPoint("TOPLEFT", left or 16, -top)
        title:SetText(label)
    end
    local function toggle(key, left, top, inverse)
        local entry = text[key]
        local check = UI.check(panel, entry.label, function(value)
            if inverse then value = not value end
            NS.SetOption(key, value)
        end, key == "autoClean" and 504 or 238)
        check:SetPoint("TOPLEFT", left, -top)
        UI.setHelp(check, entry.label, entry.tip)
        checks[key] = {button=check, inverse=inverse == true}
        return check
    end
    local function option(key, width, left)
        local button = UI.button(panel, width, function() NS.CycleOption(key) end)
        button:SetPoint("TOPLEFT", left, -246)
        return button
    end
    local gazette = NS.Status("AddonGazette")
    local version = gazette and gazette.version
    heading(version and "Addon Gazette  ·  " .. NS.SafeText(version) or "Addon Gazette", 16)
    panel.minimapToggle = toggle("hideMinimap", 12, 44, true)
    toggle("hideCount", 12, 77, true)
    toggle("hideGlow", 12, 110, true)
    toggle("chat", 12, 143)
    toggle("sound", 12, 176)
    toggle("forgetPosition", 12, 209, true)
    toggle("autoOpen", 290, 44)
    heading(text.newsLayout.label, 82, 298)
    local layout = UI.dropdown(panel, 260, nil, function(_, root)
        UI.newsLayoutChoice(root, "automatic")
        UI.newsLayoutChoice(root, "latest")
        UI.newsLayoutChoice(root, "collapsed")
        UI.newsLayoutChoice(root, "all")
    end)
    panel.newsLayout = layout
    layout:SetPoint("TOPLEFT", 296, -104)
    UI.setHelp(layout, text.newsLayout.label, text.newsLayout.tip)
    heading(text.openingAnimation.label, 148, 298)
    local animation = UI.dropdown(panel, 260, text.firstOpening, function(_, root)
        animationChoice(root, "never")
        animationChoice(root, "login")
        animationChoice(root, "always")
    end)
    panel.openingAnimation = animation
    animation:SetPoint("TOPLEFT", 296, -170)
    UI.setHelp(animation, text.openingAnimation.label, text.openingAnimation.tip)
    local center = UI.button(panel, 220, NS.CenterWindow)
    describe(center, text.center)
    center:SetPoint("TOPLEFT", 336, -12)
    local font = option("fontSize", 130, 16)
    local scale = option("scale", 148, 153)
    local page = option("pageSize", 248, 308)

    heading(text.archive, 290)
    local autoClean = toggle("autoClean", 12, 316)
    autoClean:SetMotionScriptsWhileDisabled(true)
    local info = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    info:SetWidth(510)
    info:SetPoint("TOPLEFT", 18, -358)
    info:SetJustifyH("LEFT")
    local message = panel:CreateFontString(nil, "ARTWORK", "GameFontNormal")
    panel.cleanupMessage = message
    message:SetPoint("TOPLEFT", info, "BOTTOMLEFT", 0, -50)
    message:SetWidth(510)
    message:SetJustifyH("LEFT")
    message:SetMaxLines(3)
    message:SetNonSpaceWrap(true)

    local pending, erasing
    local function reset()
        pending, panel.preview, erasing = nil, nil, nil
        panel.cancel:Hide()
        panel.confirmErase:Hide()
        panel.clean:Show()
        panel.erase:Show()
        info:SetText(text.retention)
        local demo = NS.IsDemo()
        local detail = demo and text.retention .. "\n" .. text.demo or text.retention
        UI.setHelp(autoClean, text.autoClean.label, text.autoClean.tip, detail)
        describe(panel.clean, text.clean, nil, detail)
        panel.clean:SetEnabled(not demo)
        describe(panel.erase, text.erase, nil, demo and text.demo or text.confirmErase.tip)
        panel.erase:SetEnabled(not demo)
        autoClean:SetEnabled(not demo)
        message:SetText(demo and text.demo or NS.importsPaused and text.erased or "")
    end
    panel.clean = UI.button(panel, 288, function()
        if NS.IsDemo() then return reset() end
        local count, plan = NS.Prune(20, not pending, pending)
        if count == 0 then
            reset()
            message:SetText(text.empty)
        elseif not plan then
            reset()
            message:SetText(text.removed:format(count))
        else
            local warning = pending and text.changed or text.warning
            message:SetText(warning .. "\n" .. cleanupSummary(plan))
            pending, panel.preview = plan, count
            describe(panel.clean, text.confirm, count, text.retention)
            panel.erase:Hide()
            panel.cancel:Show()
        end
    end)
    panel.clean:SetMotionScriptsWhileDisabled(true)
    panel.clean:SetPoint("TOPLEFT", info, "BOTTOMLEFT", 0, -15)
    panel.cancel = UI.button(panel, 212, reset)
    describe(panel.cancel, text.cancel)
    panel.cancel:SetPoint("LEFT", panel.clean, "RIGHT", 8, 0)

    -- Replace the erase button with Cancel. A double click at the original
    -- position must never confirm deletion of the entire account archive.
    local function combatCancel()
        reset()
        message:SetText(text.eraseCombat)
    end
    panel.erase = UI.button(panel, 212, function()
        if pending or NS.IsDemo() then return end
        if InCombatLockdown() then return combatCancel() end
        erasing = true
        autoClean:SetEnabled(false)
        info:SetText(text.erase.tip)
        panel.clean:Hide()
        panel.erase:Hide()
        panel.confirmErase:Show()
        panel.cancel:Show()
        message:SetText(text.confirmErase.tip)
    end)
    panel.erase:SetMotionScriptsWhileDisabled(true)
    panel.erase:SetPoint("LEFT", panel.clean, "RIGHT", 8, 0)
    panel.confirmErase = UI.button(panel, 288, function()
        if not erasing then return end
        if InCombatLockdown() then return combatCancel() end
        if not NS.EraseAccount() then return reset() end
        NS.ClearAlerts()
        NS.ClearDiagnostics()
        NS.ResetLauncher()
        NS.CenterWindow()
        NS.RefreshSettings()
        if UI.window then
            if UI.window.stopOpening then UI.window.stopOpening() end
            UI.reset()
            UI.navigate("news")
        end
    end)
    describe(panel.confirmErase, text.confirmErase)
    panel.confirmErase:SetPoint("TOPLEFT", panel.clean)
    panel:RegisterEvent("PLAYER_REGEN_DISABLED")
    panel:SetScript("OnEvent", function()
        if erasing then combatCancel() end
    end)
    reset()

    function NS.RefreshSettings()
        UI.hideGamepadMenu(panel)
        for key, entry in pairs(checks) do entry.button:SetChecked((NS.DB[key] == true) ~= entry.inverse) end
        describe(font, text.fontSize, NS.DB.fontSize)
        describe(scale, text.scale, math.floor(NS.DB.scale * 100 + 0.5))
        describe(page, text.pageSize, NS.DB.pageSize)
        layout:GenerateMenu()
        animation:GenerateMenu()
        reset()
    end
    panel:SetScript("OnShow", NS.RefreshSettings)
    panel:SetScript("OnHide", reset)
    local category = Settings.RegisterCanvasLayoutCategory(panel, "Addon Gazette")
    Settings.RegisterAddOnCategory(category)
    return category
end
