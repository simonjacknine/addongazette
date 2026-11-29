-- Main Gazette window. The view state and pooled widgets stay local to this
-- module. Archive reads and writes go through the addon namespace.
local _, NS = ...

local de = GetLocale() == "deDE"
local function tr(english, german)
    return de and german or english
end

local WIDTH, HEIGHT = 820, 520
local CONTENT_WIDTH = WIDTH - 80
local PAGE_SIZE, LOGO_SIZE = 35, 44
local CATALOG_INSET, SPELLBOOK_ROW_HEIGHT, SPELLBOOK_ROW_STEP = 51, 60, 69
local FALLBACK_LOGO = 133741
local categories = {
    { "subscribed", tr("Subscribed", "Abonniert"), 133471 },
    { "all", tr("All", "Alle"), 133741 },
    { "quests", tr("Quests & Leveling", "Quests & Leveln"), 134269 },
    { "combat", tr("Combat", "Kampf"), 135274 },
    { "interface", tr("Interface", "Oberfläche"), 134063 },
    { "utility", tr("Utilities", "Werkzeuge"), 134520 },
    { "other", tr("Other", "Sonstige"), 134400 },
}
local tabs = {
    { key = "news", label = "Daily News", icon = "Interface/Icons/UI_Chat" },
    { key = "catalog", label = tr("Addon Catalog", "Addon-Katalog"), icon = 133741 },
    { key = "search", label = tr("Search", "Suche"), icon = 134441 },
}

local window, refresh
local state = { view = "news", page = 1, category = "all" }
local headingFont, bodyFont = "GameFontNormalLarge", "GameFontHighlight"
local safe = NS.SafeText

local function createButton(parent, width, handler)
    local button = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
    button:SetSize(width, 24)
    button:SetScript("OnClick", handler)
    return button
end

local function selectView(view, addon, release, versions)
    state.view, state.addon, state.release, state.page = view, addon, release, 1
    state.versions = versions
    window.search:ClearFocus()
    refresh(true)
end

local function formatLabel(label, value, font, style)
    label:SetFontObject(font)
    local align = style and NS.BlockAlignment[style.align] or "LEFT"
    label:SetJustifyH(align)
    if label.underline then label.underline:Hide() end
    if not style and not label.gazetteStyled then
        label:SetText(value)
        return
    end

    local template = _G[style and NS.BlockFonts[style.font] or font]
    local file, size, flags = template:GetFont()
    size = style and style.size or size
    label:SetFont(file, size, flags)
    if style and style.italicFont then
        local ok, applied = pcall(label.SetFont, label, style.italicFont, size, flags)
        if not ok or not applied then label:SetFont(file, size, flags) end
    end

    local r, g, b, a = _G[font]:GetTextColor()
    if style and style.color then
        local rgb = tonumber(style.color:sub(2), 16)
        r, g, b = math.floor(rgb / 65536) / 255, math.floor(rgb / 256) % 256 / 255, rgb % 256 / 255
    end
    label:SetTextColor(r, g, b, a)
    label:SetText(value)
    label.gazetteStyled = style ~= nil

    if style and style.underline then
        local line = label.underline or window.content:CreateTexture(nil, "ARTWORK")
        label.underline = line
        local wrapped = math.min(CONTENT_WIDTH, label:GetWrappedWidth())
        local remaining = CONTENT_WIDTH - wrapped
        local offset = align == "RIGHT" and remaining or (align == "CENTER" and remaining / 2 or 0)
        line:SetPoint("TOPLEFT", label, "BOTTOMLEFT", offset, -1)
        line:SetSize(math.max(1, wrapped), 1)
        line:SetColorTexture(r, g, b, a)
        line:Show()
    end
end

local function appendLabel(value, font, style, inset)
    local content = window.content
    local index = content.labelCount + 1
    content.labelCount = index
    local label = content.labels[index]
    if not label then
        label = content:CreateFontString(nil, "ARTWORK", bodyFont)
        label:SetJustifyH("LEFT")
        label:SetJustifyV("TOP")
        label:SetWidth(CONTENT_WIDTH)
        content.labels[index] = label
    end
    label:SetWidth(CONTENT_WIDTH - (inset or 0))
    label:SetPoint("TOPLEFT", content, "TOPLEFT", inset or 0, -content.offset)
    formatLabel(label, value, font or bodyFont, style)
    label:Show()
    content.offset = content.offset + math.max(14, math.ceil(label:GetStringHeight())) + 7
end

local function appendLink(label, handler)
    local content = window.content
    local index = content.buttonCount + 1
    content.buttonCount = index
    local button = content.buttons[index]
    if not button then
        button = createButton(content, CONTENT_WIDTH, function(self) self.activate() end)
        content.buttons[index] = button
    end
    button:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -content.offset)
    button:SetText(label)
    button.activate = handler
    button:Show()
    content.offset = content.offset + 30
end

local function releaseTitle(release)
    local title = safe(release.version)
    if release.headline then title = title .. "  ·  " .. safe(release.headline) end
    return title
end

local function appendRelease(release)
    local title = releaseTitle(release)
    if release.date then title = title .. "  ·  " .. safe(release.date) end
    appendLabel(title, "GameFontNormal")
    if release.blocks then
        for index, line in ipairs(release.lines) do
            local style = release.blocks[index]
            local value = style.markdown and NS.MarkdownText(style.markdown) or safe(line)
            appendLabel(value, bodyFont, style)
        end
        window.content.offset = window.content.offset + 10
        return
    end
    local block, bytes = {}, 0
    for _, line in ipairs(release.lines) do
        local escaped = safe(line)
        if bytes > 0 and bytes + #escaped + 1 > 3000 then
            appendLabel(table.concat(block, "\n"))
            block, bytes = {}, 0
        end
        block[#block + 1] = escaped
        bytes = bytes + #escaped + 1
    end
    appendLabel(table.concat(block, "\n"))
    window.content.offset = window.content.offset + 10
end

local function paginate(entries, draw)
    local pages = math.max(1, math.ceil(#entries / PAGE_SIZE))
    state.page = math.min(pages, state.page)
    local showPages = pages > 1
    window.previous:SetShown(showPages)
    window.next:SetShown(showPages)
    window.previous:SetEnabled(state.page > 1)
    window.next:SetEnabled(state.page < pages)
    window.page:SetShown(showPages)
    window.page:SetText(("%d / %d"):format(state.page, pages))
    for index = (state.page - 1) * PAGE_SIZE + 1, math.min(#entries, state.page * PAGE_SIZE) do
        draw(entries[index])
    end
end

local function setLogo(texture, name)
    local profile = NS.Profile(name)
    texture:SetTexture(FALLBACK_LOGO)
    if profile and profile.logo and not texture:SetTexture(profile.logo) then
        texture:SetTexture(FALLBACK_LOGO)
    end
end

local function appendAddonHeading(name)
    local content = window.content
    local index = content.logoCount + 1
    content.logoCount = index
    local logo = content.logos[index]
    if not logo then
        logo = content:CreateTexture(nil, "ARTWORK")
        logo:SetSize(LOGO_SIZE, LOGO_SIZE)
        content.logos[index] = logo
    end
    local top = content.offset
    logo:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -top)
    setLogo(logo, name)
    logo:Show()
    content.offset = top + 10
    appendLabel(safe(NS.Title(name)), headingFont, nil, LOGO_SIZE + 12)
    content.offset = math.max(content.offset, top + LOGO_SIZE + 8)
end

local function drawNews()
    local news = NS.News()
    window.approve:SetShown(#news > 0)
    if #news == 0 then
        appendLabel(tr("No unread news from your subscriptions. Manage subscriptions in the Addon Catalog.",
            "Keine ungelesenen Meldungen aus deinen Abos. Im Addon-Katalog kannst du Abos verwalten."))
    end
    for _, post in ipairs(news) do
        appendAddonHeading(post.name)
        for _, release in ipairs(post.releases) do appendRelease(release) end
    end
end

local function appendCatalogCard(name)
    local content = window.content
    local index = content.cardCount + 1
    content.cardCount = index
    local card = content.cards[index]
    local width = (CONTENT_WIDTH - CATALOG_INSET * 2 - 24) / 2
    if not card then
        card = CreateFrame("Button", nil, content)
        card:SetSize(width, SPELLBOOK_ROW_HEIGHT)
        card.backplate = card:CreateTexture(nil, "BACKGROUND")
        card.backplate:SetAtlas("spellbook-item-backplate")
        card.backplate:SetAllPoints(card)
        card.backplate:SetAlpha(0.25)
        card.logo = card:CreateTexture(nil, "ARTWORK")
        card.logo:SetSize(LOGO_SIZE, LOGO_SIZE)
        card.logo:SetPoint("LEFT", 4, 0)
        local rim = card:CreateTexture(nil, "OVERLAY")
        rim:SetAtlas("spellbook-item-iconframe-c60")
        rim:SetSize(LOGO_SIZE + 8, LOGO_SIZE + 8)
        rim:SetPoint("CENTER", card.logo, "CENTER")
        local hover = card:CreateTexture(nil, "HIGHLIGHT")
        hover:SetAtlas("spellbook-item-iconframe-hover")
        hover:SetBlendMode("ADD")
        hover:SetAlpha(0.25)
        hover:SetAllPoints(rim)
        card.label = card:CreateFontString(nil, "ARTWORK", "SystemFont_Large")
        card.label:SetJustifyH("LEFT")
        card.label:SetPoint("LEFT", card.logo, "RIGHT", 12, 0)
        card.label:SetWidth(width - LOGO_SIZE - 24)
        if SPELLBOOK_FONT_COLOR then card.label:SetTextColor(SPELLBOOK_FONT_COLOR:GetRGB()) end
        card:SetScript("OnClick", function(self)
            if GameTooltip and GameTooltip:IsOwned(self) then GameTooltip:Hide() end
            selectView("catalog", self.addon)
        end)
        card:SetScript("OnEnter", function(self)
            self.backplate:SetAlpha(1)
            local profile = NS.Profile(self.addon)
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(safe(NS.Title(self.addon)))
            if profile and profile.description then GameTooltip:AddLine(safe(profile.description), 1, 1, 1, true) end
            GameTooltip:Show()
        end)
        local function hideTooltip(self)
            self.backplate:SetAlpha(0.25)
            if GameTooltip and GameTooltip:IsOwned(self) then GameTooltip:Hide() end
        end
        card:SetScript("OnLeave", hideTooltip)
        card:SetScript("OnHide", hideTooltip)
        content.cards[index] = card
    end
    local column, row = (index - 1) % 2, math.floor((index - 1) / 2)
    card:SetPoint("TOPLEFT", content, "TOPLEFT",
        CATALOG_INSET + column * (width + 24), -content.offset - row * SPELLBOOK_ROW_STEP)
    card.addon = name
    card.label:SetText(safe(NS.Title(name)))
    setLogo(card.logo, name)
    card:Show()
end

local function drawCatalog()
    local name = state.addon
    if not name then
        local names = {}
        for _, addon in ipairs(NS.Catalog()) do
            local profile = NS.Profile(addon)
            local category = profile and profile.category or "other"
            if state.category == "all" or state.category == category
                or (state.category == "subscribed" and NS.IsSubscribed(addon)) then
                names[#names + 1] = addon
            end
        end
        for index, category in ipairs(categories) do
            local button = window.catalogTabs[index]
            button:Show()
            button:SetTabSelected(state.category == category[1])
            if category[1] == state.category then
                window.catalogHeading:SetText(category[2])
            end
        end
        window.content.offset = SPELLBOOK_ROW_STEP
        if #names == 0 then
            local empty = state.category == "subscribed"
                and tr("No subscribed addons.", "Keine abonnierten Addons.")
                or tr("No addons in this category.", "Keine Addons in dieser Kategorie.")
            appendLabel(empty, "GameFontBlack", nil, CATALOG_INSET)
        end
        for _, addon in ipairs(names) do appendCatalogCard(addon) end
        local rows = math.ceil(window.content.cardCount / 2)
        if rows > 0 then
            window.content.offset = window.content.offset + (rows - 1) * SPELLBOOK_ROW_STEP + SPELLBOOK_ROW_HEIGHT
        end
        return
    end

    window.back:Show()
    window.overview:Show()
    window.overview:SetText(state.versions and not state.release and tr("Full history", "Alle Patchnotes")
        or tr("Version overview", "Versionsübersicht"))
    window.subscribe:Show()
    window.subscribe:SetText(NS.IsSubscribed(name) and tr("Pause subscription", "Abo pausieren")
        or tr("Subscribe", "Abonnieren"))
    appendAddonHeading(name)
    local status = NS.Status(name)
    if status and status.error then
        appendLabel(tr("Patch notes could not be loaded.", "Patchnotes konnten nicht abgerufen werden."))
        window.retry:Show()
    elseif status then
        appendLabel(tr("Installed: ", "Installiert: ") .. safe(status.version))
    else
        appendLabel(tr("The addon has not registered this session.", "Das Addon hat sich in dieser Sitzung noch nicht registriert."))
    end

    if state.release then
        appendRelease(state.release)
        return
    end

    local releases = NS.Releases(name)
    if #releases == 0 then
        appendLabel(tr("No archived releases.", "Keine Releases im Archiv."))
    end
    if state.versions then
        paginate(releases, function(release)
            appendLink(releaseTitle(release), function() selectView("catalog", name, release, true) end)
        end)
    else
        for _, release in ipairs(releases) do appendRelease(release) end
    end
end

local function drawSearch()
    if not state.query or not state.query:find("%S") then
        appendLabel(tr("Search by addon name, version, headline or patch notes.",
            "Suche nach Addon-Name, Version, Schlagzeile oder Patchnotes."))
        return
    end
    local results = NS.Search(state.query)
    if #results == 0 then
        appendLabel(tr("No matching releases.", "Keine passenden Releases gefunden."))
    end
    paginate(results, function(hit)
        appendLink(safe(NS.Title(hit.name)) .. "  ·  " .. releaseTitle(hit.release),
            function() selectView("catalog", hit.name, hit.release) end)
    end)
end

local draw = { news = drawNews, catalog = drawCatalog, search = drawSearch }

refresh = function(resetScroll)
    if not window then return end
    local content = window.content
    content.offset, content.labelCount, content.buttonCount = 0, 0, 0
    content.cardCount, content.logoCount = 0, 0
    local catalogIndex = state.view == "catalog" and not state.addon
    window.catalogPaper:SetShown(catalogIndex)
    window.subscriptionDivider:SetShown(catalogIndex)
    window.scroll:SetPoint("TOPLEFT", 26, catalogIndex and -125 or -86)
    window.catalogHeading:SetShown(catalogIndex)
    window.catalogDivider:SetShown(catalogIndex)
    for _, button in ipairs(window.catalogTabs) do button:Hide() end
    window.approve:Hide()
    window.back:Hide()
    window.overview:Hide()
    window.subscribe:Hide()
    window.retry:Hide()
    window.previous:Hide()
    window.next:Hide()
    window.page:Hide()
    window.auto:SetShown(state.view == "news" and not NS.IsDemo())
    window.autoLabel:SetShown(state.view == "news" and not NS.IsDemo())
    window.auto:SetChecked(NS.DB.autoOpen == true)
    window.search:SetShown(state.view == "search")
    for _, tab in ipairs(tabs) do
        local selected = tab.key == state.view
        tab.frame:SetChecked(selected)
        if selected then
            local title = NS.IsDemo() and "Addon Gazette Dev Demo" or "Addon Gazette"
            window:SetTitle(title .. "  ·  " .. tab.label)
        end
    end
    draw[state.view]()
    for index = content.labelCount + 1, #content.labels do
        local label = content.labels[index]
        label:Hide()
        if label.underline then label.underline:Hide() end
    end
    for index = content.buttonCount + 1, #content.buttons do
        content.buttons[index].activate = nil
        content.buttons[index]:Hide()
    end
    for index = content.cardCount + 1, #content.cards do content.cards[index]:Hide() end
    for index = content.logoCount + 1, #content.logos do content.logos[index]:Hide() end
    content:SetHeight(math.max(1, content.offset))
    if resetScroll then window.scroll:SetVerticalScroll(0) end
end

local function createWindow()
    window = CreateFrame("Frame", "AddonGazetteWindow", UIParent, "PortraitFrameTemplate")
    window:Hide()
    window:SetSize(WIDTH, HEIGHT)
    window:SetPoint("CENTER", -26, 0)
    window:SetFrameStrata("DIALOG")
    window:EnableMouse(true)
    window:SetClampedToScreen(true)
    window:SetPortraitTextureRaw(133741)
    tinsert(UISpecialFrames, window:GetName())

    for index, data in ipairs(tabs) do
        local tab = CreateFrame("Frame", nil, window, "LargeSideTabButtonTemplate")
        data.frame = tab
        tab:SetFrameLevel(window:GetFrameLevel() + 2)
        tab:EnableMouse(true)
        tab.Icon:SetTexture(data.icon)
        tab:SetFillToInterior(true)
        tab.tooltipText = data.label
        if index == 1 then
            tab:SetPoint("TOPLEFT", window, "TOPRIGHT", 0, -58)
        else
            tab:SetPoint("TOPLEFT", tabs[index - 1].frame, "BOTTOMLEFT", 0, -2)
        end
        tab:SetCustomOnMouseUpHandler(function(_, button, inside)
            if button == "LeftButton" and inside then selectView(data.key) end
        end)
    end

    window.catalogPaper = window:CreateTexture(nil, "ARTWORK")
    window.catalogPaper:SetAtlas("spellbook-Page-Right-C60")
    window.catalogPaper:SetPoint("TOPLEFT", 7, -61)
    window.catalogPaper:SetPoint("BOTTOMRIGHT", -7, 9)
    window.catalogTabs = {}
    for index, category in ipairs(categories) do
        local button = CreateFrame("Button", nil, window, "TabSystemTopButtonTemplate")
        button:SetSize(44, 34)
        button:HandleRotation()
        button.Icon:SetTexture(category[3])
        button.Icon:Show()
        button.IconMask:Show()
        button:SetSquareMode(true)
        button:SetTooltipText(category[2])
        local spaceAfterSubscriptions = index > 1 and 12 or 0
        button:SetPoint("BOTTOMLEFT", window, "TOPLEFT", 70 + (index - 1) * 46 + spaceAfterSubscriptions, -76)
        button:SetScript("OnClick", function()
            state.category, state.page = category[1], 1
            refresh(true)
        end)
        window.catalogTabs[index] = button
    end
    window.subscriptionDivider = window:CreateTexture(nil, "ARTWORK")
    window.subscriptionDivider:SetAtlas("housing-basic-vertical-divider")
    window.subscriptionDivider:SetSize(3, 26)
    window.subscriptionDivider:SetPoint("LEFT", window.catalogTabs[1], "RIGHT", 5, -1)

    local scroll = CreateFrame("ScrollFrame", "AddonGazetteScrollFrame", window, "ScrollFrameTemplate")
    scroll.ScrollBar:SetHideIfUnscrollable(true)
    scroll:SetPoint("TOPLEFT", 26, -86)
    scroll:SetPoint("BOTTOMRIGHT", -48, 58)
    scroll:EnableMouseWheel(true)
    local content = CreateFrame("Frame", nil, scroll)
    content:SetSize(CONTENT_WIDTH, 1)
    content.labels, content.buttons, content.cards, content.logos = {}, {}, {}, {}
    scroll:SetScrollChild(content)
    window.scroll, window.content = scroll, content
    window.catalogHeading = content:CreateFontString(nil, "ARTWORK", "SystemFont_Huge2")
    window.catalogHeading:SetJustifyH("LEFT")
    window.catalogHeading:SetPoint("LEFT", content, "TOPLEFT",
        CATALOG_INSET - 8, 14 - SPELLBOOK_ROW_HEIGHT / 2)
    if SPELLBOOK_FONT_COLOR then window.catalogHeading:SetTextColor(SPELLBOOK_FONT_COLOR:GetRGB()) end
    window.catalogDivider = content:CreateTexture(nil, "ARTWORK")
    window.catalogDivider:SetAtlas("spellbook-divider")
    window.catalogDivider:SetSize(CONTENT_WIDTH - 2 * (CATALOG_INSET - 32), 11)
    window.catalogDivider:SetPoint("BOTTOMLEFT", content, "TOPLEFT", CATALOG_INSET - 32, -SPELLBOOK_ROW_HEIGHT)

    window.search = CreateFrame("EditBox", nil, window, "SearchBoxTemplate")
    window.search:SetSize(295, 24)
    window.search:SetPoint("TOPLEFT", 68, -49)
    window.search:SetMaxLetters(100)
    window.search:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    window.search:HookScript("OnTextChanged", function(self)
        if state.view == "search" then
            state.query, state.page = self:GetText(), 1
            refresh(true)
        end
    end)

    window.back = createButton(window, 95, function()
        if state.release then
            selectView("catalog", state.addon, nil, state.versions)
        elseif state.versions then
            selectView("catalog", state.addon)
        else
            selectView("catalog")
        end
    end)
    window.back:SetPoint("TOPLEFT", 68, -49)
    window.back:SetText(tr("Back", "Zurück"))

    window.overview = createButton(window, 152, function()
        selectView("catalog", state.addon, nil, state.release ~= nil or not state.versions)
    end)
    window.overview:SetPoint("LEFT", window.back, "RIGHT", 8, 0)

    window.subscribe = createButton(window, 160, function()
        NS.SetSubscribed(state.addon, not NS.IsSubscribed(state.addon))
        refresh()
    end)
    window.subscribe:SetPoint("LEFT", window.overview, "RIGHT", 8, 0)
    window.retry = createButton(window, 144, function()
        NS.Retry(state.addon)
        refresh()
    end)
    window.retry:SetPoint("LEFT", window.subscribe, "RIGHT", 8, 0)
    window.retry:SetText(tr("Retry import", "Erneut abrufen"))

    window.auto = CreateFrame("CheckButton", nil, window, "UICheckButtonTemplate")
    window.auto:SetPoint("BOTTOMLEFT", 22, 15)
    window.auto:SetScript("OnClick", function(self) NS.DB.autoOpen = self:GetChecked() and true or nil end)
    window.autoLabel = window:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    window.autoLabel:SetPoint("LEFT", window.auto, "RIGHT", 2, 0)
    window.autoLabel:SetText(tr("Open automatically at login", "Beim Login automatisch öffnen"))

    window.approve = createButton(window, 178, function()
        NS.MarkRead(NS.News())
        refresh(true)
    end)
    window.approve:SetPoint("BOTTOMRIGHT", -22, 19)
    window.approve:SetText(tr("Mark as read", "Als gelesen markieren"))

    window.previous = CreateFrame("Button", nil, window, "PagingControlsPrevPageButtonTemplate")
    window.previous:SetScript("OnClick", function()
        state.page = state.page - 1
        refresh(true)
    end)
    window.next = CreateFrame("Button", nil, window, "PagingControlsNextPageButtonTemplate")
    window.next:SetScript("OnClick", function()
        state.page = state.page + 1
        refresh(true)
    end)
    window.next:SetPoint("BOTTOMRIGHT", -48, 18)
    window.previous:SetPoint("RIGHT", window.next, "LEFT", -5, 0)
    window.page = window:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    window.page:SetPoint("RIGHT", window.previous, "LEFT", -10, 0)
end

function NS.IsOpen()
    return window and window:IsShown()
end

function NS.Refresh()
    if NS.IsOpen() then refresh() end
end

function NS.Open(view)
    if not window then createWindow() end
    window:SetScale(math.min(1, UIParent:GetWidth() / (WIDTH + 116), UIParent:GetHeight() / (HEIGHT + 40)))
    if view then
        state.category = "all"
        selectView(view)
    else
        refresh()
    end
    window:Show()
end

function NS.Toggle()
    if NS.IsOpen() then window:Hide() else NS.Open() end
end