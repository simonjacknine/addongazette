-- The native scroll frame owns the thumb, wheel and clipping. A row is a
-- disclosure header or one release body. Offscreen rows only need a height.
local _, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local padding = 128

local inset, margin, actionWidth = 54, 12, 32
local gold = {0.92, 0.77, 0.53}
local muted = {0.81, 0.75, 0.66}
local nameColor = {0.96, 0.84, 0.65}
local file, _, flags = GameFontHighlight:GetFont()

local function label(parent, size, color)
    local text = parent:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    text:SetJustifyH("LEFT")
    text:SetWordWrap(false)
    text:SetFont(file, size, flags)
    text:SetTextColor(unpack(color))
    return text
end

local function highlight(button)
    local glow = button:CreateTexture(nil, "HIGHLIGHT")
    glow:SetAllPoints()
    glow:SetColorTexture(1, 0.82, 0.48, 0.07)
end

-- Keep text links independent from UIPanelButtonTemplate on the other tabs.
function UI.newsButton(parent, width, caption, click)
    local button = CreateFrame("Button", nil, parent)
    button:SetSize(width, 28)
    local text = label(button, 13, gold)
    text:SetJustifyH("CENTER")
    text:SetPoint("CENTER")
    button:SetFontString(text)
    button:SetText(caption)
    button:SetPushedTextOffset(0, -1)
    button.label = text
    highlight(button)
    UI.setPageClick(button, click)
    return button
end

local chevrons = UI.hasAtlas("uitools-icon-chevron-down") and UI.hasAtlas("uitools-icon-chevron-right")
local function arrow(parent)
    if not chevrons then return label(parent, 15, gold) end
    local texture = parent:CreateTexture(nil, "ARTWORK")
    texture:SetSize(14, 14)
    texture:SetVertexColor(unpack(gold))
    return texture
end

local function pointArrow(icon, expanded)
    if chevrons then
        icon:SetAtlas(expanded and "uitools-icon-chevron-down" or "uitools-icon-chevron-right", false)
    else
        icon:SetText(expanded and "v" or "›")
    end
end

function UI.newsViewArrow(button)
    local icon = arrow(button)
    pointArrow(icon, true)
    icon:SetPoint("RIGHT", -4, 0)
    button.label:ClearAllPoints()
    button.label:SetPoint("RIGHT", icon, "LEFT", -5, 0)
    return icon
end

local months = GetLocale() == "deDE"
    and {"Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."}
    or {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"}

local function displayDate(release)
    local date = release.date or release.importedOn
    if not date then return "" end
    local year, month, day = date:match("^(%d%d%d%d)%-(%d%d)%-(%d%d)$")
    local name = month and months[tonumber(month)]
    if not name then return safe(date) end
    if GetLocale() == "deDE" then return ("%d. %s %s"):format(day, name, year) end
    return ("%s %d, %s"):format(name, day, year)
end

local function metadata(release, withVersion, tooltip)
    local parts = {}
    if withVersion then parts[1] = safe(release.version) end
    local date = displayDate(release)
    if date ~= "" then
        parts[#parts+1] = release.date and date or L("Imported on %s", date)
    end
    local locale = release.locale
    if locale and (tooltip or locale:sub(1,2) ~= GetLocale():sub(1,2)) then
        parts[#parts+1] = locale
    end
    return table.concat(parts, "  ·  ")
end

local function historyPreview(release, query)
    local headline, first = release.headline, release.lines[1]
    if not headline or headline == first then return NS.Highlight(first, query) end
    return NS.Highlight(headline, query) .. "\n" .. NS.Highlight(first, query)
end

local function showDetails(button)
    local row = button.row
    if not row or not row.release then return end
    local release = row.release
    GameTooltip:SetOwner(button, "ANCHOR_RIGHT")
    local preview
    if not row.expanded then
        preview = row.history and historyPreview(release) or safe(release.headline or release.lines[1])
    end
    UI.fillHelp(GameTooltip, safe(NS.Title(row.group.name)), metadata(release, true, true), preview)
    GameTooltip:Show()
end

local function makeFold(c)
    local button = CreateFrame("Button", nil, c)
    highlight(button)
    button.logo = button:CreateTexture(nil, "ARTWORK")
    button.logo:SetPoint("LEFT", margin, 0)
    button.logo:SetSize(30, 30)
    button.title = label(button, 16, nameColor)
    button.detail = label(button, 12, muted)
    button.count = label(button, 12, gold)
    button.preview = label(button, 13, nameColor)
    button.indicator = arrow(button)
    button.divider = button:CreateTexture(nil, "BACKGROUND")
    button.divider:SetColorTexture(0.82, 0.64, 0.37, 0.38)
    button.divider:SetSize(UI.contentWidth - margin * 2, 1)
    button.divider:SetPoint("BOTTOMLEFT", button, "TOPLEFT", margin, 11)
    UI.setPageClick(button, function(self)
        if self.row and self.row.history then UI.toggleHistoryRow(self.row)
        else UI.toggleNewsRow(self.row) end
    end)
    button:SetScript("OnEnter", showDetails)
    button:SetScript("OnLeave", UI.hideTooltip)

    -- The menu is outside the disclosure's hit rectangle. It follows the
    -- pooled button's visibility but never forwards clicks to the parent.
    local more = UI.newsButton(button, actionWidth, "…", function(self)
        UI.openReleaseMenu(self, button.row)
    end)
    button.more = more
    more.label:SetFont(file, 18, flags)
    more:SetPoint("LEFT", button, "RIGHT", 3, 0)
    return button
end

local function fit(text, limit)
    -- Release any width imposed by the previous occupant of this row.
    text:SetWidth(0)
    local width = math.min(limit, math.ceil(text:GetStringWidth()) + 2)
    text:SetWidth(width)
    return width
end

local function primary(button, row, width)
    local group, release = row.group, row.release
    local y = row.expanded and 0 or 10
    UI.setLogo(button.logo, group.name)
    button.indicator:SetPoint("RIGHT", -6, y)
    local room = width - inset - 32
    if not row.expanded then
        button.count:SetText(L("%d unread", #group.releases))
        button.count:SetPoint("RIGHT", -31, y)
        room = room - button.count:GetStringWidth() - 12
        button.preview:SetPoint("LEFT", inset, -11)
        button.preview:SetWidth(width - inset - 32)
        button.preview:SetText(safe(release.headline or release.lines[1]))
    end
    local title, detail = button.title, button.detail
    title:SetFont(file, UI.readerSize(16), flags)
    title:SetTextColor(unpack(nameColor))
    title:SetPoint("LEFT", inset, y)
    title:SetText(safe(NS.Title(group.name)))
    detail:SetText(metadata(release, true))
    local reserved = fit(detail, UI.readerSize(12) * 24)
    local used = fit(title, room - reserved - 9)
    detail:SetPoint("LEFT", inset + used + 9, y)
    detail:SetWidth(room - used - 9)
end

local function secondary(button, row, width)
    local title, detail = button.title, button.detail
    button.indicator:SetPoint("LEFT", 0, 0)
    title:SetFont(file, UI.readerSize(13), flags)
    title:SetTextColor(unpack(gold))
    title:SetPoint("LEFT", 19, 0)
    local room = width - 25
    if row.kind == "earlier" then
        title:SetText(L("%d earlier updates", #row.group.releases - 1))
    else
        title:SetText(row.expanded and safe(row.release.version) or UI.releaseTitle(row.release))
        detail:SetText(metadata(row.release, false))
        room = room - fit(detail, UI.readerSize(12) * 20) - 12
        detail:SetPoint("RIGHT", -5, 0)
    end
    title:SetWidth(room)
end

function UI.newsRowHeight(row)
    if row.body then return UI.estimateNewsHeight(row.release, inset) end
    if row.kind ~= "group" then return 32 end
    local gap = row.index > 1 and 29 or 0
    return gap + (row.expanded and 48 or 58)
end

-- Archive rows are measured below. Virtual Daily News headers must
-- return to single-line metrics when we reuse the button.
local function resetWrapping(text, history)
    text:ClearAllPoints()
    text:SetWordWrap(history)
    text:SetNonSpaceWrap(history)
    text:SetMaxLines(history and 2 or 1)
    text:SetSpacing(history and 3 or 0)
end

-- Both readers use the same pool. Reset positions, labels and hit areas
-- when switching from an addon group to an individual archive entry.
local function bindRow(row)
    local c = UI.window.content
    c.foldCount = c.foldCount + 1
    local b = c.folds[c.foldCount] or makeFold(c)
    c.folds[c.foldCount] = b
    UI.hideTooltip(b)
    UI.hideTooltip(b.more)
    b.row, b.key = row, row.key
    local group = row.kind == "group"
    local separate = group and row.index > 1
    local left = group and 0 or row.history and (inset - 20) or inset
    local width = UI.contentWidth - left - margin - actionWidth - 3
    b:SetSize(width, group and (row.expanded and 38 or 54) or 30)
    b:SetPoint("TOPLEFT", c, "TOPLEFT", left, -c.offset - (separate and 29 or 0))
    b.divider:SetShown(separate)
    b.more:SetShown(row.release ~= nil and not row.release.yanked)
    if b.more:IsShown() then
        UI.setHelp(b.more, L("Update actions"), L(row.history
            and "Mark this version as read or unread." or "Mark updates as read or open version history."))
    end
    b.logo:SetShown(group)
    b.count:SetShown(group and not row.expanded)
    b.preview:SetShown((group or row.history == true) and not row.expanded)
    b.detail:SetShown(row.release ~= nil)
    b.count:ClearAllPoints()
    b.detail:ClearAllPoints()
    b.count:SetFont(file, UI.readerSize(12), flags)
    b.detail:SetFont(file, UI.readerSize(12), flags)
    b.detail:SetJustifyH(row.history and "RIGHT" or "LEFT")
    b.preview:SetFont(file, UI.readerSize(13), flags)
    resetWrapping(b.title, row.history == true)
    resetWrapping(b.preview, row.history == true)
    b.indicator:ClearAllPoints()
    pointArrow(b.indicator, row.expanded)
    return b, width
end

local function drawRow(row)
    if row.body then return UI.newsBody(row.release, inset) end
    local b, width = bindRow(row)
    local group = row.kind == "group"
    if group then primary(b, row, width) else secondary(b, row, width) end
    b:Show()
end

-- Leave version and date on stable edges. Unread sits below the date
-- so it never pushes the date to the left.
function UI.historyRow(name, release, expanded, query)
    local row = {history=true, group={name=name}, release=release,
        key=name .. ":version:" .. release.id, expanded=expanded}
    local b, width = bindRow(row)
    b.title:SetFont(file, UI.readerSize(14), flags)
    b.title:SetTextColor(unpack(gold))
    local version = NS.Highlight(release.version, query)
    if release.yanked then
        version = "|cffff8080[" .. L("Withdrawn") .. "]|r" .. (expanded and " " or "\n") .. version
    end
    b.title:SetText(version)

    local date = metadata(release, false)
    b.detail:SetText(date)
    local dateWidth = fit(b.detail, UI.readerSize(12) * 20)
    local metaHeight = date ~= "" and math.ceil(b.detail:GetStringHeight()) or 0
    local unread = NS.IsUnread(name, release.id)
    b.count:SetShown(unread)
    local shift = unread and metaHeight > 0 and math.ceil((metaHeight + 3) / 2) or 0
    b.detail:SetPoint("RIGHT", -4, shift)
    if unread then
        b.count:SetText(L("Unread"))
        b.count:SetPoint("RIGHT", -4, -shift)
        metaHeight = metaHeight + (metaHeight > 0 and 3 or 0) + math.ceil(b.count:GetStringHeight())
        dateWidth = math.max(dateWidth, math.ceil(b.count:GetStringWidth()))
    end

    -- Version and change type share a column, as do the preview and its notes.
    local indent = UI.readerIndent(inset)
    local room = width - 20 - 4 - dateWidth - 12
    b.title:SetWidth(not expanded and indent > 0 and indent - 12 or room)
    local titleHeight = math.ceil(b.title:GetStringHeight())
    local height, titleY = math.max(metaHeight, titleHeight), 0
    if not expanded then
        b.preview:SetWidth(room - indent)
        b.preview:SetText(historyPreview(release, query))
        local previewHeight = math.ceil(b.preview:GetStringHeight())
        local previewY = 0
        if indent == 0 then
            -- In compact windows stack the preview below the version.
            titleY, previewY = (previewHeight + 3) / 2, -(titleHeight + 3) / 2
            height = math.max(metaHeight, titleHeight + 3 + previewHeight)
        else
            height = math.max(height, previewHeight)
        end
        b.preview:SetPoint("LEFT", 20 + indent, previewY)
    end
    b.indicator:SetPoint("LEFT", 0, titleY)
    b.title:SetPoint("LEFT", 20, titleY)
    local hitHeight = math.max(30, height + 10)
    b:SetHeight(hitHeight)
    b:Show()
    local c = UI.window.content
    c.offset = c.offset + hitHeight + (expanded and 6 or 2)
    if expanded then UI.newsBody(release, inset, query, indent) end
end

-- Only bind and measure rows inside the viewport and its overscan.
local function locate(rows, y)
    local low, high = 1, #rows
    while low < high do
        local mid = math.floor((low + high + 1) / 2)
        if rows[mid].top <= y then low = mid else high = mid - 1 end
    end
    return low
end

local function offsets(list, start, top)
    for i = start, #list.rows do
        local row = list.rows[i]
        row.top = top
        top = top + row.height
    end
    list.height = top
end

-- Keep the same line at the top after a redraw, even if an earlier addon
-- moved. When the current release disappears, prefer its group or the next.
function UI.newsPosition()
    local w = UI.window
    local list, y = w.newsList, w.scroll:GetVerticalScroll()
    if not list or y <= 0 then return end
    local row = list.rows[locate(list.rows, y)]
    local nextGroup = list.groups[row.index + 1]
    local older = row.release and row.release ~= row.group.release and row.release.id
    return {key=row.key, inset=y-row.top, name=row.group.name, older=older,
        following=nextGroup and nextGroup.name}
end

local function restore(list)
    local anchor = list.view.anchor
    if not anchor then return 0 end
    local header, following, last
    for _, row in ipairs(list.rows) do
        if row.key == anchor.key then return row.top + math.min(anchor.inset, row.height - 1) end
        if row.key == anchor.name then header = row.top end
        if row.key == anchor.following then following = row.top end
        if anchor.older and row.group.name == anchor.name and row.kind == "version" then
            if row.release.id < anchor.older then return row.top end
            last = row.top
        end
    end
    return last or header or following or list.height
end

function UI.detachNews()
    local w = UI.window
    w.historyUnread = nil
    UI.closeNewsMenu()
    if w.newsList then
        w.newsList.view.anchor = UI.newsPosition()
        w.newsList = nil
    end
end

-- Measure wrapped text with the actual FontStrings, only on approaching an
-- entry. Correct downstream estimates together and compensate above the eye.
local function render(list, y)
    local w = UI.window
    local c, scroll, rows = w.content, w.scroll, list.rows
    local viewport = scroll:GetHeight()
    local limit = math.max(0, list.height - viewport)
    y = math.max(0, math.min(y, limit))
    local bottom = limit > 0 and y >= limit - 0.5
    local first = locate(rows, y - padding)
    local focus = locate(rows, y)
    local top = rows[first].top
    local edge = top
    local i = first
    -- A drag to the end can uncover several underestimated, multi-line
    -- notes at once. Finish this small tail so the last update stays in reach.
    while i <= #rows and (bottom or edge < y + viewport + padding) do
        local row = rows[i]
        row.top, c.offset = edge, edge
        drawRow(row)
        if row.body then
            local measured = c.offset - edge
            if i < focus then y = y + measured - row.height end
            if i == focus then y = math.min(y, edge + measured - 1) end
            row.height = measured
            list.view.heights[row.release] = measured
        end
        edge = edge + row.height
        i = i + 1
    end
    if not rows[i] or rows[i].top ~= edge then offsets(list, i, edge) end
    limit = math.max(0, list.height - viewport)
    y = bottom and limit or math.max(0, math.min(y, limit))
    c.offset = list.height
    UI.endPage()
    list.from, list.to = top, edge
    return y
end

local function display(list, y)
    local scroll = UI.window.scroll
    list.drawing = true
    local height = UI.window.content:GetHeight()
    y = render(list, y)
    -- A large change in wrapping at the end can move the viewport outside
    -- our overscan. The next pass uses the newly measured heights.
    if y < list.from or (list.to < list.height and y + scroll:GetHeight() > list.to) then
        UI.beginPage()
        y = render(list, y)
    end
    if height ~= list.height then scroll:UpdateScrollChildRect() end
    if y ~= scroll:GetVerticalScroll() then scroll:SetVerticalScroll(y) end
    list.drawing = false
end

function UI.showNewsList(list)
    UI.window.newsList = list
    offsets(list, 1, 0)
    display(list, restore(list))
end

function UI.scrollNews(scroll, offset)
    local list = UI.window.newsList
    UI.closeNewsMenu()
    if not list or list.drawing then return end
    if offset >= list.from and (list.to == list.height or offset + scroll:GetHeight() <= list.to) then return end
    UI.beginPage()
    display(list, offset)
end
