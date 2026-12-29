local _, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local state = UI.state

function UI.searchBox(parent, key, width)
    local box = CreateFrame("EditBox", nil, parent, "SearchBoxTemplate")
    box:SetSize(width, 24)
    box:SetMaxLetters(100)
    box:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    local revision = 0
    box:HookScript("OnTextChanged", function(self)
        revision = revision + 1
        local request = revision
        state[key] = self:GetText()
        if not self:IsShown() then return end

        -- Keep the previous rows visible during debounce, but never let a
        -- click combine their old destination with the new search text.
        local w = UI.window
        local c = w.content
        if key == "query" and state.view == "search" then
            for i = 1, c.buttonCount do c.buttons[i]:SetEnabled(false) end
            w.previous:SetEnabled(false)
            w.next:SetEnabled(false)
        elseif key == "catalogQuery" and state.view == "catalog" and not state.addon then
            w.catalogList = nil
            for i = 1, c.cardCount do
                c.cards[i]:SetEnabled(false)
                c.cards[i].star:SetEnabled(false)
            end
        else
            return
        end
        state.page = 1
        C_Timer.After(0.18, function()
            if request ~= revision or not self:IsShown() then return end
            UI.refresh(true)
        end)
    end)
    return box
end

local function change(key, value)
    state.filters[key] = value
    state.page = 1
    UI.refresh(true)
end

local function dropdown(w, key, label, width, x, y, populate)
    local menu = UI.dropdown(w, width, label, function(_, root)
        local function choice(text, value)
            root:CreateRadio(text, function() return state.filters[key] == value end,
                function() change(key, value) end)
        end
        choice(label, nil)
        populate(choice)
    end, 330)
    menu:SetPoint("TOPLEFT", x, y)
    w.dropdowns[key] = menu
    w.searchControls[#w.searchControls+1] = menu
    return menu
end

function UI.resetSearch()
    NS.searchCache = nil
    local w = UI.window
    UI.hideGamepadMenu(w)
    state.query, state.filters, state.page = "", {}, 1
    w.search:SetText("")
    -- Dropdowns cache their selected label, including names from the previous archive.
    for _, menu in pairs(w.dropdowns) do menu:GenerateMenu() end
end

function UI.createSearch(w)
    w.search = UI.searchBox(w, "query", 255)
    w.search:SetPoint("TOPLEFT", 76, -48)
    w.searchControls, w.dropdowns = {w.search}, {}
    dropdown(w, "addon", L("All addons"), 216, 350, -46, function(choice)
        for _, name in ipairs(NS.Catalog()) do choice(safe(NS.Title(name)), name) end
    end)
    dropdown(w, "category", L("All categories"), 170, 573, -46, function(choice)
        for i = 3, #UI.categories do choice(UI.categories[i][2], UI.categories[i][1]) end
    end)
    dropdown(w, "sort", L("Addon name"), 146, 750, -46, function(choice) choice(L("Date"),"date") end)
    dropdown(w, "kind", L("All changes"), 190, 70, -82, function(choice)
        for _, key in ipairs(NS.ChangeTypes) do choice(L(NS.Changes[key].label),key) end
    end)
    local function filter(key, text, x)
        local check = UI.check(w, text, function(value) change(key, value) end)
        check:SetPoint("TOPLEFT", x, -81)
        w.searchControls[#w.searchControls+1] = check
        return check
    end
    w.onlySubscribed = filter("subscribed", L("Subscribed"), 283)
    w.onlyUnread = filter("unread", L("Unread"), 437)
    local reset = UI.button(w, 150, function()
        UI.resetSearch()
        UI.refresh(true)
    end, L("Reset"))
    reset:SetPoint("TOPLEFT", 745, -83)
    w.searchControls[#w.searchControls+1] = reset
end

-- A single transient result set survives paging, resize and Back. Archive
-- changes clear it synchronously, before the next deferred UI refresh.
local function searchResults(query, f)
    local last = NS.searchCache
    if last and last.query == query and last.addon == f.addon and last.category == f.category
        and last.subscribed == f.subscribed and last.unread == f.unread
        and last.kind == f.kind and last.sort == f.sort then return last.results end
    local results = NS.Search(query, f)
    NS.searchCache = {query=query, addon=f.addon, category=f.category, kind=f.kind,
        subscribed=f.subscribed, unread=f.unread, sort=f.sort, results=results}
    return results
end

function UI.drawSearch()
    local w, f = UI.window, state.filters
    w.onlySubscribed:SetChecked(f.subscribed == true)
    w.onlyUnread:SetChecked(f.unread == true)
    local query = NS.Query(state.query)
    if not NS.HasSearch(query, f) then
        NS.searchCache = nil
        UI.text(L("Search by addon, version, headline or text, or choose a filter."))
        return
    end
    local results = searchResults(query, f)
    UI.text(L("Results: %d", #results), "title")
    if #results == 0 then UI.text(L("No matching releases.")) end
    UI.paginate(results, 20, function(hit)
        local title = NS.Highlight(NS.Title(hit.name), query) .. "  ·  " .. UI.releaseTitle(hit.release,query)
        if hit.release.date then title = title .. "  ·  " .. safe(hit.release.date) end
        UI.link(title, function()
            UI.navigate("catalog", hit.name, hit.release)
        end, hit.matchLine and NS.Highlight(hit.matchLine, query, true))
    end)
end
