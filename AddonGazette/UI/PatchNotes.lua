-- Shared, pooled content for a single page. Keep references to providers
-- and click callbacks only while a widget belongs to the displayed page.
local _, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local width = UI.contentWidth
local roles = {
    heading = {size=22, color="#FFD100"}, title = {size=19, color="#FFDF80"},
    version = {size=18, color="#FFDF80"}, date = {size=12, color="#AAAAAA"},
    warning = {color="#FF8080"}, unread = {color="#70DD70"},
}

-- A frame may represent another addon or release by mouse-up. Only accept
-- a press from the same rendering. Keyboard clicks have no mouse-down.
local revision = 0
local pools = {"label", "button", "card", "logo", "action", "rule", "fold"}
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
            if key == "fold" and GameTooltip:IsOwned(item) then GameTooltip:Hide() end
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
        rule:SetTexture("Interface/Common/UI-TooltipDivider-Transparent")
        rule:SetVertexColor(1, 0.79, 0.41, 0.75)
        rule:SetSize(width, 10)
        c.rules[c.ruleCount] = rule
    end
    rule:SetPoint("TOPLEFT", 0, -c.offset)
    rule:Show()
    c.offset = c.offset + 18
end

local function applyFont(label, style)
    local preset = style and NS.BlockFonts[style.font] or "GameFontHighlight"
    local font = _G[preset]
    label:SetFontObject(preset)
    local file, _, flags = font:GetFont()
    local size = style and style.size or NS.DB.fontSize
    label:SetFont(file, size, flags)
    if style and style.italicFont then
        local ok, applied = pcall(label.SetFont, label, style.italicFont, size, flags)
        if not ok or not applied then label:SetFont(file, size, flags) end
    end
    local r, g, b, a = GameFontHighlight:GetTextColor()
    if style and style.color then
        local rgb = tonumber(style.color:sub(2), 16)
        r, g, b = math.floor(rgb / 65536) / 255, math.floor(rgb / 256) % 256 / 255, rgb % 256 / 255
    end
    label:SetTextColor(r, g, b, a)
    return r, g, b, a
end

function UI.text(value, role, inset, columnWidth)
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
    local r, g, b, a = applyFont(label, style)
    label:SetText(value)
    label:Show()
    c.offset = c.offset + math.max(14, math.ceil(label:GetStringHeight())) + 7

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
end

local function activate(self) self.activate() end

function UI.actions(items)
    local c, x = UI.window.content, 0
    for _, item in ipairs(items) do
        local buttonWidth = math.min(item[2], width)
        if x > 0 and x + buttonWidth > width then
            x = 0
            c.offset = c.offset + 30
        end
        c.actionCount = c.actionCount + 1
        local button = c.actions[c.actionCount]
        if not button then
            button = UI.button(c, buttonWidth)
            UI.setPageClick(button, activate)
            c.actions[c.actionCount] = button
        end
        button:SetWidth(buttonWidth)
        button:SetPoint("TOPLEFT", c, "TOPLEFT", x, -c.offset)
        button:SetText(item[1])
        button.activate = item[3]
        button:Show()
        x = x + buttonWidth + 8
    end
    c.offset = c.offset + 42
end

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

function UI.heading(name)
    local c = UI.window.content
    c.logoCount = c.logoCount + 1
    local logo = c.logos[c.logoCount]
    if not logo then
        logo = c:CreateTexture(nil, "ARTWORK")
        logo:SetSize(UI.logoSize, UI.logoSize)
        c.logos[c.logoCount] = logo
    end
    local top = c.offset
    logo:SetPoint("TOPLEFT", c, "TOPLEFT", 0, -top)
    UI.setLogo(logo, name)
    logo:Show()
    c.offset = top + 10
    UI.text(safe(NS.Title(name)), "title", UI.logoSize+12)
    c.offset = math.max(c.offset, top + UI.logoSize + 8)
end

function UI.releaseTitle(release, query)
    local title = NS.Highlight(release.version, query)
    if release.yanked then title = "|cffff8080[" .. L("Withdrawn") .. "]|r " .. title end
    if release.headline then title = title .. "  ·  " .. NS.Highlight(release.headline, query) end
    return title
end

-- Both columns wrap independently. Advance by the taller of the two.
local function changeRow(kind, value)
    local c = UI.window.content
    local top, tagWidth = c.offset, NS.DB.fontSize * 8
    UI.text(kind.symbol .. " " .. L(kind.label), kind, 0, tagWidth)
    local tagBottom = c.offset
    c.offset = top
    UI.text(value, nil, tagWidth + 12)
    c.offset = math.max(tagBottom, c.offset) + 3
end

function UI.releaseBody(release, query)
    local c = UI.window.content
    c.offset = c.offset + 6
    for i, line in ipairs(release.lines) do
        local style = release.blocks and release.blocks[i]
        local value = NS.Highlight(line, query)
        if style and style.markdown and (not query or value == safe(line)) then
            value = NS.MarkdownText(style.markdown)
        end
        if release.kinds then
            changeRow(NS.Changes[release.kinds[i]], value)
        else
            UI.text(value, style)
        end
    end
    c.offset = c.offset + 8
end

function UI.release(release, collapsed, query)
    UI.text(UI.releaseTitle(release, query), "version")
    local metadata = release.date and safe(release.date)
    if release.locale then
        metadata = metadata and metadata .. "  ·  " .. release.locale or release.locale
    end
    if metadata then UI.text(metadata, "date") end
    if not collapsed then UI.releaseBody(release, query) end
end
