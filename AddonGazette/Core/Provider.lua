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

NS.Changes = {
    new = {label="New", symbol="+", color="#70DD70"},
    improved = {label="Improved", symbol="›", color="#70C5FF"},
    fixed = {label="Fixed", symbol="•", color="#FFD100"},
    important = {label="Important", symbol="!", color="#FF8080"},
}

local function copyBatch(name, result, after, current, version)
    local count = countArray(result, MAX_RELEASES)
    if not count or count == 0 then return nil, "batch" end
    local releases, bytes = {}, 0
    for index = 1, count do
        local source = result[index]
        if not plain(source) or not id(source.id) or source.id <= (after or 0)
            or source.id > current or releases[source.id] or not text(source.version, 80)
            or (source.date ~= nil and not text(source.date, 48))
            or (source.headline ~= nil and not text(source.headline, 240)) then
            return nil, "release[" .. index .. "]"
        end
        local release = {
            id = source.id, version = source.version, date = source.date,
            headline = source.headline, lines = {},
        }
        local format = source.changes ~= nil and "changes" or source.blocks ~= nil and "blocks"
            or source.markdown ~= nil and "markdown" or "lines"
        local content = source[format]
        if format == "markdown" then
            if type(content) ~= "string" then return nil, "markdown" end
            bytes = bytes + #content
            if bytes > MAX_BYTES then return nil, "size" end
            if not parseMarkdown(content, release) then return nil, "markdown" end
        else
            if format == "blocks" then release.blocks = {} end
            if format == "changes" then release.kinds = {} end
            local lines = countArray(content, MAX_LINES)
            if not lines or lines == 0 then return nil, format end
            for line = 1, lines do
                local value = content[line]
                if format == "blocks" then
                    local style = copyBlock(name, value)
                    if not style then return nil, "blocks[" .. line .. "]" end
                    release.blocks[line], value = style, value.text
                elseif format == "changes" then
                    if not plain(value) or type(value.type) ~= "string" or not NS.Changes[value.type] then
                        return nil, "changes[" .. line .. "]"
                    end
                    release.kinds[line], value = value.type, value.text
                end
                if not text(value, 2048) then return nil, format .. "[" .. line .. "]" end
                bytes = bytes + #value
                if bytes > MAX_BYTES then return nil, "size" end
                release.lines[line] = value
            end
        end
        releases[release.id] = release
    end
    if not releases[current] or releases[current].version ~= version then return nil, "currentVersion" end
    return releases
end

local categories = { quests = true, combat = true, interface = true, utility = true, other = true }

local function copyProfile(profile)
    if not plain(profile)
        or (profile.title ~= nil and not text(profile.title, 96))
        or (profile.author ~= nil and not text(profile.author, 96))
        or (profile.locale ~= nil and (not text(profile.locale, 4) or not profile.locale:match("^%l%l%u%u$")))
        or (profile.description ~= nil and not text(profile.description, 240))
        or (profile.category ~= nil and (type(profile.category) ~= "string" or not categories[profile.category])) then return end
    local logo = profile.logo
    if logo ~= nil and not id(logo) then
        if not text(logo, 160) or logo:find("..", 1, true) or logo:find("//", 1, true) then return end
        local path, ext = logo:lower():match("^([%w_%-][%w_ ./%-]*)%.(%w+)$")
        if not path or (ext ~= "blp" and ext ~= "tga") then return end
    end
    return {
        title = profile.title, description = profile.description, category = profile.category, logo = logo,
        author = profile.author, locale = profile.locale,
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
    return text(name, 128) and name:match("^[%w_%-]+$")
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
    if not text(release.importedOn, 10) then release.importedOn = nil end
    local count = countArray(release.lines, MAX_LINES)
    if not count or count == 0 then return false end
    for _, line in ipairs(release.lines) do
        if not text(line, 2048) then return false end
    end
    -- Formatting is optional. Fall back to the stored plain text if damaged.
    if release.kinds ~= nil then
        if countArray(release.kinds, MAX_LINES) ~= count then release.kinds = nil end
        for _, kind in ipairs(release.kinds or {}) do
            if type(kind) ~= "string" or not NS.Changes[kind] then release.kinds = nil; break end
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
    plain=plain, id=id, text=text, validName=validName, validRelease=validRelease, validProfile=validProfile,
    copyBatch=copyBatch, copyProfile=copyProfile, saveProfile=saveProfile,
}
