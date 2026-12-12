local _, NS = ...
local UI, L = NS.UI, NS.L
local state = UI.state

local function welcome()
    local names = NS.Catalog()
    UI.text(L("Welcome to Addon Gazette!"), "heading")
    local actions = {}
    if #names > 0 then
        UI.text(L("Follow the addons you use and read their updates here."))
        UI.text(L("Participating addons found: %d", #names), "title")
        actions[#actions+1] = {L("Subscribe to all"), 190, function()
            for _, name in ipairs(names) do NS.SetSubscribed(name, true) end
            NS.DB.welcomed = true
            UI.refresh(true)
        end}
        actions[#actions+1] = {L("Choose addons"), 190, function()
            NS.DB.welcomed = true
            UI.navigate("catalog")
        end}
    else
        UI.text(L("Only addons that publish notes to Gazette appear here. Try the demo to explore sample updates."))
    end
    actions[#actions+1] = {L("Try the demo"), 165, function()
        NS.ShowDemo(true)
        NS.Open("catalog")
    end}
    UI.actions(actions)
end

local function confirm(posts)
    if #posts == 0 then return end
    state.undo = posts
    NS.MarkRead(posts)
    UI.refresh(true)
end

local function drawItem(item)
    local name, release = item.name, item.release
    local key = name .. ":" .. release.id
    local expanded = state.expanded[key]
    if expanded == nil then expanded = not NS.DB.collapse end
    if UI.window.content.logoCount > 0 then UI.divider() end
    UI.heading(name, true)
    UI.release(release, not expanded)
    local single = {name=name, releases={release}}
    if expanded then
        local displayed = UI.window.displayedNews
        displayed[#displayed+1] = single
    end
    local actions = {
        {L(expanded and "Collapse" or "Expand"), 128, function()
            state.expanded[key] = not expanded
            UI.refresh()
        end},
        {L("Version history"), 158, function() UI.navigate("catalog",name) end},
        {L("Mark as read"), 194, function() confirm({single}) end},
    }
    -- This separate command explicitly applies to the whole addon, even
    -- when the player chose to show only its most recent unread release.
    if #item.group.releases > 1 then
        actions[#actions+1] = {L("Mark all for this addon as read (%d)", #item.group.releases), 318,
            function() confirm({item.group}) end}
    end
    UI.actions(actions)
end

function UI.drawNews()
    local w = UI.window
    w.displayedNews = {}
    if not NS.IsDemo() and not NS.DB.welcomed and not next(NS.DB.subscriptions) then
        w.headline:SetText("Addon Gazette")
        return welcome()
    end
    local items, count, addons = NS.Feed()
    w.headline:SetText(NS.NewsCaption(count, addons))
    w.undo:SetShown(state.undo ~= nil)
    w.auto:SetShown(not NS.IsDemo())
    w.auto:SetChecked(NS.DB.autoOpen == true)
    w.latest:SetShown(not NS.IsDemo())
    w.latest:SetChecked(NS.DB.latestOnly == true)
    if count == 0 then
        UI.text(L("No unread news from your subscriptions."))
        UI.actions({{L("Manage subscriptions"), 205, function() UI.navigate("catalog") end}})
    else
        UI.paginate(items, NS.DB.pageSize, drawItem)
        w.approve:SetShown(#w.displayedNews > 0)
    end
end

function UI.createNews(w)
    w.paper = w:CreateTexture(nil, "ARTWORK")
    w.paper:SetAtlas("spellbook-Page-Right-C60")
    w.paper:SetPoint("TOPLEFT", 72, -40)
    w.paper:SetPoint("BOTTOMRIGHT", w, "TOPRIGHT", -35, -94)
    w.headline = w:CreateFontString(nil, "OVERLAY", "SystemFont_Large")
    w.headline:SetPoint("LEFT", w.paper, "LEFT", 22, 0)
    w.headline:SetTextColor(0.21, 0.11, 0.05)
    w.latest = UI.check(w, L("Latest only"), function(value)
        state.page = 1
        NS.SetOption("latestOnly",value)
    end)
    w.latest:SetPoint("TOPLEFT", 562, -51)
    w.latest.label:SetTextColor(0.2,0.12,0.06)
    w.auto = UI.check(w, L("Open at login"), function(value) NS.SetOption("autoOpen",value) end)
    w.auto:SetPoint("BOTTOMLEFT", 22, 15)
    w.approve = UI.button(w, 270, function() confirm(w.displayedNews) end, L("Mark displayed as read"))
    w.approve:SetPoint("BOTTOM", 0, 19)
    w.undo = UI.button(w, 126, function()
        for _, post in ipairs(state.undo) do
            for _, release in ipairs(post.releases) do NS.SetUnread(post.name, release.id, true) end
        end
        state.undo = nil
        UI.refresh(true)
    end, L("Undo"))
    w.undo:SetPoint("LEFT", w.approve, "RIGHT", 8, 0)
end
