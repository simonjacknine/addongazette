local _, NS = ...

-- Locale-independent folding. Only same-length mappings are safe because
-- highlights slice the original string using offsets in the folded one.
local ascii, pairsByLetter = {}, {}
for byte = 65, 90 do ascii[string.char(byte)] = string.char(byte + 32) end
local function utf8Pair(code)
    return string.char(192 + math.floor(code / 64), 128 + code % 64)
end
local function lowerRange(first, last, delta, step)
    for code = first, last, step or 1 do
        pairsByLetter[utf8Pair(code)] = utf8Pair(code + delta)
    end
end
-- Latin-1 (excluding ×), Latin Extended-A, Greek and Cyrillic.
lowerRange(0xC0, 0xD6, 32)
lowerRange(0xD8, 0xDE, 32)
lowerRange(0x100, 0x12E, 1, 2)
lowerRange(0x132, 0x136, 1, 2)
lowerRange(0x139, 0x147, 1, 2)
lowerRange(0x14A, 0x176, 1, 2)
lowerRange(0x179, 0x17D, 1, 2)
lowerRange(0x391, 0x3A1, 32)
lowerRange(0x3A3, 0x3AB, 32)
lowerRange(0x400, 0x40F, 80)
lowerRange(0x410, 0x42F, 32)
lowerRange(0x490, 0x490, 1)
pairsByLetter["Ÿ"], pairsByLetter["ς"] = "ÿ", "σ"
for upper, lower in ("ΆάΈέΉήΊίΌόΎύΏώ"):gmatch("(..)(..)") do pairsByLetter[upper] = lower end

function NS.Fold(value)
    local folded = value:gsub("[A-Z]", ascii)
    if not folded:find("[\195-\197\206-\210]") then return folded end
    return (folded:gsub("[\195-\197\206-\210][\128-\191]", pairsByLetter))
end

function NS.ChangeLabel(kind)
    if kind == NS.Changes.added and GetLocale() == "deDE" then return NS.L("New") end
    return NS.L(kind.label)
end

function NS.Query(value)
    return NS.Fold((value or ""):match("^%s*(.-)%s*$"))
end

local function find(value, query)
    return NS.Fold(value):find(query, 1, true)
end

-- Highlight literal matches only. Escape each provider fragment before
-- inserting our own color codes and keep snippet edges on UTF-8 boundaries.
function NS.Highlight(value, query, excerpt)
    local safe = NS.SafeText
    if not excerpt and (not query or query == "") then return safe(value) end
    local folded = NS.Fold(value)
    local first, last
    if query and query ~= "" then first, last = folded:find(query, 1, true) end
    if not first and not excerpt then return safe(value) end
    local start, finish, parts = 1, #value, {}
    if excerpt then
        start, finish = math.max(1, (first or 1)-55), math.min(#value, (last or 55)+85)
        while start > 1 and value:byte(start) >= 128 and value:byte(start) < 192 do start = start-1 end
        while finish < #value and value:byte(finish+1) >= 128 and value:byte(finish+1) < 192 do finish = finish+1 end
        if start > 1 then parts[1] = "…" end
    end
    -- Bound color markup when a one-character search repeats in long notes.
    local highlights = 0
    while first and last <= finish and highlights < 40 do
        highlights = highlights + 1
        parts[#parts+1] = safe(value:sub(start, first-1))
        parts[#parts+1] = "|cff70dd70" .. safe(value:sub(first,last)) .. "|r"
        start = last+1
        first, last = folded:find(query, start, true)
    end
    parts[#parts+1] = safe(value:sub(start,finish))
    if finish < #value then parts[#parts+1] = "…" end
    return table.concat(parts)
end

local function matchRelease(release, query, addonMatch, kind, labels)
    local header = addonMatch or find(release.version, query)
        or (release.headline and find(release.headline, query))
        or (release.yanked and (query == "yanked" or labels.withdrawn))
    if not kind and header then return true end
    for i, line in ipairs(release.lines) do
        local key = release.kinds and release.kinds[i]
        key = NS.ChangeAliases[key] or key
        if not kind or key == kind then
            if header or labels[key] or find(line, query) then return true, line end
        end
    end
end

function NS.HasSearch(query, filters)
    return query ~= "" or filters.category or filters.addon or filters.subscribed or filters.unread or filters.kind
end

function NS.Search(value, filters)
    local result, f = {}, filters or {}
    local query = NS.Query(value)
    if not NS.HasSearch(query, f) then return result end
    local labels = {}
    if query ~= "" then
        local translate = NS.L or function(s) return s end
        labels.withdrawn = query == NS.Fold(translate("Withdrawn"))
        for _, key in ipairs(NS.ChangeTypes) do
            local kind = NS.Changes[key]
            labels[key] = query == key or query == NS.Fold(translate(kind.label))
                or query == NS.Fold(NS.ChangeLabel(kind))
        end
    end
    local kind = NS.ChangeAliases[f.kind] or f.kind
    for _, name in ipairs(NS.Catalog()) do
        local profile = NS.Profile(name)
        if (not f.addon or f.addon == name) and (not f.subscribed or NS.IsSubscribed(name))
            and (not f.category or f.category == (profile and profile.category or "other")) then
            local addonMatch = query == "" or find(name, query) or find(NS.Title(name), query)
            for _, release in ipairs(NS.Releases(name)) do
                if not f.unread or NS.IsUnread(name, release.id) then
                    local match, line = matchRelease(release, query, addonMatch, kind, labels)
                    if match then
                        result[#result+1] = {
                            name = name, release = release,
                            matchLine = line,
                        }
                    end
                end
            end
        end
    end
    if f.sort == "date" then NS.SortByDate(result) end
    return result
end
