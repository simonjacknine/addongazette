-- Daily News groups the unread archive for one visit. Reading, scrolling
-- and changing the layout never acknowledge a release.
local addonName, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local state = UI.state
local activeMenu, undoView, undoAddon

-- The scroll child shrinks to the content on every refresh. Center the
-- empty page against the viewport and keep the links below the artwork.
local function emptyPage(w, title, description)
    local c, art = w.content, w.newsWatermark
    if w.watermarkReady == nil then
        w.watermarkReady = art:SetTexture(UI.media .. "NewsWatermark.tga") or false
    end
    local size = UI.readerSize(19)
    local picture = w.watermarkReady and (art:GetHeight() + 18) or 0
    local height = picture + (title and size + 7 or 0) + (description and NS.DB.fontSize + 7 or 0) + 32
    c.offset = math.max(0, math.floor((w.scroll:GetHeight() - height) / 2))
    if w.watermarkReady then
        art:SetPoint("TOP", c, "TOP", 0, -c.offset)
        art:Show()
        c.offset = c.offset + picture
    end
    if title then UI.text(title, {align="center", size=size, color="#FFE2AA"}) end
    if description then UI.text(description, {align="center"}) end
end

-- A catalog entry can be a TOC hint, a stale archive or a failed import.
-- Use the installed ID even when a downgrade left newer history on disk.
local function installed(name)
    local status = NS.Status(name)
    return status and status.ready and NS.GetRelease(name, status.current)
end

local function welcomeSelection()
    local items = {}
    for _, name in ipairs(NS.Catalog()) do
        local release = name ~= addonName and installed(name)
        if release and not release.yanked then
            items[#items+1] = {name=name, release=release, title=NS.Title(name)}
        end
    end
    return items
end

local function followPreview()
    local shown = UI.window.welcomeSelection
    if not shown or NS.IsDemo() or NS.DB.welcomed or NS.HasSubscriptions() then return UI.refresh() end
    local current = welcomeSelection()
    if #shown ~= #current then return UI.refresh(true) end
    for i, item in ipairs(shown) do
        if current[i].name ~= item.name or current[i].title ~= item.title
            or current[i].release ~= item.release then return UI.refresh(true) end
    end
    if #shown == 0 then
        if installed(addonName) then UI.navigate("catalog", addonName) end
        return
    end
    for _, item in ipairs(shown) do NS.SetSubscribed(item.name, true) end
    NS.DB.welcomed = true
    UI.refresh(true)
end

local function welcome(w)
    local items = welcomeSelection()
    w.welcomeSelection = items
    local count, primary = #items, w.newsLinks[1]
    if count > 0 then
        local c = w.content
        c.offset = 10
        UI.text(count == 1 and L("Follow this addon to see its updates in Daily News.")
            or L("Updates from %d addons", count), "title", 12)
        for i = 1, math.min(3, count) do
            local item = items[i]
            local release = item.release
            UI.divider()
            UI.heading(item.name, safe(release.version))
            local preview = release.lines[1]
            if release.headline and release.headline ~= preview then
                preview = release.headline .. "  ·  " .. preview
            end
            UI.text(safe(preview), nil, 54, UI.contentWidth - 66, {maxLines=2, gap=8})
        end
        c.offset = c.offset + 12
        primary:SetText(count == 1 and L("Follow %s", safe(items[1].title)) or L("Follow all %d addons", count))
        if count == 1 and primary.label:GetStringWidth() > primary:GetWidth() - 8 then
            primary:SetText(L("Follow this addon"))
        end
    else
        emptyPage(w, L("No other addons are sharing updates yet."),
            L("Addons that support Gazette send their patch notes here."))
        primary:SetText(L("Read Gazette updates"))
    end
    local own = count == 0 and installed(addonName)
    for i, link in ipairs(w.newsLinks) do
        if count > 0 or i == 3 or (i == 1 and own) then
            local x = (i - 2) * (count > 0 and 264 or own and 133 or 0)
            link:SetPoint("TOP", w.content, "TOP", x, -w.content.offset)
            link:Show()
        end
    end
    w.content.offset = w.content.offset + 32
end

-- Choose the layout once on opening. Reading past a threshold must never
-- expand unrelated groups in the middle of a reading session.
local function applyLayout(view, total)
    local layout = NS.DB.newsLayout
    local mode = layout
    if mode == "automatic" then
        if total <= 5 then mode = "latest"
        elseif total <= 15 then mode = "first"
        else mode = "collapsed" end
    end
    view.layout, view.mode, view.addons = layout, mode, {}
end

function UI.toggleNewsRow(row)
    if not row then return end
    local flags = row.flags
    if row.kind == "group" then flags.open = not flags.open
    elseif row.kind == "earlier" then flags.earlier = not flags.earlier
    else flags.versions[row.release.id] = not row.expanded end
    UI.refresh()
end

local function populate(list)
    local view, rows = list.view, list.rows
    for index, group in ipairs(list.groups) do
        local name, releases = group.name, group.releases
        local flags = view.addons[name]
        if not flags then
            local expand = view.mode == "all"
            flags = {open=expand or view.mode == "latest" or (view.mode == "first" and index == 1),
                earlier=expand, versions={}}
            view.addons[name] = flags
        end
        local function add(key, kind, release, expanded)
            local row = {key=key, kind=kind, index=index, group=group, release=release,
                flags=flags, expanded=expanded, body=kind == "body"}
            if row.body then
                -- Reuse estimates too. A collapse or a mark must not rescan
                -- every line of a long history outside the visible region.
                if not view.heights[release] then view.heights[release] = UI.newsRowHeight(row) end
                row.height = view.heights[release]
            else
                row.height = UI.newsRowHeight(row)
            end
            rows[#rows+1] = row
        end
        local function body(release)
            add(name .. ":body:" .. release.id, "body", release)
        end
        add(name, "group", group.release, flags.open)
        if flags.open then
            body(group.release)
            -- With a single older release the version itself is the link.
            if #releases > 2 then add(name .. ":earlier", "earlier", nil, flags.earlier) end
            if #releases == 2 or flags.earlier then
                for i = 2, #releases do
                    local release = releases[i]
                    local expanded = flags.versions[release.id]
                    if expanded == nil then expanded = view.mode == "all" end
                    add(name .. ":version:" .. release.id, "version", release, expanded)
                    if expanded then body(release) end
                end
            end
        end
    end
end

-- Registration can change the archive before its deferred refresh runs.
-- Compare the exact releases, even when the displayed count is unchanged.
local function sameReleases(current, shown)
    if #current ~= #shown then return false end
    for i, release in ipairs(current) do
        if release ~= shown[i] then return false end
    end
    return true
end

local function sameFeed(list)
    local groups, total = NS.Feed()
    if total ~= list.total or #groups ~= #list.groups then return false end
    for index, group in ipairs(groups) do
        local old = list.groups[index]
        if old.name ~= group.name or not sameReleases(group.releases, old.releases) then return false end
    end
    return true
end

local function mark(list, groups)
    if not sameFeed(list) then return UI.refresh() end
    -- Restore open rows on undo only if the saved layout still matches.
    -- Keep the scroll anchor even when a new layout takes precedence.
    local view = list.view
    undoAddon = nil
    undoView = {layout=view.layout, mode=view.mode, addons={}, anchor=UI.newsPosition(), heights=view.heights,
        font=view.font, scale=view.scale}
    for name, flags in pairs(view.addons) do
        local versions = {}
        for id, open in pairs(flags.versions) do versions[id] = open end
        undoView.addons[name] = {open=flags.open, earlier=flags.earlier, versions=versions}
    end
    NS.MarkRead(groups, true)
    UI.refresh()
end

local function markHistory(name, releases)
    undoAddon, undoView = name, nil
    NS.MarkRead({{name=name, releases=releases}}, true)
    UI.refresh()
end

local function undo()
    if not NS.CanUndo() then return end
    if undoView then
        state.news, undoView = undoView, nil
    end
    undoAddon = nil
    NS.UndoRead()
    UI.refresh()
end

-- A context menu can outlive its owner when scrolling reuses that button.
-- Only this specific menu may act, and only on its original list.
local function ownsMenu(token)
    if token.popup then return UI.useGamepadMenu() end
    if token.anchor and (not token.anchor:IsShown() or UI.useGamepadMenu()) then return false end
    return token.menu and token.menu:GetOwnerRegion() == (token.anchor or token.owner)
end

local function retire(token)
    if token ~= activeMenu then return end
    activeMenu = nil
    if token.anchor then token.anchor:Hide() end
end

function UI.closeNewsMenu()
    local token = activeMenu
    if token then
        -- After an input switch, let Blizzard dismiss the hidden anchor on
        -- its next update. An explicit Close would enter gamepad callbacks.
        local close = token.menu and ownsMenu(token)
        retire(token)
        if close then token.menu:Close() end
    end
    UI.hideGamepadMenu(UI.window)
end

function UI.readerMenu(owner, build)
    local w = UI.window
    local dismiss = activeMenu and activeMenu.popup and activeMenu.owner == owner and ownsMenu(activeMenu)
    UI.closeNewsMenu()
    if dismiss or not w:IsShown() or not w.newsHeader:IsShown() then return end
    UI.hideTooltip(owner)
    local token = {owner=owner, list=w.newsList, addon=state.addon}
    activeMenu = token
    local function guard(action)
        return function()
            if token ~= activeMenu or not ownsMenu(token) or token.list ~= w.newsList
                or token.addon ~= state.addon or not w:IsShown() then return end
            retire(token)
            if token.popup then token.popup:Hide() end
            action()
        end
    end
    local function generate(_, root)
        build(root, guard, token.list)
    end
    local function closed()
        retire(token)
    end
    if UI.useGamepadMenu() then
        token.popup = UI.openGamepadMenu(w, owner, generate, closed)
    else
        token.anchor = UI.readerMenuAnchor(owner)
        token.menu = MenuUtil.CreateContextMenu(token.anchor or owner, generate)
        if token.menu then token.menu:SetClosedCallback(closed) else closed() end
    end
end

-- The archive can contain releases newer than a downgraded installation.
-- Match the unread labels in history, including those omitted from the feed.
local function unreadHistory(name)
    local unread = {}
    for _, release in ipairs(NS.Releases(name)) do
        if NS.IsUnread(name, release.id) then unread[#unread+1] = release end
    end
    return unread
end

local function markAll()
    local w, name = UI.window, state.addon
    if not w:IsShown() then return end
    local list = w.newsList
    if list then return mark(list, list.groups) end
    if not name or not w.historyUnread then return end
    local current = unreadHistory(name)
    if not sameReleases(current, w.historyUnread) then return UI.refresh() end
    markHistory(name, current)
end

local function toggleRead(name, release, unread)
    local id = release.id
    if NS.GetRelease(name, id) ~= release or release.yanked or NS.IsUnread(name, id) ~= unread then
        return UI.refresh()
    end
    if unread then return markHistory(name, {release}) end
    NS.SetUnread(name, id, true)
    UI.refresh()
end

function UI.openReleaseMenu(owner, row)
    if not row or not row.release or row.release.yanked then return end
    local name, release = row.group.name, row.release
    UI.readerMenu(owner, function(root, guard, list)
        local unread = NS.IsUnread(name, release.id)
        local action = unread and "Mark %s as read" or "Mark %s as unread"
        root:CreateButton(L(action, safe(release.version)), guard(function()
            if row.history then return toggleRead(name, release, unread) end
            mark(list, {{name=name, releases={release}}})
        end))
        local releases = row.group.releases or UI.window.historyUnread
        if releases and #releases > 1 then
            local text = L("Mark all %d from %s as read", #releases, safe(NS.Title(name)))
            root:CreateButton(text, guard(function()
                if row.history then return markAll() end
                mark(list, {row.group})
            end))
        end
        if row.history then return end
        root:CreateDivider()
        root:CreateButton(L("Version history"), guard(function() UI.navigate("catalog", name) end))
    end)
end

-- The header and Settings edit the same saved preference. Automatic stays
-- selected even when its current result happens to match a fixed layout.
function UI.newsLayoutChoice(root, layout, guard)
    local entry = NS.SettingsText[layout]
    local function selectLayout()
        -- Re-selecting a layout also clears manual folds. Keep the scroll
        -- anchor and measured heights when the list is rebuilt.
        if state.news then state.news.layout = nil end
        NS.SetOption("newsLayout", layout)
    end
    local radio = root:CreateRadio(entry.label, function() return NS.DB.newsLayout == layout end,
        guard and guard(selectLayout) or selectLayout)
    radio:SetTooltip(function(tooltip) UI.fillHelp(tooltip, entry.label, entry.tip) end)
end

local function openView(owner)
    UI.readerMenu(owner, function(root, guard)
        UI.newsLayoutChoice(root, "latest", guard)
        UI.newsLayoutChoice(root, "all", guard)
        UI.newsLayoutChoice(root, "collapsed", guard)
        UI.newsLayoutChoice(root, "automatic", guard)
    end)
end

-- A history page covers just one addon. Keep the footer clear of the
-- paging controls and never offer to undo a different addon's action.
local function footer(total, offset)
    local w = UI.window
    if not NS.CanUndo() then undoView, undoAddon = nil, nil end
    w.undo:SetShown(NS.CanUndo() and (not state.addon or state.addon == undoAddon))
    w.undo:ClearAllPoints()
    if total == 0 then
        w.undo:SetPoint("RIGHT", w.newsFooter, "RIGHT", offset, 0)
        return
    end
    w.approve:SetPoint("RIGHT", offset, 0)
    w.approve:SetText(total == 1 and L("Mark 1 update as read") or L("Mark all %d as read", total))
    w.approve:SetWidth(math.ceil(w.approve.label:GetStringWidth()) + 44)
    w.approve:Show()
    w.undo:SetPoint("RIGHT", w.approve, "LEFT", -12, 0)
end

function UI.drawHistoryFooter(name)
    local w = UI.window
    local releases = not state.releaseId and unreadHistory(name)
    if releases and #releases > 1 then w.historyUnread = releases end
    footer(w.historyUnread and #w.historyUnread or 0, w.page:IsShown() and -200 or -48)
end

function UI.drawNews()
    local w = UI.window
    w.newsLogin.check:SetShown(NS.DB.autoOpen == true)
    if NS.importsPaused and not NS.IsDemo() then
        w.headline:SetText(L("Daily News"))
        footer(0, -48)
        return emptyPage(w, nil, NS.SettingsText.erased)
    end
    if not NS.IsDemo() and not NS.DB.welcomed and not NS.HasSubscriptions() then
        w.headline:SetText(L("Welcome to Addon Gazette!"))
        footer(0, -48)
        return welcome(w)
    end
    local groups, total = NS.Feed()
    w.headline:SetText(NS.NewsCaption(total, #groups))
    w.newsView:SetShown(total > 0)
    footer(total, -48)
    if total == 0 then
        if NS.HasSubscriptions() then
            emptyPage(w, L("All caught up!"))
        else
            w.headline:SetText(L("No subscribed addons."))
            emptyPage(w, nil, L("Follow the addons you use and read their updates here."))
        end
        local c = w.content
        w.manageNews:SetPoint("TOP", c, "TOP", 0, -c.offset)
        w.manageNews:Show()
        c.offset = c.offset + 32
        return
    end
    local view = state.news or {}
    if view.layout ~= NS.DB.newsLayout then applyLayout(view, total) end
    state.news = view
    local entry = NS.SettingsText[view.layout]
    w.newsView:SetText(NS.SettingsText.view .. "  ·  " .. entry.label)
    w.newsView:SetWidth(math.ceil(w.newsView.label:GetStringWidth()) + 34)
    UI.setHelp(w.newsView, entry.label, entry.tip)
    if view.font ~= NS.DB.fontSize or view.scale ~= w:GetScale() then
        view.font, view.scale = NS.DB.fontSize, w:GetScale()
        view.heights = setmetatable({}, {__mode="k"})
    end
    local list = {groups=groups, total=total, view=view, rows={}}
    populate(list)
    UI.showNewsList(list)
end

local function createHeader(w)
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
        divider:SetHeight(1)
        divider:SetColorTexture(0.75, 0.55, 0.25, 0.65)
    end
    divider:SetWidth(UI.contentWidth)
    divider:SetPoint("CENTER", header, "BOTTOM")
    w.newsView = UI.newsButton(header, 102, "", openView)
    w.newsView:SetPoint("RIGHT", -8, 0)
    UI.newsViewArrow(w.newsView)
    w.headline = header:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    local font, _, flags = GameFontHighlight:GetFont()
    w.headline:SetFont(font, 13, flags)
    w.headline:SetTextColor(0.91, 0.85, 0.77)
    w.headline:SetPoint("LEFT", 36, 0)
    w.headline:SetPoint("RIGHT", w.newsView, "LEFT", -16, 0)
    w.headline:SetJustifyH("LEFT")
end

local function goldCheck(button)
    local check = button:CreateTexture(nil, "ARTWORK")
    if UI.hasAtlas("uitools-icon-checkmark") then
        check:SetAtlas("uitools-icon-checkmark", false)
        check:SetSize(14, 14)
        check:SetVertexColor(0.92, 0.77, 0.53)
    else
        check:SetTexture(130751) -- UI-CheckBox-Check
        check:SetSize(20, 20)
    end
    return check
end

local function loginToggle(parent)
    local settings = NS.SettingsText
    local button = UI.newsButton(parent, 180, settings.shortLogin, function()
        NS.SetOption("autoOpen", not NS.DB.autoOpen)
    end)
    button:SetWidth(math.ceil(button.label:GetStringWidth()) + 40)
    button:SetPoint("LEFT", 48, 0)
    local outline = button:CreateTexture(nil, "BACKGROUND")
    outline:SetSize(16, 16)
    outline:SetPoint("LEFT", 8, 0)
    outline:SetColorTexture(0.92, 0.77, 0.53, 0.8)
    local fill = button:CreateTexture(nil, "BORDER")
    fill:SetSize(14, 14)
    fill:SetPoint("CENTER", outline)
    fill:SetColorTexture(0.10, 0.08, 0.06, 1)
    button.check = goldCheck(button)
    button.check:SetPoint("CENTER", outline)
    button.label:ClearAllPoints()
    button.label:SetPoint("LEFT", outline, "RIGHT", 8, 0)
    UI.setHelp(button, settings.shortLogin, settings.autoOpen.tip)
    return button
end

local function createFooter(w)
    local footer = CreateFrame("Frame", nil, w)
    w.newsFooter = footer
    footer:SetPoint("BOTTOMLEFT", 6, 6)
    footer:SetPoint("TOPRIGHT", w, "BOTTOMRIGHT", -6, 52)
    local shade = footer:CreateTexture(nil, "BACKGROUND")
    shade:SetAllPoints()
    shade:SetColorTexture(0.06, 0.04, 0.02, 0.25)
    local edge = footer:CreateTexture(nil, "ARTWORK")
    edge:SetPoint("TOPLEFT")
    edge:SetPoint("TOPRIGHT")
    edge:SetHeight(1)
    edge:SetColorTexture(0.82, 0.64, 0.37, 0.38)

    w.newsExit = UI.newsButton(footer, 145, L("Exit demo"), NS.ToggleLive)
    w.newsExit:SetPoint("LEFT", 14, 0)
    w.newsLogin = loginToggle(footer)
    w.approve = UI.newsButton(footer, 260, "", markAll)
    w.approve.label:ClearAllPoints()
    w.approve.label:SetPoint("RIGHT", -8, 0)
    local check = goldCheck(w.approve)
    check:SetPoint("RIGHT", w.approve.label, "LEFT", -6, 0)
    w.undo = UI.newsButton(footer, 126, L("Undo"), undo)
end

function UI.createNews(w)
    w.scroll:HookScript("OnVerticalScroll", UI.scrollNews)
    w:HookScript("OnHide", UI.closeNewsMenu)
    createHeader(w)
    createFooter(w)
    w.newsWatermark = w.content:CreateTexture(nil, "BACKGROUND")
    -- Restore the artwork's 3:1 proportions from the 512 x 256 game texture.
    w.newsWatermark:SetSize(468, 156)
    w.newsWatermark:SetAlpha(0.36)
    w.newsLinks = {
        UI.newsButton(w.content, 256, "", followPreview),
        UI.newsButton(w.content, 256, L("Choose addons"), function()
            NS.DB.welcomed = true
            UI.navigate("catalog")
        end),
        UI.newsButton(w.content, 256, L("Try the demo"), function()
            NS.ShowDemo(true)
            NS.Open("catalog")
            w.demoFromWelcome = true
        end),
    }
    w.manageNews = UI.newsButton(w.content, 190, L("Manage subscriptions"), function() UI.navigate("catalog") end)
end
