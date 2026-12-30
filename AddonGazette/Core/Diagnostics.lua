-- Read-only support output. Never call provider code or change the current view.
local addonName, NS = ...
local L = NS.L
local hints = {
    invalid_logo="Supply a relative BLP or TGA path or a numeric file ID.",
    missing_current="Include the installed release exactly once.",
    version_mismatch="Match currentVersion exactly.",
    invalid_text="Use a nonempty string without control characters.",
    expected_dense_array="Use a dense list starting at 1.",
    invalid_id="Use unique positive integer IDs.",
    duplicate_id="Use unique positive integer IDs.",
    invalid_locale="Use a locale like deDE or enUS.",
}

local function output(line)
    print("|cffffd100Addon Gazette|r · " .. NS.SafeText(line))
end

-- Only keep the last restriction attributed to Gazette in this UI session.
-- Leave Blizzard's warning alone and report it on explicit request.
local restriction
function NS.ClearDiagnostics()
    restriction = nil
end

if WOW_PROJECT_CAMELOT and WOW_PROJECT_ID == WOW_PROJECT_CAMELOT then
    local listener = CreateFrame("Frame")
    listener:RegisterEvent("ADDON_ACTION_BLOCKED")
    listener:RegisterEvent("ADDON_ACTION_FORBIDDEN")
    listener:SetScript("OnEvent", function(_, event, source, action)
        if source ~= addonName or type(action) ~= "string" then return end
        local mode = NS.UI.useGamepadMenu() and "gamepad" or "mouse/keyboard"
        local view = NS.IsOpen() and NS.UI.state.view or "closed"
        restriction = table.concat({event, action:sub(1, 160), mode, view}, "  ·  ")
    end)
end

local function describe(issue)
    local parts = {issue.path, issue.code}
    if issue.allowed then parts[#parts+1] = L("Expected %s", table.concat(issue.allowed, ", ")) end
    if issue.limit then parts[#parts+1] = L("Limit %d", issue.limit) end
    if issue.actual then parts[#parts+1] = tostring(issue.actual) end
    if hints[issue.code] then parts[#parts+1] = L(hints[issue.code]) end
    output(table.concat(parts, "  ·  "))
end

function NS.CheckProvider(name)
    if name == "" then return output(L("Usage: /gazette check MyAddon")) end
    if not NS.Provider.validName(name) then return output(L("Use the exact addon folder name.")) end
    local status = AddonGazette.GetStatus(name)
    output(name .. "  ·  API v" .. AddonGazette.apiVersion .. "." .. AddonGazette.apiMinorVersion .. "  ·  " .. status.state)
    if name == addonName and restriction then output(restriction) end
    if status.current or status.highest then
        output(L("Installed ID %s  ·  Highest ID %s", tostring(status.current or "-"), tostring(status.highest or "-")))
    end
    if status.currentVersion then
        output(L("Reported %s  ·  Archived %s", status.currentVersion, status.archivedVersion or "-"))
    end
    if status.currentLocale or status.archivedLocale then
        output(L("Profile language %s  ·  Archived language %s", status.currentLocale or "-", status.archivedLocale or "-"))
    end
    if status.refreshedCount > 0 then output(L("Translations refreshed: %d", status.refreshedCount)) end
    if status.lastAction then output(status.lastAction .. "  ·  " .. L("%d imported", status.importedCount)) end
    if status.warning then output(status.warning .. "  ·  " .. L("Assign a new ID to publish changed notes.")) end
    if status.lastError then output(status.lastError) end
    if status.lastIssue then describe(status.lastIssue) end
    local queue = AddonGazette.GetQueueStatus()
    if queue.overflow then output(L("Registration queue exceeded 256 entries.")) end
    if queue.failed > 0 then output(L("Failed queue entries: %d", queue.failed)) end
    if status.state == "archived" or status.state == "unknown" then
        if NS.CanListAddOns() then
            for i = 1, C_AddOns.GetNumAddOns() do
                if C_AddOns.GetAddOnInfo(i) == name and C_AddOns.GetAddOnMetadata(i, "X-AddonGazette") == "1" then
                    return output("X-AddonGazette  ·  " .. L("TOC marker only. Load the addon to import notes."))
                end
            end
        end
        output(L("No registration this session. Check the folder name and TOC."))
    end
end
