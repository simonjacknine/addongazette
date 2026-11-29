-- Provider contract and archive state. The public receiver always writes to
-- the live archive, even when the window is browsing the demo archive.
local _, NS = ...

local SCHEMA = 1
local MAX_RELEASES, MAX_LINES, MAX_BYTES = 256, 192, 512 * 1024
local MAX_ID = 2147483647
local lower = strlower or string.lower
local db, participants, liveDB, liveParticipants, importing

local function plain(value)
    return type(value) == "table" and getmetatable(value) == nil
end

local function id(value)
    return type(value) == "number" and value >= 1 and value <= MAX_ID and value % 1 == 0
end

local function text(value, limit)
    return type(value) == "string" and #value > 0 and #value <= limit
        and not value:find("[%z\1-\31\127]")
end

local function countArray(value, limit)
    if not plain(value) then return end
    local count, max = 0, 0
    for key in pairs(value) do
        if not id(key) or key > limit then return end
        count = count + 1
        if key > max then max = key end
    end
    if count == max then return count end
end

NS.BlockFonts = { game = "GameFontHighlight", quest = "QuestFont", chat = "ChatFontNormal" }
NS.BlockAlignment = { left = "LEFT", center = "CENTER", right = "RIGHT" }

local function copyBlock(name, value)
    if not plain(value) or not text(value.text, 2048) then return end
    local align, color, size, font = value.align, value.color, value.size, value.font
    local underline, italic, italicFont = value.underline, value.italic, value.italicFont
    if (align ~= nil and (type(align) ~= "string" or not NS.BlockAlignment[align]))
        or (color ~= nil and (not text(color, 7) or not color:match("^#%x%x%x%x%x%x$")))
        or (size ~= nil and (not id(size) or size < 10 or size > 28))
        or (font ~= nil and (type(font) ~= "string" or not NS.BlockFonts[font]))
        or (underline ~= nil and type(underline) ~= "boolean")
        or (italic ~= nil and type(italic) ~= "boolean") then return end

    if italic or italicFont ~= nil then
        if not italic or not text(italicFont, 160)
            or not italicFont:lower():match("^[%w_%-][%w_ ./%-]*%.ttf$")
            or italicFont:find("..", 1, true) or italicFont:find("//", 1, true) then return end
        italicFont = "Interface/AddOns/" .. name .. "/" .. italicFont
    end

    return {
        align = align, color = color, size = size, font = font,
        underline = underline, italicFont = italicFont,
    }
end

local EMPHASIS = "%*%*([^*]+)%*%*"

local function parseMarkdown(markdown, release)
    if type(markdown) ~= "string" or #markdown == 0 or #markdown > MAX_BYTES then return end
    markdown = markdown:gsub("\r\n", "\n"):gsub("\t", " ")
    if markdown:find("[%z\1-\8\11-\31\127]") then return end
    local paragraph
    release.blocks = {}

    local function append(line, style)
        if not text(line, 2048) or #release.lines == MAX_LINES then return false end
        style.markdown = line
        release.blocks[#release.blocks + 1] = style
        release.lines[#release.lines + 1] = (line:gsub(EMPHASIS, "%1"))
        return true
    end

    for raw in (markdown .. "\n\n"):gmatch("([^\n]*)\n") do
        local line = raw:match("^ *(.-) *$")
        local hashes, heading = line:match("^(#+) +(.+)$")
        local bullet = line:match("^[-*+] +(.+)$")
        local numbered = line:match("^%d+%. +.+$")
        if line == "" or (hashes and #hashes <= 6) or bullet or numbered then
            if paragraph and not append(paragraph, {}) then return end
            paragraph = nil
            if heading and #hashes <= 6 then
                if not append(heading, { size = 16, color = "#FFD100" }) then return end
            elseif bullet or numbered then
                if not append(bullet and "• " .. bullet or line, {}) then return end
            end
        else
            paragraph = paragraph and paragraph .. " " .. line or line
            if #paragraph > 2048 then return end
        end
    end
    return #release.lines > 0
end

local function copyBatch(name, result, after, current, version)
    local count = countArray(result, MAX_RELEASES)
    if not count then return end
    local releases, bytes = {}, 0
    for index = 1, count do
        local source = result[index]
        if not plain(source) or not id(source.id) or source.id <= (after or 0)
            or source.id > current or releases[source.id] or not text(source.version, 80)
            or (source.date ~= nil and not text(source.date, 48))
            or (source.headline ~= nil and not text(source.headline, 240)) then return end
        local release = {
            id = source.id, version = source.version, date = source.date,
            headline = source.headline, lines = {},
        }
        if source.blocks == nil and source.markdown ~= nil then
            if type(source.markdown) ~= "string" then return end
            bytes = bytes + #source.markdown
            if bytes > MAX_BYTES or not parseMarkdown(source.markdown, release) then return end
        else
            local styled = source.blocks ~= nil
            local content = source.lines
            if styled then
                content = source.blocks
                release.blocks = {}
            end
            local lines = countArray(content, MAX_LINES)
            if not lines or lines == 0 then return end
            for line = 1, lines do
                local value = content[line]
                if styled then
                    local style = copyBlock(name, value)
                    if not style then return end
                    release.blocks[line], value = style, value.text
                end
                if not text(value, 2048) then return end
                bytes = bytes + #value
                if bytes > MAX_BYTES then return end
                release.lines[line] = value
            end
        end
        releases[release.id] = release
    end
    if releases[current] and releases[current].version == version then return releases end
end

local function notify()
    if NS.OnArchiveChanged then NS.OnArchiveChanged() end
end

local categories = { quests = true, combat = true, interface = true, utility = true, other = true }

local function copyProfile(profile)
    if not plain(profile)
        or (profile.title ~= nil and not text(profile.title, 96))
        or (profile.description ~= nil and not text(profile.description, 240))
        or (profile.category ~= nil and (type(profile.category) ~= "string" or not categories[profile.category])) then return end
    local logo = profile.logo
    if logo ~= nil and not id(logo) then
        if not text(logo, 160) or logo:find("..", 1, true) or logo:find("//", 1, true) then return end
        local path, ext = logo:lower():match("^([%w_%-][%w_ ./%-]*)%.(%w+)$")
        if not path or (ext ~= "blp" and ext ~= "tga") then return end
    end
    return { title = profile.title, description = profile.description, category = profile.category, logo = logo }
end

local function saveProfile(db, name, profile)
    if not profile then return end
    local logo = profile.logo
    if type(logo) == "string" then logo = "Interface/AddOns/" .. name .. "/" .. logo end
    db.profiles[name] = {
        title = profile.title, description = profile.description, category = profile.category, logo = logo,
    }
end

local function register(db, participants, name, provider)
    if importing then return false, "busy" end
    if not text(name, 128) or not name:match("^[%w_%-]+$") or not plain(provider) then
        return false, "invalid_provider"
    end
    if provider.schemaVersion ~= SCHEMA then return false, "unsupported_schema" end

    local current, version, fetch = provider.currentReleaseId, provider.currentVersion, provider.getReleases
    if not id(current) or not text(version, 80) or type(fetch) ~= "function" then
        return false, "invalid_provider"
    end
    local profile
    if provider.profile ~= nil then
        profile = copyProfile(provider.profile)
        if not profile then return false, "invalid_profile" end
    end
    if participants[name] and participants[name].ready then
        if participants[name].current ~= current then return false, "already_registered" end
        if profile then
            saveProfile(db, name, profile)
            if db == liveDB then notify() end
        end
        return true
    end

    local participant = {
        current = current, version = version,
        provider = { schemaVersion = SCHEMA, currentReleaseId = current, currentVersion = version, getReleases = fetch, profile = profile },
    }
    participants[name] = participant
    local archive = db.addons[name]
    local after = archive and archive.highest
    if not after or current > after then
        importing = true
        local ok, response = pcall(fetch, after)
        local releases = ok and copyBatch(name, response, after, current, version)
        importing = false
        if not releases then
            participant.error = true
            if db == liveDB then notify() end
            return false, ok and "invalid_batch" or "provider_error"
        end
        archive = archive or { releases = {}, unread = {} }
        for releaseId, release in pairs(releases) do
            archive.releases[releaseId] = release
            if after or releaseId == current then archive.unread[releaseId] = true end
        end
        archive.highest = current
        db.addons[name] = archive
    end
    saveProfile(db, name, profile)
    participant.ready = true
    participant.provider = nil
    if db == liveDB then notify() end
    return true
end

function NS.StartArchive(saved)
    liveDB, liveParticipants, importing = saved, {}, false
    db, participants = liveDB, liveParticipants
    db.addons = db.addons or {}
    db.subscriptions = db.subscriptions or {}
    db.profiles = db.profiles or {}
    _G.AddonGazette = {
        apiVersion = SCHEMA,
        Register = function(name, provider) return register(liveDB, liveParticipants, name, provider) end,
        features = { styledBlocks = true, markdown = true, addonProfiles = true },
    }

    local pending = _G.AddonGazettePendingV1
    _G.AddonGazettePendingV1 = nil
    if plain(pending) then
        for index = 1, 256 do
            local item = pending[index]
            if item == nil then break end
            if plain(item) then register(liveDB, liveParticipants, item[1], item[2]) end
        end
    end
end

function NS.IsDemo()
    return db ~= liveDB
end

function NS.ShowDemo(enabled)
    if enabled then
        local demoDB, demoParticipants = { addons = {}, subscriptions = {}, profiles = {} }, {}
        NS.PopulateDemo(function(name, provider)
            return register(demoDB, demoParticipants, name, provider)
        end, demoDB.subscriptions)
        db, participants = demoDB, demoParticipants
    else
        db, participants = liveDB, liveParticipants
    end
end

function NS.Retry(name)
    local participant = participants[name]
    if participant and participant.provider then return register(db, participants, name, participant.provider) end
end

function NS.SafeText(value)
    return (value:gsub("|", "||"))
end

function NS.MarkdownText(value)
    return (NS.SafeText(value):gsub(EMPHASIS, "|cffffd100%1|r"))
end

function NS.Profile(name)
    return db.profiles[name]
end

function NS.Title(name)
    local profile = NS.Profile(name)
    if profile and profile.title then return profile.title end
    local _, title
    if C_AddOns then _, title = C_AddOns.GetAddOnInfo(name) end
    return title and title ~= "" and title or name
end

function NS.Catalog()
    local entries = {}
    for name in pairs(db.addons) do entries[name] = true end
    for name in pairs(db.profiles) do entries[name] = true end
    for name in pairs(participants) do entries[name] = true end
    if C_AddOns and not NS.IsDemo() then
        for index = 1, C_AddOns.GetNumAddOns() do
            local name = C_AddOns.GetAddOnInfo(index)
            if name and C_AddOns.GetAddOnMetadata(index, "X-AddonGazette") == "1" then entries[name] = true end
        end
    end
    local names = {}
    for name in pairs(entries) do names[#names + 1] = name end
    table.sort(names, function(left, right)
        local a, b = lower(NS.Title(left)), lower(NS.Title(right))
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

function NS.SetSubscribed(name, value)
    db.subscriptions[name] = value and true or nil
end

function NS.Releases(name, onlyUnread)
    local result = {}
    local archive = db.addons[name]
    if not archive then return result end
    local participant = participants[name]
    for releaseId, release in pairs(archive.releases) do
        if not onlyUnread or (participant and participant.ready
            and releaseId <= participant.current and archive.unread[releaseId]) then
            result[#result + 1] = release
        end
    end
    table.sort(result, function(a, b) return a.id > b.id end)
    return result
end

function NS.News()
    local result = {}
    for name in pairs(db.subscriptions) do
        local releases = NS.Releases(name, true)
        if #releases > 0 then result[#result + 1] = { name = name, releases = releases } end
    end
    table.sort(result, function(a, b) return a.name < b.name end)
    return result
end

function NS.MarkRead(news)
    for _, post in ipairs(news) do
        local unread = db.addons[post.name].unread
        for _, release in ipairs(post.releases) do unread[release.id] = nil end
    end
end

local function matches(release, query)
    if lower(release.version):find(query, 1, true)
        or (release.headline and lower(release.headline):find(query, 1, true)) then return true end
    for _, line in ipairs(release.lines) do
        if lower(line):find(query, 1, true) then return true end
    end
end

function NS.Search(query)
    local result = {}
    query = lower(query:match("^%s*(.-)%s*$"))
    if query == "" then return result end
    for _, name in ipairs(NS.Catalog()) do
        local addonMatch = lower(name):find(query, 1, true) or lower(NS.Title(name)):find(query, 1, true)
        for _, release in ipairs(NS.Releases(name)) do
            if addonMatch or matches(release, query) then
                result[#result + 1] = { name = name, release = release }
            end
        end
    end
    return result
end