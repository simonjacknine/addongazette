local addonName, NS = ...
local L = NS.L
local UI = {
    width=940, height=620, contentWidth=860, logoSize=48,
    media="Interface/AddOns/" .. addonName .. "/Media/",
    categories={
        {"subscribed", L("Subscribed"), 133471}, {"all", L("All"), 133741},
        {"quests", L("Quests & Leveling"), 134269}, {"combat", L("Combat"), 135274},
        {"interface", L("Interface"), 134063}, {"utility", L("Utilities"), 134520},
        {"other", L("Other"), 134400},
    },
    tabs={
        {key="news", label=L("Daily News"), icon="Interface/Icons/UI_Chat"},
        {key="catalog", label=L("Addon Catalog"), icon=133741},
        {key="search", label=L("Search"), icon=134441},
    },
    state={view="news", page=1, category="all", filters={}},
}
NS.UI = UI

local history = {}
local state = UI.state

-- Only detail views push entries. Switching the main tab starts a new path.
function UI.navigate(view, addon, release, versions)
    if addon then
        local previous = {}
        for key, value in pairs(state) do previous[key] = value end
        previous.scroll = UI.window.scroll:GetVerticalScroll()
        history[#history + 1] = previous
    else
        history = {}
    end
    state.highlight = state.view == "search" and release and NS.Query(state.query) or nil
    state.view, state.addon, state.releaseId = view, addon, release and release.id
    state.folded = nil
    state.page, state.versions, state.scroll = 1, versions, nil
    UI.window.search:ClearFocus()
    UI.window.catalogSearch:ClearFocus()
    UI.refresh(true)
end

function UI.reset()
    state.category, state.news = "all", nil
    state.highlight, state.catalogQuery = nil, nil
    UI.window.catalogSearch:SetText("")
    UI.resetSearch()
end

-- Cleanup can run with the detail open, hidden or lower in the Back stack.
function UI.back()
    local previous
    repeat
        previous = table.remove(history)
        if not previous then return UI.navigate("catalog") end
    until not previous.releaseId or NS.GetRelease(previous.addon, previous.releaseId)
    for key in pairs(state) do state[key] = nil end
    for key, value in pairs(previous) do state[key] = value end
    UI.refresh()
    if state.view ~= "news" then UI.window.scroll:SetVerticalScroll(state.scroll or 0) end
    state.scroll = nil
end

function UI.toggleVersions()
    if state.versions and not state.releaseId and history[#history].releaseId then
        -- A search hit can go straight to the overview. Allow browsing the
        -- full history too, while keeping Back pointed at the original hit.
        state.versions, state.page, state.folded = nil, 1, nil
        UI.refresh(true)
    elseif state.versions then
        UI.back()
    else
        UI.navigate("catalog", state.addon, nil, true)
    end
end

function UI.paginate(entries, size, draw)
    local w = UI.window
    local pages = math.max(1, math.ceil(#entries / size))
    state.page = math.max(1, math.min(pages, state.page))
    w.previous:SetShown(pages > 1)
    w.next:SetShown(pages > 1)
    w.previous:SetEnabled(state.page > 1)
    w.next:SetEnabled(state.page < pages)
    w.page:SetShown(pages > 1)
    w.page:SetText(("%d / %d"):format(state.page, pages))
    for index = (state.page - 1) * size + 1, math.min(#entries, state.page * size) do
        draw(entries[index])
    end
    return state.page < pages
end

function UI.changePage(delta)
    state.page = state.page + delta
    UI.refresh(true)
end

function UI.subscribe(name)
    NS.SetSubscribed(name, not NS.IsSubscribed(name))
    if not NS.IsDemo() then NS.DB.welcomed = true end
    UI.refresh()
end
