local _, NS = ...

-- string.lower depends on the system locale and can change UTF-8 lead
-- bytes. Both mappings preserve the byte offsets used for highlights.
local ascii, latin1 = {}, {}
for byte = 65, 90 do ascii[string.char(byte)] = string.char(byte + 32) end
-- Latin-1 À through Þ share a lead byte. Skip the multiplication sign.
for byte = 128, 158 do
    if byte ~= 151 then latin1[string.char(195, byte)] = string.char(195, byte + 32) end
end

function NS.Fold(value)
    return (value:gsub("[A-Z]", ascii):gsub("\195[\128-\158]", latin1))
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
            labels[key] = query == key or query == NS.Fold(translate(NS.Changes[key].label))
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
