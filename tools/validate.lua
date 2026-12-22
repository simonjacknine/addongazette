-- CLI driver. The trusted receiver is loaded in a private Lua 5.1 VM.
-- Provider source has a much smaller environment and no host or file APIs.
local NS, addon, locale, source, previous, tocVersion, allowTrim, snapshot = ...
local P = NS.Provider
if not P.validName(addon) then error("Invalid addon name", 0) end

local function report(stage, code, issue)
    local msg = stage .. " · " .. (code or "registration missing")
    if issue then
        msg = msg .. " · " .. issue.path .. " · " .. issue.code
        if issue.allowed then msg = msg .. " · expected " .. table.concat(issue.allowed, ", ") end
        if issue.limit then msg = msg .. " · limit " .. issue.limit end
        if issue.actual then msg = msg .. " · got " .. issue.actual end
    end
    error(msg, 0)
end

local function equal(left, right)
    if type(left) ~= "table" or type(right) ~= "table" then return left == right end
    for key, value in pairs(left) do
        if not equal(value, right[key]) then return false end
    end
    for key in pairs(right) do if left[key] == nil then return false end end
    return true
end

local function copy(t)
    local out = {}
    for key, value in pairs(t) do out[key] = value end
    return out
end

local function run(code, stage, queued)
    if code:byte(1) == 27 then error("Lua bytecode is not supported", 0) end
    local chunk, err = loadstring(code, "@GazetteProvider.lua")
    if not chunk then error("Lua syntax · " .. err, 0) end
    local db, provider = {}, nil
    NS.StartArchive(db)
    local api = AddonGazette
    local env = {
        assert=assert, error=error, ipairs=ipairs, next=next, pairs=pairs, select=select,
        tonumber=tonumber, tostring=tostring, type=type, unpack=unpack,
        string=copy(string), math=copy(math), table=copy(table), format=string.format,
        GetLocale=function() return locale end,
        C_AddOns={DoesAddOnExist=function() return true end, GetAddOnEnableState=function() return 2 end},
    }
    env._G = env
    if not queued then
        env.AddonGazette = {
            apiVersion=api.apiVersion, apiMinorVersion=api.apiMinorVersion, schemaVersion=api.schemaVersion,
            features=copy(api.features), GetStatus=api.GetStatus, Validate=api.Validate,
            Register=function(name, value)
                if name ~= addon then error("Registration name differs from addon name", 0) end
                if provider then error("Multiple registrations", 0) end
                provider = value
                return api.Register(name, value)
            end,
        }
    end
    setfenv(chunk, env)(addon, {})
    if queued then
        local queue = env.AddonGazettePendingV1
        if not P.plain(queue) or not P.plain(queue[1]) or queue[1][1] ~= addon then
            error("queue · expected one provider in AddonGazettePendingV1", 0)
        end
        for key in pairs(queue) do
            if key ~= 1 then error("queue · expected only one registration", 0) end
        end
        AddonGazettePendingV1 = queue
        NS.StartArchive(db)
    end
    local s = AddonGazette.GetStatus(addon)
    if s.state ~= "ready" then report(stage, s.error, s.issue) end
    return db.addons[addon], provider, db.profiles[addon]
end

local function compareUpdate(provider, full, anchor)
    local stage = "update after " .. anchor
    local batch = provider.getReleases(anchor)
    local releases, detail, issue = P.copyBatch(addon, batch, anchor, full.highest, provider.currentVersion,
        provider.profile and provider.profile.locale)
    if not releases then report(stage, detail, issue) end
    for id, record in pairs(full.releases) do
        if id > anchor and not equal(record, releases[id]) then
            error(stage .. " · missing or different release " .. id, 0)
        end
    end
    for id in pairs(releases) do
        if not full.releases[id] then error(stage .. " · unexpected release " .. id, 0) end
    end
end

-- Keep the hook out of the provider environment. A separate process also
-- enforces a wall-clock timeout on native library calls.
debug.sethook(function() error("Lua instruction limit exceeded", 0) end, "", 50000000)
local full, provider, profile = run(source, "first import")
local queued, _, queuedProfile = run(source, "queue", true)
if not equal(full, queued) or not equal(profile, queuedProfile) then
    error("queue · different results between load orders", 0)
end
if tocVersion and tocVersion ~= provider.currentVersion then
    error("TOC version differs from currentVersion", 0)
end

local ids = {}
for id in pairs(full.releases) do ids[#ids+1] = id end
table.sort(ids)
local anchors = {}
for _, i in ipairs({1, math.floor(#ids/2), #ids-1}) do
    if ids[i] and ids[i] < full.highest then anchors[ids[i]] = true end
end
if previous then
    local old = run(previous, "previous provider")
    for id, record in pairs(old.releases) do
        -- Status may advance to withdrawn. Content and the ID must still match.
        if full.releases[id] and full.releases[id].yanked then record.yanked = true end
        if not (allowTrim and id < ids[1]) and not equal(record, full.releases[id]) then
            error("Changed or removed published ID " .. id, 0)
        end
    end
    for id in pairs(full.releases) do
        if id <= old.highest and not old.releases[id] then error("New ID below published ID " .. old.highest, 0) end
    end
    if old.highest < full.highest then anchors[old.highest] = true end
end
for id in pairs(anchors) do compareUpdate(provider, full, id) end
if snapshot then
    -- Preserve the original Markdown as well as validated, normalized styles.
    local raw = provider.getReleases(nil)
    local again = P.copyBatch(addon, raw, nil, full.highest, provider.currentVersion,
        provider.profile and provider.profile.locale)
    if not equal(again, full.releases) then error("Unstable provider snapshot", 0) end
    local markdown = {}
    for _, record in ipairs(raw) do
        if record.changes == nil and record.blocks == nil then markdown[record.id] = record.markdown end
    end
    return full.releases, profile, markdown
end
debug.sethook()
return string.format("%s · %s · %d release(s) · installed ID %d · %s", addon, locale, #ids,
    full.highest, provider.currentVersion)
