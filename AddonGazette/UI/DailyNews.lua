local _, NS = ...
local UI, L = NS.UI, NS.L
local state = UI.state

local function welcome()
    local names = NS.Catalog()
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

-- Choose the layout once on opening. Reading past a threshold must never
-- expand unrelated groups in the middle of a reading session.
local function newView(total)
    local layout = NS.DB.newsLayout
    local mode = layout
    if mode == "automatic" then
        if total <= 5 then mode = "latest"
        elseif total <= 15 then mode = "first"
        else mode = "collapsed" end
    end
    return {layout=layout, mode=mode, addons={}}
end

local function setAll(mode)
    local view = state.news
    view.mode, view.addons = mode, {}
    UI.refresh()
end

local function mark(groups)
    state.news.undoAnchor = UI.newsPosition() or false
    NS.MarkRead(groups, true)
    UI.refresh()
end

local function toggle(row)
    local flags = row.flags
    if row.kind == "group" then flags.open = not flags.open
    elseif row.kind == "earlier" then flags.earlier = not flags.earlier
    else flags.versions[row.release.id] = not row.expanded end
    UI.refresh()
end

local function makeFold(c)
    local template = "ExpandBarTemplate"
    local button = CreateFrame("Button", nil, c, UI.hasTemplate(template) and template or nil)
    -- Route arrow clicks through the same revision check as the entire row.
    if button.ExpandButton and button.ExpandButton.SetExpandedState then
        button.ExpandButton:EnableMouse(false)
        button.ExpandButton:SetSize(24, 24)
    else
        if button.ExpandButton then button.ExpandButton:Hide() end
        local background = button:CreateTexture(nil, "BACKGROUND")
        background:SetAllPoints()
        background:SetColorTexture(0.25, 0.30, 0.33, 0.55)
        button.indicator = button:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
        button.indicator:SetPoint("RIGHT", -16, 0)
    end
    UI.setPageClick(button, function(self) self.activate() end)
    local highlight = button:CreateTexture(nil, "HIGHLIGHT")
    highlight:SetTexture("Interface/Buttons/UI-Listbox-Highlight2")
    highlight:SetBlendMode("ADD")
    highlight:SetAlpha(0.35)
    highlight:SetAllPoints()
    button.logo = button:CreateTexture(nil, "ARTWORK")
    button.logo:SetPoint("LEFT", 6, 0)
    button.logo:SetSize(UI.logoSize, UI.logoSize)
    local function label(font)
        local text = button:CreateFontString(nil, "ARTWORK", font)
        text:SetJustifyH("LEFT")
        text:SetWordWrap(false)
        return text
    end
    button.title = label("GameFontNormalLarge")
    button.detail = label("GameFontHighlightSmall")
    button.count = label("GameFontHighlight")
    button.count:SetTextColor(0.44, 0.87, 0.44)
    button.count:SetPoint("RIGHT", -52, 0)
    button:HookScript("OnEnter", function(self)
        if self.title:IsTruncated() or self.detail:IsTruncated() then
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(self.title:GetText())
            GameTooltip:AddLine(self.detail:GetText(), 1, 1, 1, true)
            GameTooltip:Show()
        end
    end)
    button:HookScript("OnLeave", function(self)
        if GameTooltip:IsOwned(self) then GameTooltip:Hide() end
    end)
    return button
end

local function metadata(release)
    local date = release.date or release.importedOn
    local text = date and NS.SafeText(date) or ""
    if release.locale then text = text == "" and release.locale or text .. "  ·  " .. release.locale end
    return text
end

local function drawFold(row)
    local c, group, release = UI.window.content, row.group, row.release
    local primary = row.kind == "group"
    c.foldCount = c.foldCount + 1
    local button = c.folds[c.foldCount] or makeFold(c)
    c.folds[c.foldCount] = button
    if GameTooltip:IsOwned(button) then GameTooltip:Hide() end
    local inset = primary and 0 or 20
    local top = c.offset
    if primary and row.index > 1 then UI.divider() end
    button:SetSize(UI.contentWidth - inset, primary and 56 or 32)
    button:SetPoint("TOPLEFT", c, "TOPLEFT", inset, -top - (primary and 9 or 0))
    if button.indicator then button.indicator:SetText(row.expanded and "-" or "+")
    else button.ExpandButton:SetExpandedState(row.expanded) end
    button.activate = function() toggle(row) end
    button.logo:SetShown(primary)
    button.count:SetShown(primary)
    local title, detail = button.title, button.detail
    title:ClearAllPoints()
    detail:ClearAllPoints()
    title:SetFontObject(primary and "GameFontNormalLarge" or "GameFontNormal")
    if primary then
        UI.setLogo(button.logo, group.name)
        title:SetText(NS.SafeText(NS.Title(group.name)))
        title:SetPoint("LEFT", 66, 10)
        title:SetWidth(UI.contentWidth - 296)
        local info = metadata(release)
        detail:SetText(NS.SafeText(release.version) .. (info ~= "" and "  ·  " .. info or ""))
        detail:SetPoint("LEFT", 66, -11)
        detail:SetWidth(UI.contentWidth - 296)
        button.count:SetText(L("%d unread", #group.releases))
    else
        title:SetPoint("LEFT", 10, 0)
        title:SetWidth(UI.contentWidth - 300)
        detail:SetPoint("RIGHT", -52, 0)
        detail:SetWidth(198)
        if row.kind == "earlier" then
            local earlier = #group.releases - 1
            title:SetText(row.expanded and L("Hide earlier updates") or
                (earlier == 1 and L("Show 1 earlier update") or L("Show %d earlier updates", earlier)))
            detail:SetText("")
        else
            title:SetText(row.expanded and NS.SafeText(release.version) or UI.releaseTitle(release))
            detail:SetText(metadata(release))
        end
    end
    button:Show()
end

local function drawBody(row)
    local group, release = row.group, row.release
    local name = group.name
    if release.headline then UI.text(NS.SafeText(release.headline), "version") end
    UI.releaseBody(release)
    local actions = {
        {L("Mark as read"), 194, function() mark({{name=name, releases={release}}}) end},
    }
    if release == group.release then
        actions[2] = {L("Version history"), 166, function() UI.navigate("catalog", name) end}
        if #group.releases > 1 then
            actions[3] = {L("Mark all %d for this addon as read", #group.releases), 350,
                function() mark({group}) end}
        end
    end
    UI.actions(actions)
end

local function drawRow(row)
    if row.body then drawBody(row) else drawFold(row) end
end

local function populate(list)
    local view, rows = list.view, list.rows
    local all, any = true, false
    for index, group in ipairs(list.groups) do
        local name, releases = group.name, group.releases
        local flags = view.addons[name]
        if not flags then
            local expand = view.mode == "all"
            flags = {open=expand or view.mode == "latest" or (view.mode == "first" and index == 1),
                earlier=expand, versions={}}
            view.addons[name] = flags
        end
        local function fold(key, kind, release, expanded)
            rows[#rows+1] = {key=key, kind=kind, index=index, group=group, release=release,
                flags=flags, expanded=expanded, height=kind == "group" and 70 or 36}
            if not expanded then all = false end
        end
        local function body(release)
            local height = view.heights[release] or 56 + (release.headline and 25 or 0) +
                #release.lines * (NS.DB.fontSize + (release.kinds and 10 or 7))
            rows[#rows+1] = {key=name .. ":body:" .. release.id, body=true, index=index,
                group=group, release=release, height=height}
        end
        fold(name, "group", group.release, flags.open)
        if flags.open then
            any = true
            body(group.release)
            if #releases > 1 then
                fold(name .. ":earlier", "earlier", nil, flags.earlier)
                if flags.earlier then
                    for i = 2, #releases do
                        local release = releases[i]
                        local expanded = flags.versions[release.id]
                        if expanded == nil then expanded = view.mode == "all" end
                        fold(name .. ":version:" .. release.id, "version", release, expanded)
                        if expanded then body(release) end
                    end
                end
            end
        end
    end
    UI.window.expandAll:SetEnabled(not all)
    UI.window.collapseAll:SetEnabled(any)
end

local popup = "ADDONGAZETTE_MARK_ALL"
local pending

function UI.cancelNewsConfirmation()
    if not pending then return end
    pending = nil
    StaticPopup_Hide(popup)
end

function UI.drawNews()
    local w = UI.window
    if not NS.IsDemo() and not NS.DB.welcomed and not next(NS.DB.subscriptions) then
        w.headline:SetText(L("Welcome to Addon Gazette!"))
        return welcome()
    end
    local groups, total = NS.Feed()
    w.headline:SetText(NS.NewsCaption(total, #groups))
    w.undo:SetShown(NS.CanUndo())
    w.auto:SetShown(not NS.IsDemo())
    w.auto:SetChecked(NS.DB.autoOpen == true)
    if total == 0 then
        UI.text(L("No unread news from your subscriptions."))
        UI.actions({{L("Manage subscriptions"), 205, function() UI.navigate("catalog") end}})
        return
    end

    local view = state.news
    if not view or view.layout ~= NS.DB.newsLayout then
        view = newView(total)
        state.news = view
    end
    if view.font ~= NS.DB.fontSize or view.scale ~= w:GetScale() then
        view.font, view.scale = NS.DB.fontSize, w:GetScale()
        view.heights = setmetatable({}, {__mode="k"})
    end
    if view.restore ~= nil then
        view.anchor, view.restore = view.restore, nil
    end
    w.expandAll:Show()
    w.collapseAll:Show()
    w.approve:SetText(total == 1 and L("Mark 1 update as read") or L("Mark all %d as read", total))
    w.approve:Show()
    local list = {groups=groups, total=total, view=view, rows={}, draw=drawRow}
    populate(list)
    UI.showNewsList(list)
end

function UI.createNews(w)
    w.scroll:HookScript("OnVerticalScroll", UI.scrollNews)
    w:HookScript("OnHide", UI.cancelNewsConfirmation)
    local header = CreateFrame("Frame", nil, w)
    w.newsHeader = header
    header:SetSize(UI.contentWidth, 46)
    header:SetPoint("TOPLEFT", 30, -30)
    local divider
    if UI.hasTemplate("BarDividerTemplate") then
        divider = CreateFrame("Frame", nil, header, "BarDividerTemplate")
        if divider.SetMarginSpacing then divider:SetMarginSpacing(0) end
    else
        divider = header:CreateTexture(nil, "ARTWORK")
        divider:SetHeight(2)
        divider:SetColorTexture(0.75, 0.55, 0.25, 0.8)
    end
    divider:SetWidth(UI.contentWidth)
    divider:SetPoint("CENTER", header, "BOTTOM")

    w.collapseAll = UI.button(header, 152, function() setAll("collapsed") end, L("Collapse all"))
    w.collapseAll:SetPoint("RIGHT", -4, 0)
    w.expandAll = UI.button(header, 152, function() setAll("all") end, L("Expand all"))
    w.expandAll:SetPoint("RIGHT", w.collapseAll, "LEFT", -8, 0)
    w.headline = header:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    w.headline:SetPoint("LEFT", 36, 0)
    w.headline:SetPoint("RIGHT", w.expandAll, "LEFT", -16, 0)
    w.headline:SetJustifyH("LEFT")

    -- Confirm the exact set shown in the header. Scrolling keeps it valid,
    -- but a new import, navigation or leaving the demo cancels the dialog.
    StaticPopupDialogs[popup] = {
        text=L("Mark all updates as read?") .. "\n\n%s\n" .. L("This includes collapsed updates."),
        button1=ACCEPT, button2=CANCEL, timeout=0, whileDead=true, hideOnEscape=true,
        OnAccept=function(_, token)
            if not pending or token ~= pending or not w.newsList or not w:IsShown() then return end
            pending = nil
            mark(w.newsList.groups)
        end,
        OnCancel=function() pending = nil end,
    }
    local settings = NS.SettingsText
    w.auto = UI.check(w, settings.shortLogin, function(value) NS.SetOption("autoOpen",value) end, 244)
    UI.setHelp(w.auto, settings.shortLogin, settings.autoOpen.tip)
    w.auto:SetPoint("BOTTOMLEFT", 22, 15)
    w.approve = UI.button(w, 280)
    UI.setPageClick(w.approve, function()
        local list = w.newsList
        if not list then return end
        UI.cancelNewsConfirmation()
        pending = {}
        StaticPopup_Show(popup, NS.NewsCaption(list.total, #list.groups), nil, pending)
    end)
    w.approve:SetPoint("BOTTOM", 0, 19)
    w.undo = UI.button(w, 126, function()
        if state.news then state.news.restore = state.news.undoAnchor end
        NS.UndoRead()
        UI.refresh()
    end, L("Undo"))
    w.undo:SetPoint("LEFT", w.approve, "RIGHT", 8, 0)
end
