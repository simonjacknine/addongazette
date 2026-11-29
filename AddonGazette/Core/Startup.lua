-- Startup owns the UI event lifecycle and connects the live archive to
-- slash commands, the launcher and deferred window refreshes.
local addonName, NS = ...
local frame = CreateFrame("Frame")
local loggedIn, autoOpened, refreshPending

local function tryAutoOpen()
    if NS.IsDemo() or not loggedIn or autoOpened or not NS.DB.autoOpen or InCombatLockdown() then return end
    if #NS.News() == 0 then return end
    autoOpened = true
    if not NS.IsOpen or not NS.IsOpen() then NS.Open("news") end
end

function NS.OnArchiveChanged()
    if refreshPending then return end
    refreshPending = true
    C_Timer.After(0, function()
        refreshPending = false
        NS.Refresh()
        tryAutoOpen()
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
frame:SetScript("OnEvent", function(self, event, loaded)
    if event == "ADDON_LOADED" and loaded == addonName then
        self:UnregisterEvent("ADDON_LOADED")
        if type(AddonGazetteDB) ~= "table" then AddonGazetteDB = {} end
        NS.DB = AddonGazetteDB
        NS.StartArchive(NS.DB)
        NS.SetupLauncher()
        if IsLoggedIn() then
            loggedIn = true
            NS.OnArchiveChanged()
        end
        SLASH_ADDONGAZETTE1 = "/gazette"
        SlashCmdList.ADDONGAZETTE = function(message)
            if message:match("^%s*(.-)%s*$"):lower() == "demo" then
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
        tryAutoOpen()
    end
end)