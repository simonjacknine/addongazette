-- Upgrade legacy account data in place. A damaged entry must not make
-- unrelated providers, subscriptions or archived releases inaccessible.
local _, NS = ...

local function ensureTable(parent, key)
    if type(parent[key]) ~= "table" then parent[key] = {} end
    return parent[key]
end

local function repairArchive(name, entry, validRelease)
    if type(entry) ~= "table" then return false end
    local releases = ensureTable(entry, "releases")
    local unread = ensureTable(entry, "unread")
    -- The local API preview used the future 1.2.0 ID for notes published
    -- as 1.1.1. Preserve their read state before rebuilding the archive anchor.
    local preview = releases[1002000]
    if name == "AddonGazette" and type(preview) == "table" and preview.version == "1.2.0"
        and preview.date == "2026-12-14" and validRelease(name, 1002000, preview)
        and (preview.headline == "Find the changes you need" or preview.headline == "Änderungen gezielter finden") then
        if not validRelease(name, 1001001, releases[1001001]) then
            preview.id, preview.version = 1001001, "1.1.1"
            releases[1001001], unread[1001001] = preview, unread[1002000]
        end
        releases[1002000], unread[1002000] = nil, nil
    end
    local highest
    for id, release in pairs(releases) do
        if validRelease(name, id, release) then
            if not highest or id > highest then highest = id end
        else
            releases[id] = nil
        end
    end
    for id, value in pairs(unread) do
        if not releases[id] or releases[id].yanked or value ~= true then unread[id] = nil end
    end
    entry.highest = highest
    return highest ~= nil
end

function NS.PrepareDatabase(db, validName, validRelease, validProfile)
    -- Only a fresh account archive gets the introduction. Keep it pending
    -- across logouts until the player actually opens the window.
    if not next(db) then db.firstOpeningPending = true end
    for name, entry in pairs(ensureTable(db, "addons")) do
        if not validName(name) or not repairArchive(name, entry, validRelease) then db.addons[name] = nil end
    end
    for name, profile in pairs(ensureTable(db, "profiles")) do
        if not validName(name) or not validProfile(name, profile) then db.profiles[name] = nil end
    end
    for _, key in ipairs({"subscriptions", "muted"}) do
        for name, value in pairs(ensureTable(db, key)) do
            if not validName(name) or value ~= true then db[key][name] = nil end
        end
    end
    db.dbVersion = 1
end

local switches = {
    hideMinimap=true, hideCount=true, hideGlow=true, autoOpen=true, chat=true,
    sound=true, forgetPosition=true, firstOpeningPending=true,
    autoClean=true, welcomed=true,
}
local choices = {
    newsLayout = {"automatic", "latest", "collapsed", "all"},
    openingAnimation = {"never", "login", "always"},
    pageSize = {1, 3, 5, 10},
    fontSize = {10, 12, 14, 16, 18},
    scale = {0.8, 0.9, 1, 1.1, 1.2},
}
local defaults = {newsLayout="automatic", openingAnimation="never", pageSize=5, fontSize=14, scale=1}

local function optionValue(key, value)
    if switches[key] then return value == true or nil end
    for _, allowed in ipairs(choices[key] or {}) do
        if allowed == value then return value end
    end
    return defaults[key]
end

function NS.PrepareOptions(db)
    -- Every open group now leads with the latest release. Preserve an
    -- explicit preference for a compact list when upgrading from 1.0.
    if db.newsLayout == nil and db.collapse == true then db.newsLayout = "collapsed" end
    db.collapse, db.latestOnly = nil, nil
    db.catalogTheme = nil -- retired Retail preview option
    db.skipOpeningAnimation = nil -- existing profiles default to no animation
    for key in pairs(switches) do db[key] = optionValue(key, db[key]) end
    for key in pairs(choices) do db[key] = optionValue(key, db[key]) end
    for _, key in ipairs({"windowX", "windowY"}) do
        if type(db[key]) ~= "number" or not (math.abs(db[key]) <= 1) then db[key] = nil end
    end
end

function NS.SetOption(key, value)
    if not switches[key] and not choices[key] then return end
    local db = NS.DB
    db[key] = optionValue(key, value)
    if key == "openingAnimation" then db.firstOpeningPending = nil end
    if db.forgetPosition then db.windowX, db.windowY = nil, nil end
    if NS.UpdateLauncher then NS.UpdateLauncher() end
    if NS.RefreshSettings then NS.RefreshSettings() end
    if NS.Refresh then NS.Refresh() end
end

-- The title bar stops at either end. The single settings button wraps.
function NS.OptionSteps(key)
    local list = choices[key]
    for index, value in ipairs(list) do
        if value == NS.DB[key] then
            return list[index - 1], defaults[key], list[index + 1]
        end
    end
end

function NS.CycleOption(key)
    local _, _, larger = NS.OptionSteps(key)
    NS.SetOption(key, larger or choices[key][1])
end
