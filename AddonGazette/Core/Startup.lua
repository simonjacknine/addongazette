-- Batch registrations during startup. Login and late imports share the
-- same combat-safe alert path, independent of the visible demo archive.
local addonName, NS = ...
local frame = CreateFrame("Frame")
local loggedIn, autoOpened, refreshPending
local pending = {}

local function announce()
    if not loggedIn or not next(pending) or InCombatLockdown() then return end
    local updates, addons = 0, 0
    for name, original in pairs(pending) do
        local count = 0
        for id in pairs(NS.AlertIds(name) or {}) do
            if original[id] then count = count + 1 end
        end
        if count > 0 then
            updates = updates + count
            addons = addons + 1
        end
    end
    pending = {}
    if updates == 0 then return end
    if NS.DB.chat then print("|cffffd100Addon Gazette|r · " .. NS.NewsCaption(updates, addons)) end
    if NS.DB.sound then PlaySound(SOUNDKIT.MAP_PING) end
    if NS.DB.autoOpen and not autoOpened and not NS.IsDemo() then
        autoOpened = true
        if not NS.IsOpen or not NS.IsOpen() then NS.Open("news") end
    end
end

function NS.OnArchiveChanged(registeredName)
    -- Only the first successful registration queues an alert. Snapshot before
    -- coalescing UI refreshes so several imports in a frame all survive.
    if registeredName then pending[registeredName] = NS.AlertIds(registeredName) end
    if refreshPending then return end
    refreshPending = true
    C_Timer.After(0, function()
        refreshPending = false
        NS.Refresh()
        NS.UpdateLauncher()
        announce()
    end)
end

function NS.ToggleLive()
    if NS.IsDemo() then
        NS.ShowDemo(false)
        NS.Open("catalog")
    else
        NS.Toggle()
    end
end

frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_REGEN_ENABLED")
frame:RegisterEvent("DISPLAY_SIZE_CHANGED")
frame:RegisterEvent("UI_SCALE_CHANGED")
frame:SetScript("OnEvent", function(self, event, loaded)
    if event == "ADDON_LOADED" and loaded == addonName then
        self:UnregisterEvent("ADDON_LOADED")
        if type(AddonGazetteDB) ~= "table" then AddonGazetteDB = {} end
        NS.StartArchive(AddonGazetteDB)
        NS.RegisterGazette()
        NS.SetupLauncher()
        if IsLoggedIn() then
            loggedIn = true
            NS.OnArchiveChanged()
        end
        SLASH_ADDONGAZETTE1 = "/gazette"
        SlashCmdList.ADDONGAZETTE = function(message)
            local cmd, arg = message:match("^%s*(%S*)%s*(.-)%s*$")
            if cmd:lower() == "check" then
                NS.CheckProvider(arg)
            elseif cmd:lower() == "demo" and arg == "" then
                NS.ShowDemo(true)
                NS.Open("catalog")
            else
                NS.ToggleLive()
            end
        end
    elseif event == "PLAYER_LOGIN" then
        loggedIn = true
        NS.OnArchiveChanged()
    elseif event == "PLAYER_REGEN_ENABLED" then
        announce()
    elseif event == "DISPLAY_SIZE_CHANGED" or event == "UI_SCALE_CHANGED" then
        NS.Refresh()
    end
end)
