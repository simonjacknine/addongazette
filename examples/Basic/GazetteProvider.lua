-- Edit this list only. Keep old IDs stable. Give each update a higher ID.
-- The highest ID is the installed release. Do not include future drafts.
local releases = {
    { id = 1, version = "1.0.0", lines = { "Added saved quest filters." } },
}

-- Addon Gazette API v1. The host addon also works without Gazette.
local addonName = ...
local api = _G.AddonGazette
if api == nil and C_AddOns and C_AddOns.DoesAddOnExist then
    if not C_AddOns.DoesAddOnExist("AddonGazette") then return end
    if C_AddOns.GetAddOnEnableState and C_AddOns.GetAddOnEnableState("AddonGazette") == 0 then return end
end

local installed
for _, release in ipairs(releases) do
    if type(release) ~= "table" or type(release.id) ~= "number" then
        installed = nil
        break
    end
    if not installed or release.id > installed.id then installed = release end
end

local provider = {
    schemaVersion = 1,
    currentReleaseId = installed and installed.id,
    currentVersion = installed and installed.version,
    getReleases = function(after)
        local result = {}
        for _, release in ipairs(releases) do
            if after == nil or release.id > after then
                result[#result + 1] = release
            end
        end
        return result
    end,
}

if type(api) == "table" and api.apiVersion == 1 and type(api.Register) == "function" then
    return api.Register(addonName, provider)
elseif api == nil then
    local queue = _G.AddonGazettePendingV1
    if queue == nil then
        queue = {}
        _G.AddonGazettePendingV1 = queue
    end
    if type(queue) == "table" then queue[#queue + 1] = {addonName, provider} end
end
