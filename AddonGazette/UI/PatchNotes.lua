-- Shared, pooled content for a single page. Keep references to providers
-- and click callbacks only while a widget belongs to the displayed page.
local _, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local width = UI.contentWidth
local margin = 12
local roles = {
    title = {size=19, color="#FFDF80"}, date = {size=12, color="#CFBFA8"},
    warning = {color="#FF8080"},
}

-- A frame may represent another addon or release by mouse-up. Only accept
-- a press from the same rendering. Keyboard clicks have no mouse-down.
local revision = 0
local pools = {"label", "button", "card", "logo", "rule", "fold"}
function UI.setPageClick(button, handler)
    button:HookScript("OnMouseDown", function(self) self.pressRevision = revision end)
    button:SetScript("OnClick", function(self, ...)
        local pressed = self.pressRevision
        self.pressRevision = nil
        if pressed and pressed ~= revision then return end
        if self:IsShown() and self:IsEnabled() ~= false then handler(self, ...) end
    end)
end

function UI.beginPage()
    revision = revision + 1
    local c = UI.window.content
    c.offset = 0
    for _, key in ipairs(pools) do
        local count = key .. "Count"
        c[key .. "Previous"] = c[count] or 0
        c[count] = 0
    end
end

function UI.endPage()
    local c = UI.window.content
    for _, key in ipairs(pools) do
        local pool = c[key .. "s"]
        for index = c[key .. "Count"] + 1, c[key .. "Previous"] do
            local item = pool[index]
            item.activate = nil
            if key == "fold" then
                item.key, item.row = nil, nil
                UI.hideTooltip(item)
                UI.hideTooltip(item.more)
                item.more:Hide()
            end
            item:Hide()
            if item.underline then item.underline:Hide() end
        end
    end
    local height = math.max(1, c.offset)
    if c:GetHeight() ~= height then c:SetHeight(height) end
end

function UI.divider()
    local c = UI.window.content
    c.ruleCount = c.ruleCount + 1
    local rule = c.rules[c.ruleCount]
    if not rule then
        rule = c:CreateTexture(nil, "ARTWORK")
        rule:SetColorTexture(0.82, 0.64, 0.37, 0.38)
        rule:SetSize(width - 2*margin, 1)
        c.rules[c.ruleCount] = rule
    end
    rule:SetPoint("TOPLEFT", margin, -c.offset - 8)
    rule:Show()
    c.offset = c.offset + 20
end

-- Every two points of body text move supporting text by one point.
function UI.readerSize(base)
    return base + (NS.DB.fontSize - 14) / 2
end

local function textSize(style)
    -- Markdown headings get their size from our parser. An explicit size
    -- on a provider's custom block, even the same number, belongs to them.
    if style and style.markdown and style.size then return NS.DB.fontSize + 2 end
    return style and style.size or NS.DB.fontSize
end

local function applyFont(label, style, defaultColor)
    local preset = style and NS.BlockFonts[style.font] or "GameFontHighlight"
    local font = _G[preset]
    label:SetFontObject(preset)
    local file, _, flags = font:GetFont()
    local size = textSize(style)
    label:SetFont(file, size, flags)
    if style and style.italicFont then
        local ok, applied = pcall(label.SetFont, label, style.italicFont, size, flags)
        if not ok or not applied then label:SetFont(file, size, flags) end
    end
    local r, g, b, a = GameFontHighlight:GetTextColor()
    local color = style and style.color or defaultColor
    if color then
        local rgb = tonumber(color:sub(2), 16)
        r, g, b = math.floor(rgb / 65536) / 255, math.floor(rgb / 256) % 256 / 255, rgb % 256 / 255
    end
    label:SetTextColor(r, g, b, a)
    return r, g, b, a, size
end

local function leading(size)
    return math.floor(size / 3 + 0.5)
end

function UI.text(value, role, inset, columnWidth, layout)
    local c = UI.window.content
    c.labelCount = c.labelCount + 1
    local label = c.labels[c.labelCount]
    if not label then
        label = c:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
        label:SetJustifyV("TOP")
        label:SetNonSpaceWrap(true)
        c.labels[c.labelCount] = label
    end
    local style = roles[role] or role
    local align = style and NS.BlockAlignment[style.align] or "LEFT"
    label:SetJustifyH(align)
    local available = columnWidth or (width - (inset or 0))
    label:SetWidth(available)
    label:SetPoint("TOPLEFT", c, "TOPLEFT", inset or 0, -c.offset)
    local r, g, b, a, size = applyFont(label, style, layout and layout.color)
    -- A label used for news can be reused by the catalog or search.
    label:SetSpacing(layout and leading(size) or 0)
    label:SetText(value)
    label:Show()
    c.offset = c.offset + math.max(14, math.ceil(label:GetStringHeight())) + (layout and layout.gap or 7)

    if label.underline then label.underline:Hide() end
    if style and style.underline then
        local line = label.underline or c:CreateTexture(nil, "ARTWORK")
        label.underline = line
        local wrapped = math.min(available, label:GetWrappedWidth())
        local remaining = available - wrapped
        local offset = align == "RIGHT" and remaining or (align == "CENTER" and remaining / 2 or 0)
        line:SetPoint("TOPLEFT", label, "BOTTOMLEFT", offset, -1)
        line:SetSize(math.max(1, wrapped), 1)
        line:SetColorTexture(r, g, b, a)
        line:Show()
    end
    return label
end

local function activate(self) self.activate() end

-- Real wrapped rows instead of placing arbitrary provider text inside
-- a single-line panel button. Grow the hit area with both lines.
function UI.link(title, callback, snippet)
    local c = UI.window.content
    c.buttonCount = c.buttonCount + 1
    local button = c.buttons[c.buttonCount]
    if not button then
        button = CreateFrame("Button", nil, c)
        UI.setPageClick(button, activate)
        local bg = button:CreateTexture(nil, "BACKGROUND")
        bg:SetAllPoints()
        bg:SetColorTexture(0.33, 0.26, 0.14, 0.28)
        local hover = button:CreateTexture(nil, "HIGHLIGHT")
        hover:SetAllPoints()
        hover:SetColorTexture(1, 0.8, 0.3, 0.16)
        local function line()
            local label = button:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
            label:SetWidth(width - 28)
            label:SetJustifyH("LEFT")
            label:SetNonSpaceWrap(true)
            return label
        end
        button.title, button.snippet = line(), line()
        button.title:SetPoint("TOPLEFT", 14, -8)
        button.snippet:SetPoint("TOPLEFT", button.title, "BOTTOMLEFT", 0, -4)
        c.buttons[c.buttonCount] = button
    end
    button:SetPoint("TOPLEFT", c, "TOPLEFT", 0, -c.offset)
    button:SetEnabled(true)
    button.activate = callback
    applyFont(button.title, {color="#FFDF80"})
    button.title:SetText(title)
    local height = 16 + math.ceil(button.title:GetStringHeight())
    button.snippet:SetShown(snippet ~= nil)
    if snippet then
        applyFont(button.snippet)
        button.snippet:SetText(snippet)
        height = height + 4 + math.ceil(button.snippet:GetStringHeight())
    end
    button:SetSize(width, height)
    button:Show()
    c.offset = c.offset + height + 5
end

function UI.setLogo(texture, name)
    local profile = NS.Profile(name)
    if not profile or not profile.logo or not texture:SetTexture(profile.logo) then texture:SetTexture(133741) end
end

function UI.heading(name, info)
    local c = UI.window.content
    c.logoCount = c.logoCount + 1
    local logo = c.logos[c.logoCount]
    if not logo then
        logo = c:CreateTexture(nil, "ARTWORK")
        logo:SetSize(30, 30)
        c.logos[c.logoCount] = logo
    end
    local top, inset = c.offset, 54
    local available = width - inset - margin
    logo:SetPoint("TOPLEFT", c, "TOPLEFT", margin, -top)
    UI.setLogo(logo, name)
    logo:Show()
    c.offset = top + 7
    local title = UI.text(safe(NS.Title(name)), {size=UI.readerSize(16), color="#F5D6A6"}, inset, available)
    if info and info ~= "" then
        -- Start stacked so long names and metadata wrap without truncation.
        -- Move the byline alongside the title only if both fit on one line.
        local titleBottom = c.offset
        local detail = UI.text(info, {size=UI.readerSize(12), color="#CFBFA8"}, inset, available)
        title:SetWidth(0)
        detail:SetWidth(0)
        local titleWidth = math.ceil(title:GetStringWidth()) + 2
        local used = titleWidth + 10
        if used + math.ceil(detail:GetStringWidth()) + 2 <= available then
            title:SetWidth(titleWidth)
            detail:SetWidth(available - used)
            detail:SetPoint("TOPLEFT", c, "TOPLEFT", inset + used, -top - 10)
            c.offset = titleBottom
        else
            title:SetWidth(available)
            detail:SetWidth(available)
        end
    end
    c.offset = math.max(c.offset, top + 36)
end

function UI.releaseTitle(release, query)
    local title = NS.Highlight(release.version, query)
    if release.yanked then title = "|cffff8080[" .. L("Withdrawn") .. "]|r " .. title end
    if release.headline then title = title .. "  ·  " .. NS.Highlight(release.headline, query) end
    return title
end

local newsTitle = {color="#FFE2A0", gap=12}
local newsLine = {color="#FAF0DB", gap=10}
local newsLabel = {gap=5}

-- Version numbers and change types share the same space. At small scales
-- their text stacks even though the canvas stays 860 units wide.
function UI.readerIndent(inset)
    local available = width - inset - margin
    local gutter = 8 * UI.readerSize(13) + 12
    if available * UI.window:GetScale() < 660 or available - gutter < 34 * NS.DB.fontSize then return 0 end
    return gutter
end

-- The archive reserves the version column even for uncategorized notes.
-- Daily News only needs the space for named change types.
local function columns(release, inset, historyIndent)
    local available = width - inset - margin
    local indent = historyIndent or (release.kinds and UI.readerIndent(inset) or 0)
    local prose = math.min(available - indent, NS.DB.fontSize * 40)
    if release.blocks and not release.blocks[1].markdown then prose = available - indent end
    return available, indent, prose
end

-- Compare neighbouring types only, including the legacy spelling aliases.
-- Never sort, deduplicate or move entries, even for important/security.
local function startsGroup(kinds, i)
    if not kinds then return end
    local kind = NS.Changes[kinds[i]]
    if kind ~= NS.Changes[kinds[i-1]] then return kind end
end

local function newsTag(kind)
    local label = kind == NS.Changes.added and GetLocale() == "deDE" and "New" or kind.label
    return kind.symbol .. " " .. L(label)
end

function UI.newsBody(release, inset, query, historyIndent)
    local available, indent, prose = columns(release, inset, historyIndent)
    local c = UI.window.content
    if release.headline then
        local offset = historyIndent or 0
        UI.text(NS.Highlight(release.headline, query), {size=UI.readerSize(19)},
            inset + offset, available - offset, newsTitle)
    end
    for i, line in ipairs(release.lines) do
        local kind = startsGroup(release.kinds, i)
        local labelBottom
        if kind then
            local top = c.offset
            UI.text(newsTag(kind), {size=UI.readerSize(13), color=kind.color},
                inset, indent > 0 and indent - 12 or available, newsLabel)
            if indent > 0 then
                labelBottom, c.offset = c.offset, top
            end
        end
        local style = release.blocks and release.blocks[i]
        local value = NS.Highlight(line, query)
        if style and style.markdown and (not query or value == safe(line)) then
            value = NS.MarkdownText(style.markdown)
        end
        -- Keep intentional block alignment relative to the full page.
        if style and (style.align == "center" or style.align == "right") then
            UI.text(value, style, inset, available, newsLine)
        else
            UI.text(value, style, inset + indent, prose, newsLine)
        end
        if labelBottom then c.offset = math.max(c.offset, labelBottom) end
    end
end

-- Offscreen rows need no FontStrings. Approximate wrapping until NewsList
-- replaces this estimate with the height measured at the active font scale.
local function estimateLine(length, size, available, layout)
    local lines = math.max(1, math.ceil(length * size * 0.53 / available))
    return math.max(14, lines * size + (lines - 1) * leading(size)) + layout.gap
end

function UI.estimateNewsHeight(release, inset)
    local available, indent, prose = columns(release, inset)
    local height = release.headline and estimateLine(#release.headline, UI.readerSize(19), available, newsTitle) or 0
    for i, line in ipairs(release.lines) do
        local style = release.blocks and release.blocks[i]
        if indent == 0 and startsGroup(release.kinds, i) then
            height = height + math.max(14, UI.readerSize(13)) + newsLabel.gap
        end
        height = height + estimateLine(#line, textSize(style), prose, newsLine)
    end
    return height
end
