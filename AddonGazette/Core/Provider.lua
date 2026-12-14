-- Validate and normalize all provider data before it reaches SavedVariables.
local _, NS = ...

local MAX_RELEASES, MAX_LINES, MAX_BYTES = 256, 192, 512 * 1024
local MAX_ID = 2147483647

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
        if not id(key) then return end
        if key > limit then return nil, key end
        count = count + 1
        if key > max then max = key end
    end
    if count == max then return count end
end

NS.BlockFonts = { game = "GameFontHighlight", quest = "QuestFont", chat = "ChatFontNormal" }
NS.BlockAlignment = { left = "LEFT", center = "CENTER", right = "RIGHT" }

local function copyBlock(name, value)
    if not plain(value) or not text(value.text, 2048) then return nil, "text" end
    local align, color, size, font = value.align, value.color, value.size, value.font
    local underline, italic, italicFont = value.underline, value.italic, value.italicFont
    if align ~= nil and (type(align) ~= "string" or not NS.BlockAlignment[align]) then return nil, "align" end
    if color ~= nil and (not text(color, 7) or not color:match("^#%x%x%x%x%x%x$")) then return nil, "color" end
    if size ~= nil and (not id(size) or size < 10 or size > 28) then return nil, "size" end
    if font ~= nil and (type(font) ~= "string" or not NS.BlockFonts[font]) then return nil, "font" end
    if underline ~= nil and type(underline) ~= "boolean" then return nil, "underline" end
    if italic ~= nil and type(italic) ~= "boolean" then return nil, "italic" end

    if italic or italicFont ~= nil then
        if not italic or not text(italicFont, 160)
            or not italicFont:lower():match("^[%w_%-][%w_ ./%-]*%.ttf$")
            or italicFont:find("..", 1, true) or italicFont:find("//", 1, true) then return nil, "italicFont" end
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

-- The first six types follow Keep a Changelog 1.1.0 (https://keepachangelog.com/en/1.1.0/).
-- Gazette adds "important" for player alerts.
NS.ChangeTypes = {"added", "changed", "deprecated", "removed", "fixed", "security", "important"}
NS.Changes = {
    added = {label="Added", symbol="+", color="#70DD70"},
    changed = {label="Changed", symbol="›", color="#70C5FF"},
    deprecated = {label="Deprecated", symbol="~", color="#FFC76A"},
    removed = {label="Removed", symbol="−", color="#FF9282"},
    security = {label="Security", symbol="!", color="#EDAAFF"},
    fixed = {label="Fixed", symbol="•", color="#FFD100"},
    important = {label="Important", symbol="!", color="#FF8080"},
}

-- Old saved records and migrated snapshots can still carry these spellings.
NS.ChangeAliases = {new="added", improved="changed"}
for old, kind in pairs(NS.ChangeAliases) do NS.Changes[old] = NS.Changes[kind] end

-- Keep the original v1 detail strings. Issues contain only bounded metadata,
-- never a provider table, callback, exception or arbitrary player text.
local function problem(detail, code, path, releaseId, limit, actual, allowed)
    return nil, detail, {code=code, path=path, releaseId=releaseId,
        limit=limit, actual=actual, allowed=allowed}
end

local function arrayProblem(detail, path, releaseId, limit, excess)
    if excess then return problem(detail, "too_many_entries", path, releaseId, limit, excess) end
    return problem(detail, "expected_dense_array", path, releaseId)
end

local function validLocale(locale)
    return text(locale, 4) and locale:match("^%l%l%u%u$") ~= nil
end

local function copyBatch(name, result, after, current, version, locale, retained)
    local count, excess = countArray(result, MAX_RELEASES)
    if not count or count == 0 then return arrayProblem("batch", "releases", nil, MAX_RELEASES, excess) end
    local releases, bytes, installedIndex = {}, 0
    for index = 1, count do
        local source = result[index]
        local detail, path = "release[" .. index .. "]", "releases[" .. index .. "]"
        if not plain(source) then return problem(detail, "expected_table", path) end
        local key = source.id
        if not id(key) then return problem(detail, "invalid_id", path .. ".id") end
        if key <= (after or 0) or key > current then return problem(detail, "id_out_of_range", path .. ".id", key) end
        if releases[key] then return problem(detail, "duplicate_id", path .. ".id", key) end
        if source.yanked ~= nil and type(source.yanked) ~= "boolean" then
            return problem("yanked", "invalid_yanked", path .. ".yanked", key)
        end
        if key == current and source.yanked then
            return problem("yanked", "yanked_current", path .. ".yanked", key)
        end
        if key == current then installedIndex = index end
        for field, limit in pairs({version=80, date=48, headline=240}) do
            local value = source[field]
            if (field == "version" or value ~= nil) and not text(value, limit) then
                return problem(detail, "invalid_text", path .. "." .. field, key, limit,
                    type(value) == "string" and #value or nil)
            end
        end
        if source.locale ~= nil and not validLocale(source.locale) then
            return problem(detail, "invalid_locale", path .. ".locale", key)
        end
        if retained and retained[key] and retained[key].version ~= source.version then
            return problem("currentVersion", "version_mismatch", path .. ".version", key)
        end
        local release = {
            id = key, version = source.version, date = source.date, yanked = source.yanked or nil,
            locale = source.locale or locale,
            -- An explicit fallback can differ from the requested translation.
            requestedLocale = source.locale and source.locale ~= locale and locale or nil,
            headline = source.headline, lines = {},
        }
        local format = source.changes ~= nil and "changes" or source.blocks ~= nil and "blocks"
            or source.markdown ~= nil and "markdown" or "lines"
        local content = source[format]
        path = path .. "." .. format
        if format == "markdown" then
            if type(content) ~= "string" then return problem(format, "invalid_markdown", path, key) end
            bytes = bytes + #content
            if bytes > MAX_BYTES then return problem("size", "batch_too_large", path, key, MAX_BYTES, bytes) end
            if not parseMarkdown(content, release) then return problem(format, "invalid_markdown", path, key) end
        else
            if format == "blocks" then release.blocks = {} end
            if format == "changes" then release.kinds = {} end
            local lines, overflow = countArray(content, MAX_LINES)
            if not lines or lines == 0 then return arrayProblem(format, path, key, MAX_LINES, overflow) end
            for line = 1, lines do
                local value = content[line]
                local suffix = "[" .. line .. "]"
                if format == "blocks" then
                    local style, field = copyBlock(name, value)
                    if not style then return problem("blocks" .. suffix, "invalid_block", path .. suffix .. "." .. field, key) end
                    release.blocks[line], value = style, value.text
                elseif format == "changes" then
                    if not plain(value) or type(value.type) ~= "string" or not NS.Changes[value.type] then
                        return problem("changes" .. suffix, "unknown_change_type", path .. suffix .. ".type",
                            key, nil, nil, {unpack(NS.ChangeTypes)})
                    end
                    release.kinds[line], value = NS.ChangeAliases[value.type] or value.type, value.text
                end
                if not text(value, 2048) then
                    return problem(format .. suffix, "invalid_text", path .. suffix .. (format == "lines" and "" or ".text"),
                        key, 2048, type(value) == "string" and #value or nil)
                end
                bytes = bytes + #value
                if bytes > MAX_BYTES then return problem("size", "batch_too_large", path .. suffix, key, MAX_BYTES, bytes) end
                release.lines[line] = value
            end
        end
        releases[key] = release
    end
    if not installedIndex then return problem("currentVersion", "missing_current", "releases", current) end
    if releases[current].version ~= version then
        return problem("currentVersion", "version_mismatch", "releases[" .. installedIndex .. "].version", current)
    end
    return releases
end

local categories = { quests = true, combat = true, interface = true, utility = true, other = true }

local function copyProfile(profile)
    if not plain(profile) then return nil, {code="expected_table",path="profile"} end
    for field, limit in pairs({title=96, author=96, description=240}) do
        if profile[field] ~= nil and not text(profile[field], limit) then
            return nil, {code="invalid_text", path="profile." .. field, limit=limit}
        end
    end
    if profile.refreshLocale ~= nil and type(profile.refreshLocale) ~= "boolean" then
        return nil, {code="expected_boolean",path="profile.refreshLocale"}
    end
    if (profile.locale ~= nil or profile.refreshLocale) and not validLocale(profile.locale) then
        return nil, {code="invalid_locale",path="profile.locale"}
    end
    if profile.category ~= nil and (type(profile.category) ~= "string" or not categories[profile.category]) then
        return nil, {code="unknown_category",path="profile.category",allowed={"quests","combat","interface","utility","other"}}
    end
    local logo = profile.logo
    if logo ~= nil and not id(logo) then
        if not text(logo, 160) or logo:find("..", 1, true) or logo:find("//", 1, true) then
            return nil, {code="invalid_logo",path="profile.logo"}
        end
        local path, ext = logo:lower():match("^([%w_%-][%w_ ./%-]*)%.(%w+)$")
        if not path or (ext ~= "blp" and ext ~= "tga") then
            return nil, {code="invalid_logo",path="profile.logo"}
        end
    end
    return {
        title = profile.title, description = profile.description, category = profile.category, logo = logo,
        author = profile.author, locale = profile.locale, refreshLocale = profile.refreshLocale,
    }
end

local function saveProfile(db, name, profile)
    if not profile then return end
    local logo = profile.logo
    if type(logo) == "string" then logo = "Interface/AddOns/" .. name .. "/" .. logo end
    db.profiles[name] = {
        title = profile.title, description = profile.description, category = profile.category, logo = logo,
        author = profile.author, locale = profile.locale,
    }
end

local function validName(name)
    return text(name, 128) and name:match("^!*[%w_%-]+$")
end

local function relativePath(name, path)
    local prefix = "Interface/AddOns/" .. name .. "/"
    if text(path, #prefix + 160) and path:sub(1, #prefix) == prefix then return path:sub(#prefix + 1) end
end

local function validProfile(name, profile)
    if not plain(profile) then return false end
    if type(profile.logo) ~= "string" then return copyProfile(profile) end
    local logo = relativePath(name, profile.logo)
    return logo and copyProfile({title=profile.title, description=profile.description, category=profile.category,
        author=profile.author, locale=profile.locale, logo=logo})
end

local function validRelease(name, key, release)
    if not id(key) or not plain(release) or release.id ~= key or not text(release.version, 80)
        or (release.headline ~= nil and not text(release.headline, 240))
        or (release.date ~= nil and not text(release.date, 48)) then return false end
    if release.yanked ~= true then release.yanked = nil end
    if not validLocale(release.locale) then release.locale = nil end
    if not release.locale or not validLocale(release.requestedLocale) then release.requestedLocale = nil end
    if not text(release.importedOn, 10) then release.importedOn = nil end
    local count = countArray(release.lines, MAX_LINES)
    if not count or count == 0 then return false end
    for _, line in ipairs(release.lines) do
        if not text(line, 2048) then return false end
    end
    -- Formatting is optional. Fall back to the stored plain text if damaged.
    if release.kinds ~= nil then
        if countArray(release.kinds, MAX_LINES) ~= count then release.kinds = nil end
        for index, kind in ipairs(release.kinds or {}) do
            if type(kind) ~= "string" or not NS.Changes[kind] then release.kinds = nil; break end
            release.kinds[index] = NS.ChangeAliases[kind] or kind
        end
    end
    if release.blocks ~= nil then
        if countArray(release.blocks, MAX_LINES) ~= count then release.blocks = nil end
        for index, block in ipairs(release.blocks or {}) do
            if not plain(block) or (block.markdown ~= nil and not text(block.markdown, 2048))
                or not copyBlock(name, {
                    text = release.lines[index], size = block.size, font = block.font, align = block.align,
                    color = block.color, underline = block.underline, italic = block.italicFont ~= nil,
                    italicFont = relativePath(name, block.italicFont),
                }) then
                release.blocks = nil
                break
            end
        end
    end
    return true
end

function NS.SafeText(value)
    return (value:gsub("|", "||"))
end

function NS.MarkdownText(value)
    return (NS.SafeText(value):gsub(EMPHASIS, "|cffffd100%1|r"))
end

NS.Provider = {
    plain=plain, countArray=countArray, id=id, text=text, validName=validName, validRelease=validRelease, validProfile=validProfile,
    copyBatch=copyBatch, copyProfile=copyProfile, saveProfile=saveProfile,
}
