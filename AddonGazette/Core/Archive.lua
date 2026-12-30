-- Provider contract and archive state. The public receiver always writes to
-- the live archive, even when the window is browsing the demo archive.
local _, NS = ...

local SCHEMA = 1.1
local sorted = setmetatable({}, {__mode="k"})
local db, participants, liveDB, liveParticipants, importing, undo, queue

local P = NS.Provider

local function notify(registeredName)
    NS.searchCache = nil
    if NS.OnArchiveChanged then NS.OnArchiveChanged(registeredName) end
end

-- Keep sort results outside SavedVariables. Invalidate only the archive
-- that changed. Demo tables can be collected when the demo closes.
local function ordered(archive)
    if not sorted[archive] then
        local list = {}
        for _, release in pairs(archive.releases) do list[#list + 1] = release end
        table.sort(list, function(a, b) return a.id > b.id end)
        sorted[archive] = list
    end
    return sorted[archive]
end

-- Release tables are stable, account-local identities. Rebuilding the plan
-- also rechecks unread flags and the installed version before any mutation.
local function collect(plan, archive, current, keep)
    for index, release in ipairs(ordered(archive)) do
        local id = release.id
        if index > keep and id ~= current and id ~= archive.highest and not archive.unread[id]
            and not (undo and undo[release]) then
            plan.entries[release] = archive
            plan.count = plan.count + 1
        end
    end
end

local function remove(plan)
    for release, archive in pairs(plan.entries) do
        archive.releases[release.id] = nil
        sorted[archive] = nil
    end
end

local function samePlan(plan, expected)
    if plan.count ~= expected.count then return false end
    for release, archive in pairs(plan.entries) do
        if expected.entries[release] ~= archive then return false end
    end
    return true
end

-- A second return value means confirmation is still required.
function NS.Prune(keep, preview, expected)
    if NS.IsDemo() then return 0 end
    local plan = {entries={}, count=0, byAddon={}}
    for name, archive in pairs(liveDB.addons) do
        local p, before = liveParticipants[name], plan.count
        collect(plan, archive, p and p.current, keep)
        if plan.count > before then plan.byAddon[name] = plan.count - before end
    end
    if preview or (expected and not samePlan(plan, expected)) then return plan.count, plan end
    if plan.count > 0 then
        remove(plan)
        notify()
    end
    return plan.count
end

local function checkProvider(provider, requireFetch)
    if not P.plain(provider) then return nil, "invalid_provider", {code="expected_table",path="provider"} end
    if provider.schemaVersion ~= SCHEMA and provider.schemaVersion ~= 1 then
        return nil, "unsupported_schema", {code="unsupported_schema",path="schemaVersion"}
    end
    local current, version, fetch = provider.currentReleaseId, provider.currentVersion, provider.getReleases
    if not P.id(current) then return nil, "invalid_provider", {code="invalid_id",path="currentReleaseId"} end
    if not P.text(version, 80) then return nil, "invalid_provider", {code="invalid_text",path="currentVersion",limit=80} end
    if (requireFetch or fetch ~= nil) and type(fetch) ~= "function" then
        return nil, "invalid_provider", {code="expected_function",path="getReleases"}
    end
    -- Store the public array shape on the retry snapshot. The provider may
    -- reuse its own table, and retry validation expects an array of IDs.
    local yankedIds = {}
    if provider.yankedIds ~= nil then
        local seen = {}
        local count = P.countArray(provider.yankedIds, 256)
        if not count then
            return nil, "invalid_provider", {code="invalid_yanked",path="yankedIds"}
        end
        for i = 1, count do
            local key = provider.yankedIds[i]
            if not P.id(key) or key >= current or seen[key] then
                return nil, "invalid_provider", {code="invalid_yanked",path="yankedIds["..i.."]"}
            end
            seen[key], yankedIds[i] = true, key
        end
    end
    local profile, issue
    if provider.profile ~= nil then
        profile, issue = P.copyProfile(provider.profile)
        if not profile then return nil, "invalid_profile", issue end
    end
    return {
        schemaVersion = SCHEMA, currentReleaseId = current, currentVersion = version,
        getReleases = fetch, profile = profile, yankedIds = yankedIds,
    }
end

-- Inspect an already materialized batch, independent of registration and saved data.
local function validate(name, provider, batch, after)
    if not P.validName(name) then return false, "invalid_provider", {code="invalid_name",path="addonName"} end
    local checked, code, issue = checkProvider(provider, false)
    if not checked then return false, code, issue end
    if after ~= nil and (not P.id(after) or after >= checked.currentReleaseId) then
        return false, "invalid_provider", {code="invalid_id",path="afterReleaseId"}
    end
    local releases, detail, problem = P.copyBatch(name, batch, after, checked.currentReleaseId,
        checked.currentVersion, checked.profile and checked.profile.locale)
    if not releases then return false, "invalid_batch", problem, detail end
    return true
end

-- A manual reversal from the catalog consumes just that part of Undo.
local function forgetUndo(release)
    if undo and undo[release] then
        undo[release] = nil
        if not next(undo) then undo = nil end
    end
end

local function markWithdrawn(archive, id)
    local release = archive.releases[id]
    if not release then return end
    release.yanked, archive.unread[id] = true, nil
    forgetUndo(release)
end

-- Only touch records after the entire response, including retained versions,
-- has been validated. A translation is neither a new release nor a recovery.
local function applyBatch(archive, participant, releases, refresh)
    local current, highest = participant.current, archive.highest
    local today = date and date("%Y-%m-%d")
    local upgrade = not highest or current > highest
    participant.action = upgrade and "imported" or "refreshed"
    for id, release in pairs(releases) do
        local old = archive.releases[id]
        if old and refresh then
            release.importedOn = old.importedOn
            release.yanked = old.yanked or release.yanked
            if undo and undo[old] then
                undo[release], undo[old] = undo[old], nil
            end
            archive.releases[id] = release
            participant.refreshedCount = participant.refreshedCount + 1
        elseif not highest or id > highest or (not old and id == current) then
            -- Skip previously removed history. Recover a missing downgrade as read.
            if not upgrade then participant.action = "recovered" end
            if not release.yanked and upgrade and (highest or id == current) then archive.unread[id] = true end
            release.importedOn = today
            archive.releases[id] = release
            participant.importedCount = participant.importedCount + 1
        end
        if release.yanked then markWithdrawn(archive, id) end
    end
    if upgrade then archive.highest = current end
    sorted[archive] = nil
end

-- Incremental callbacks omit older releases. Apply withdrawals only after
-- successful validation and never recreate history that was cleaned up.
local function withdraw(archive, ids)
    local changed = false
    for _, id in ipairs(ids) do
        if archive.releases[id] and not archive.releases[id].yanked then
            markWithdrawn(archive, id)
            changed = true
        end
    end
    return changed
end

local function register(db, participants, name, provider)
    if db == liveDB and NS.importsPaused then return false, "archive_reset" end
    if importing then return false, "busy" end
    if not P.validName(name) then return false, "invalid_provider" end
    local function reject(code, issue)
        if not participants[name] or not participants[name].ready then
            participants[name] = {error=code, issue=issue, action="error"}
            if db == liveDB then notify() end
        else
            participants[name].lastError = code
            participants[name].lastIssue = issue
        end
        return false, code
    end
    local checked, code, issue = checkProvider(provider, true)
    if not checked then return reject(code, issue) end
    local current, version, profile = checked.currentReleaseId, checked.currentVersion, checked.profile
    local active = participants[name] and participants[name].ready and participants[name]
    if active and active.current ~= current then return reject("already_registered") end
    local archive = db.addons[name]
    local highest = archive and archive.highest
    local installed = archive and archive.releases[current]
    if installed and installed.yanked then
        return reject("invalid_provider", {code="yanked_current", path="currentReleaseId"})
    end
    local base = installed or (archive and archive.releases[highest])
    local locale = profile and profile.locale
    local prior = db.profiles[name]
    local refresh = profile and profile.refreshLocale and base and
        ((base.requestedLocale or base.locale) ~= locale or (prior and prior.locale ~= locale))
    if active and not refresh then
        local changed = withdraw(archive, checked.yankedIds)
        active.lastError, active.lastIssue = nil, nil
        active.version = version
        if profile then
            active.locale = locale
            P.saveProfile(db, name, profile)
        end
        if db == liveDB and (profile or changed) then notify() end
        return true
    end

    local participant = {
        current = current, version = version, locale = locale,
        importedCount = 0, refreshedCount = 0, action = "cached",
        provider = checked,
    }
    participants[name] = participant
    local recover = highest and current < highest and not installed
    if not highest or current > highest or recover or refresh then
        local after = highest
        if recover or refresh then after = nil end
        importing = true
        local ok, response = pcall(checked.getReleases, after)
        local releases
        if ok then
            releases, participant.detail, participant.issue = P.copyBatch(name, response, after, current, version,
                locale, refresh and archive.releases)
        else
            participant.issue = {code="callback_failed",path="getReleases"}
        end
        importing = false
        if not releases then
            participant.action = "error"
            participant.error = ok and "invalid_batch" or "provider_error"
            if active then
                participants[name] = active
                return reject(participant.error, participant.issue)
            end
            if db == liveDB then notify() end
            return false, participant.error
        end
        archive = archive or { releases = {}, unread = {} }
        applyBatch(archive, participant, releases, refresh)
        db.addons[name] = archive
    end
    withdraw(archive, checked.yankedIds)
    if db.autoClean and not NS.IsDemo() then
        local plan = {entries={}, count=0}
        collect(plan, archive, current, 20)
        remove(plan)
    end
    P.saveProfile(db, name, profile)
    participant.ready = true
    participant.provider = nil
    if db == liveDB then notify(not active and name or nil) end
    return true
end

-- Diagnostic snapshots expose neither provider callbacks nor mutable archive tables.
local function copyIssue(issue)
    if not issue then return end
    local result = {}
    for key, value in pairs(issue) do
        if key == "allowed" then
            result.allowed = {}
            for i, option in ipairs(value) do result.allowed[i] = option end
        else
            result[key] = value
        end
    end
    return result
end

local function getStatus(name)
    if not P.validName(name) then return {state="unknown"} end
    local p, archive = liveParticipants[name], liveDB.addons[name]
    local stored = p and archive and archive.releases[p.current]
    return {
        state = p and (p.ready and "ready" or p.error and "error" or "loading")
            or archive and "archived" or "unknown",
        current = p and p.current, highest = archive and archive.highest,
        currentVersion = p and p.version, archivedVersion = stored and stored.version,
        currentLocale = p and p.locale, archivedLocale = stored and stored.locale,
        refreshedCount = p and p.refreshedCount or 0,
        importedCount = p and p.importedCount or 0, lastAction = p and p.action,
        warning = stored and p.version ~= stored.version and "id_version_mismatch" or nil,
        lastError = p and (p.lastError or p.error), lastIssue = p and copyIssue(p.lastIssue or p.issue),
        error = p and p.error, detail = p and p.detail, issue = p and copyIssue(p.issue),
    }
end

local function prepareArchive(saved)
    NS.searchCache = nil
    undo = nil
    queue = {registered=0, failed=0, overflow=false}
    liveDB, liveParticipants, importing = saved, {}, false
    db, participants = liveDB, liveParticipants
    NS.DB = liveDB
    NS.PrepareDatabase(db, P.validName, P.validRelease, P.validProfile)
    NS.PrepareOptions(db)
    for _, archive in pairs(db.addons) do sorted[archive] = nil end
end

-- Keep the existing SavedVariables table and public receiver. Even a provider
-- that cached Register at login must wait for the next UI session to import.
function NS.EraseAccount()
    if importing or NS.IsDemo() or InCombatLockdown() then return false end
    for key in pairs(liveDB) do liveDB[key] = nil end
    NS.importsPaused = true
    prepareArchive(liveDB)
    return true
end

function NS.StartArchive(saved)
    NS.importsPaused = nil
    prepareArchive(saved)
    _G.AddonGazette = {
        -- apiVersion is the major used by published adapters and the V1 queue.
        apiVersion = 1, apiMinorVersion = 1, schemaVersion = SCHEMA,
        Register = function(name, provider) return register(liveDB, liveParticipants, name, provider) end,
        GetStatus = getStatus,
        Validate = validate,
        GetQueueStatus = function()
            return {registered=queue.registered, failed=queue.failed, overflow=queue.overflow}
        end,
        features = {
            styledBlocks=true, markdown=true, addonProfiles=true,
            releaseLocale=true, localeRefresh=true, validation=true,
            keepAChangelog=true, yankedReleases=true,
            structuredChanges=true, providerMetadata=true, diagnostics=true,
            detailedIssues=true, importSummary=true, queueStatus=true,
        },
    }

    local pending = _G.AddonGazettePendingV1
    _G.AddonGazettePendingV1 = nil
    if P.plain(pending) then
        -- The length operator is undefined for sparse lists.
        for index in pairs(pending) do
            if type(index) == "number" and index > 256 and index % 1 == 0 then
                queue.overflow = true
                break
            end
        end
        for index = 1, 256 do
            local item = pending[index]
            if item ~= nil then
                local ok = P.plain(item) and register(liveDB, liveParticipants, item[1], item[2])
                local key = ok and "registered" or "failed"
                queue[key] = queue[key] + 1
            end
        end
    end
end

function NS.IsDemo()
    return db ~= liveDB
end

function NS.ShowDemo(enabled)
    NS.searchCache = nil
    undo = nil
    if enabled then
        local demoDB, demoParticipants = { addons = {}, subscriptions = {}, profiles = {}, muted = {} }, {}
        NS.PopulateDemo(function(name, provider)
            return register(demoDB, demoParticipants, name, provider)
        end, demoDB.subscriptions, demoDB.addons)
        db, participants = demoDB, demoParticipants
    else
        db, participants = liveDB, liveParticipants
    end
    if NS.RefreshSettings then NS.RefreshSettings() end
end

function NS.Retry(name)
    local participant = participants[name]
    if participant and participant.provider then return register(db, participants, name, participant.provider) end
end

function NS.Profile(name)
    return db.profiles[name]
end

function NS.Title(name, live)
    local profile = (live and liveDB or db).profiles[name]
    if profile and profile.title then return profile.title end
    local _, title
    if C_AddOns and C_AddOns.GetAddOnInfo then _, title = C_AddOns.GetAddOnInfo(name) end
    return title and title ~= "" and title or name
end

function NS.CanListAddOns()
    return C_AddOns and C_AddOns.GetNumAddOns and C_AddOns.GetAddOnInfo and C_AddOns.GetAddOnMetadata
end

function NS.Catalog()
    local entries = {}
    for name in pairs(db.addons) do entries[name] = true end
    for name in pairs(db.profiles) do entries[name] = true end
    for name in pairs(participants) do entries[name] = true end
    if NS.CanListAddOns() and not NS.IsDemo() then
        for index = 1, C_AddOns.GetNumAddOns() do
            local name = C_AddOns.GetAddOnInfo(index)
            if name and C_AddOns.GetAddOnMetadata(index, "X-AddonGazette") == "1" then entries[name] = true end
        end
    end
    local names = {}
    for name in pairs(entries) do names[#names + 1] = name end
    local titles = {}
    for _, name in ipairs(names) do titles[name] = NS.Fold(NS.Title(name)) end
    table.sort(names, function(left, right)
        local a, b = titles[left], titles[right]
        if a == b then return left < right end
        return a < b
    end)
    return names
end

function NS.Status(name)
    return participants[name]
end

function NS.IsSubscribed(name)
    return db.subscriptions[name] == true
end

function NS.HasSubscriptions()
    return next(db.subscriptions) ~= nil
end

function NS.SetSubscribed(name, value)
    NS.searchCache = nil
    db.subscriptions[name] = value and true or nil
end

function NS.IsMuted(name)
    return db.muted[name] == true
end

function NS.SetMuted(name, value)
    db.muted[name] = value and true or nil
end

function NS.IsUnread(name, releaseId)
    local archive = db.addons[name]
    return archive and archive.unread[releaseId] == true
end

function NS.SetUnread(name, releaseId, value)
    local archive = db.addons[name]
    if archive and archive.releases[releaseId] then
        NS.searchCache = nil
        if value then forgetUndo(archive.releases[releaseId]) end
        archive.unread[releaseId] = value and not archive.releases[releaseId].yanked and true or nil
    end
end

local function eligible(archive, participant)
    local result = {}
    if archive and participant and participant.ready then
        for key in pairs(archive.unread) do
            if key <= participant.current then result[#result + 1] = archive.releases[key] end
        end
        table.sort(result, function(a, b) return a.id > b.id end)
    end
    return result
end

function NS.GetRelease(name, id)
    local archive = db.addons[name]
    return archive and archive.releases[id]
end

function NS.Releases(name, onlyUnread)
    local archive = db.addons[name]
    if onlyUnread then return eligible(archive, participants[name]) end
    return archive and ordered(archive) or {}
end

local function countUnread(archive, participant)
    if not archive or not participant or not participant.ready then return 0 end
    local count = 0
    for key in pairs(archive.unread) do
        if key <= participant.current then count = count + 1 end
    end
    return count
end

function NS.UnreadCount(name)
    return countUnread(db.addons[name], participants[name])
end

-- Alerts always follow the real account, including while the demo is open.
function NS.AlertIds(name)
    local p, archive = liveParticipants[name], liveDB.addons[name]
    if not p or not p.ready or not liveDB.subscriptions[name] or liveDB.muted[name] then return end
    local ids = {}
    for id in pairs(archive.unread) do
        if id <= p.current then ids[id] = true end
    end
    if next(ids) then return ids end
end

function NS.NewsCount(live)
    local storage = live and liveDB or db
    local active = live and liveParticipants or participants
    local count = 0
    for name in pairs(storage.subscriptions) do
        count = count + countUnread(storage.addons[name], active[name])
    end
    return count
end

local function collectNews(live)
    local storage = live and liveDB or db
    local active = live and liveParticipants or participants
    local result, total = {}, 0
    if storage then
        for name in pairs(storage.subscriptions) do
            local releases = eligible(storage.addons[name], active[name])
            if #releases > 0 then
                result[#result + 1] = {name=name, release=releases[1], releases=releases, muted=storage.muted[name]}
                total = total + #releases
            end
        end
    end
    return result, total
end

function NS.News(live)
    local result, total = collectNews(live)
    table.sort(result, function(a, b) return a.name < b.name end)
    return result, total
end

-- Keep the last read action independent of navigation and SavedVariables.
-- Cleanup skips this set until it is undone, replaced or the archive changes.
function NS.MarkRead(news, remember)
    local changes = {}
    for _, post in ipairs(news) do
        for _, release in ipairs(post.releases) do
            if NS.IsUnread(post.name, release.id) then
                if remember == true then changes[release] = post.name end
                NS.SetUnread(post.name, release.id, false)
            end
        end
    end
    if next(changes) then undo = changes end
end

function NS.CanUndo()
    return undo ~= nil
end

function NS.UndoRead()
    if not undo then return end
    local changes = undo
    undo = nil
    for release, name in pairs(changes) do NS.SetUnread(name, release.id, true) end
end

-- Accept the unambiguous German and English dates used by Next! while
-- preserving the exact provider text for display. Avoid ambiguous slash dates.
local months = {Jan=1, Feb=2, Mar=3, Apr=4, May=5, Jun=6, Jul=7, Aug=8, Sep=9, Oct=10, Nov=11, Dec=12}
local monthDays = {31,28,31,30,31,30,31,31,30,31,30,31}

local function isoDate(value)
    if not value then return end
    local y, m, d = value:match("^(%d%d%d%d)%-(%d%d)%-(%d%d)$")
    if not y then d, m, y = value:match("^(%d%d)%.(%d%d)%.(%d%d%d%d)$") end
    if not y then
        local month
        month, d, y = value:match("^(%a%a%a) (%d%d?), (%d%d%d%d)$")
        m = months[month]
    end
    if not y or not m then return end
    y, m, d = tonumber(y), tonumber(m), tonumber(d)
    local leap = y % 4 == 0 and (y % 100 ~= 0 or y % 400 == 0)
    local last = m == 2 and leap and 29 or monthDays[m]
    if y > 0 and last and d >= 1 and d <= last then return ("%04d-%02d-%02d"):format(y,m,d) end
end

function NS.SortByDate(items)
    for _, item in ipairs(items) do
        item.sortDate = isoDate(item.release.date) or isoDate(item.release.importedOn) or ""
    end
    table.sort(items, function(a, b)
        if a.sortDate ~= b.sortDate then return a.sortDate > b.sortDate end
        if a.name ~= b.name then return a.name < b.name end
        return a.release.id > b.release.id
    end)
end

function NS.Feed()
    -- Release IDs order the versions within one addon. Only the newest
    -- unread version contributes a date when comparing different addons.
    local groups, total = collectNews()
    NS.SortByDate(groups)
    return groups, total
end
