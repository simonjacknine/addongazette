-- The native scroll frame owns the thumb, wheel and clipping. A row is a
-- disclosure header or one release body. Offscreen rows only need a height.
local _, NS = ...
local UI = NS.UI
local padding = 128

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
    if w.newsList then
        UI.cancelNewsConfirmation()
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
    -- notes at once. Finish this small tail so the final action stays in reach.
    while i <= #rows and (bottom or edge < y + viewport + padding) do
        local row = rows[i]
        row.top, c.offset = edge, edge
        list.draw(row)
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
    if not list or list.drawing then return end
    if offset >= list.from and (list.to == list.height or offset + scroll:GetHeight() <= list.to) then return end
    UI.beginPage()
    display(list, offset)
end
