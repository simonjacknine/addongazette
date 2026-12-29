local _, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local state = UI.state
local shared = UI.sharedCatalog
local inset, rowHeight, step = 38, 76, 84
local starOn, starOff = "auctionhouse-icon-favorite", "auctionhouse-icon-favorite-off"
-- Retail and Classic use the same portrait frame and scroll area as Daily News.
local tabTop, tabHeight = shared and 40 or 75, shared and 40 or 34
UI.catalogContentTop = shared and 90 or tabTop + tabHeight + 24
local width = (UI.contentWidth - inset*2 - 24) / 2
local headingTop = shared and 16 or 4
-- This last tab is a local view, never a provider category or archive filter.
local tabs = {unpack(UI.categories)}
-- Classic ships INV_Misc_Note_03 but lacks the blank parchment icon.
tabs[#tabs+1] = {"unsupported", L("Unsupported Addons"), UI.isClassic and 134329 or 1505925}

local function plainText(value)
    return (value or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")
        :gsub("|T.-|t", ""):gsub("|A.-|a", ""):gsub("%s+", " "):match("^%s*(.-)%s*$")
end

local function matches(name, title, query)
    return query == "" or NS.Fold(name):find(query,1,true) or NS.Fold(title):find(query,1,true)
end

-- Some clients supply Group for grouped modules in their own AddOnList.
local function hasParent(index, name)
    local parent = C_AddOns.GetAddOnMetadata(index, "Group")
    if not parent or parent == name or parent == "" then
        parent = C_AddOns.GetAddOnMetadata(index, "X-Part-Of")
    end
    return parent and parent ~= "" and parent ~= name and C_AddOns.GetAddOnInfo(parent)
end

-- Never load an addon or write its metadata to the archive.
local function unsupportedAddons(query)
    local entries = {}
    if NS.IsDemo() or not NS.CanListAddOns() then return entries end
    local known = {}
    for _, name in ipairs(NS.Catalog()) do known[name] = true end
    local metadata = C_AddOns.GetAddOnMetadata
    local character = UnitGUID and UnitGUID("player")
    for i = 1, C_AddOns.GetNumAddOns() do
        local name, title, notes, _, reason, security = C_AddOns.GetAddOnInfo(i)
        if name and not known[name] and not name:match("^Blizzard_")
            and security ~= "SECURE" and security ~= "BANNED" and not hasParent(i, name) then
            title = plainText(title)
            local version = plainText(metadata(i, "Version"))
            -- Some titles already end in " v1.2.3". Preserve digits in names like Bartender4.
            if version ~= "" and title:sub(-#version) == version then
                local prefix = title:sub(1, -#version-1)
                if prefix:find(" [vV]?$") then title = prefix:gsub(" [vV]?$", "") end
            end
            if title == "" then title = name end
            if matches(name, title, query) then
                local info = version
                -- GetAddOnInfo alone reports the account-wide load state.
                if character and C_AddOns.IsAddOnLoadable then
                    _, reason = C_AddOns.IsAddOnLoadable(i, character)
                end
                if reason == "DISABLED" then
                    info = (version ~= "" and version .. "  ·  " or "") .. L("Inactive")
                end
                entries[#entries+1] = {name=name, title=title, sort=NS.Fold(title), info=info, notes=plainText(notes),
                    icon=metadata(i, "IconTexture"), atlas=metadata(i, "IconAtlas")}
            end
        end
    end
    table.sort(entries, function(a, b)
        if a.sort == b.sort then return a.name < b.name end
        return a.sort < b.sort
    end)
    return entries
end

local function installedLogo(logo, icon, atlas)
    if icon and icon ~= "" and logo:SetTexture(tonumber(icon) or icon) then return end
    if atlas and atlas ~= "" and UI.hasAtlas(atlas) then
        logo:SetAtlas(atlas, false)
    else
        logo:SetTexture(134400)
    end
end

local function statusLine(name)
    local p = NS.Status(name)
    if p and p.error then return L("Import error") end
    if p and p.ready then
        local count = NS.UnreadCount(name)
        return safe(p.version) .. "  ·  " .. (count > 0 and L("%d unread", count) or L("Active"))
    end
    if C_AddOns and C_AddOns.GetAddOnInfo and C_AddOns.GetAddOnInfo(name) then return L("Inactive") end
    return #NS.Releases(name) > 0 and L("Archived") or L("Inactive")
end

local function leaveCard(card)
    card.backplate:SetAlpha(shared and 0 or 0.25)
    UI.hideTooltip(card)
end

local function clearCard(card)
    leaveCard(card)
    UI.hideTooltip(card.star)
end

local function addCard(name, installed, position, top)
    local c = UI.window.content
    c.cardCount = c.cardCount + 1
    local index = c.cardCount
    local card = c.cards[index]
    if not card then
        card = CreateFrame("Button", nil, c)
        card:SetSize(width, rowHeight)
        card.backplate = card:CreateTexture(nil, "BACKGROUND")
        if UI.hasAtlas("spellbook-item-backplate") then
            card.backplate:SetAtlas("spellbook-item-backplate")
        else
            card.backplate:SetColorTexture(1, 0.96, 0.80, 0.65)
        end
        card.backplate:SetAllPoints(card)
        card.logo = card:CreateTexture(nil, "ARTWORK")
        card.logo:SetSize(UI.logoSize, UI.logoSize)
        card.logo:SetPoint("LEFT", 6, 0)

        card.label = card:CreateFontString(nil, "ARTWORK", "SystemFont_Large")
        card.label:SetJustifyH("LEFT")
        card.label:SetPoint("LEFT", card.logo, "RIGHT", 12, 10)
        card.label:SetMaxLines(2)
        card.label:SetNonSpaceWrap(true)
        if shared then card.label:SetTextColor(1, 0.86, 0.46)
        else card.label:SetTextColor(0.20, 0.11, 0.05) end
        card.info = card:CreateFontString(nil, "ARTWORK", shared and "GameFontHighlight" or "GameFontBlack")
        card.info:SetPoint("BOTTOMLEFT", 66, 8)
        card.info:SetJustifyH("LEFT")
        card.info:SetWordWrap(false)
        if UI.hasAtlas(starOn) and UI.hasAtlas(starOff) then
            card.star = CreateFrame("Button", nil, card)
            card.star:SetSize(28, 28)
            card.star:SetHighlightAtlas(starOn, "ADD")
            if shared then
                -- A second additive pass lifts the grey outline on the dark frame.
                local outline = card.star:CreateTexture(nil, "OVERLAY")
                outline:SetAllPoints(card.star)
                outline:SetAtlas(starOff, false)
                outline:SetBlendMode("ADD")
                card.star.outline = outline
            end
        else
            card.star = UI.button(card, 108)
            card.textSubscription = true
        end
        card.star:SetPoint("RIGHT", -8, 0)
        UI.setPageClick(card.star, function(self)
            UI.hideTooltip(self)
            UI.subscribe(card.addon)
        end)
        card.star:SetScript("OnEnter", function(self)
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(L(NS.IsSubscribed(card.addon) and "Pause subscription" or "Subscribe"))
            GameTooltip:Show()
        end)
        card.star:SetScript("OnLeave", UI.hideTooltip)
        UI.setPageClick(card, function(self)
            UI.hideTooltip(self)
            UI.navigate("catalog", self.addon)
        end)
        card:SetScript("OnEnter", function(self)
            self.backplate:SetAlpha(shared and 0.18 or 1)
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            if self.installed then
                GameTooltip:SetText(safe(self.installed.title))
                local notes = self.installed.notes
                GameTooltip:AddLine(safe(notes ~= "" and notes or self.addon), 1, 1, 1, true)
                GameTooltip:Show()
                return
            end
            local profile = NS.Profile(self.addon)
            GameTooltip:SetText(safe(NS.Title(self.addon)))
            GameTooltip:AddLine(statusLine(self.addon), 1, 0.85, 0.5, true)
            if NS.IsSubscribed(self.addon) then GameTooltip:AddLine(L("Subscribed")) end
            if profile and profile.description then GameTooltip:AddLine(safe(profile.description), 1, 1, 1, true) end
            GameTooltip:Show()
        end)
        card:SetScript("OnLeave", leaveCard)
        card:SetScript("OnHide", clearCard)
        c.cards[index] = card
    end
    local column, row = (position-1) % 2, math.floor((position-1)/2)
    card:SetPoint("TOPLEFT", c, "TOPLEFT", inset + column*(width+24), -top-row*step)
    if card.addon and card.addon ~= name then clearCard(card) end
    card:SetEnabled(not installed)
    card.star:SetShown(not installed)
    card.star:SetEnabled(not installed)
    local textWidth = width - 82 - (installed and 0 or card.star:GetWidth())
    card.label:SetWidth(textWidth)
    card.info:SetWidth(textWidth)
    card.addon, card.installed = name, installed
    card.logo:SetTexCoord(0, 1, 0, 1)
    if installed then
        card.label:SetText(safe(installed.title))
        card.info:SetText(safe(installed.info))
        installedLogo(card.logo, installed.icon, installed.atlas)
    else
        card.label:SetText(safe(NS.Title(name)))
        card.info:SetText(statusLine(name))
        local subscribed = NS.IsSubscribed(name)
        if card.textSubscription then
            card.star:SetText(L(subscribed and "Subscribed" or "Subscribe"))
        else
            card.star:SetNormalAtlas(subscribed and starOn or starOff)
            if card.star.outline then card.star.outline:SetShown(not subscribed) end
        end
        UI.setLogo(card.logo, name)
    end
    local errorState = NS.Status(name) and NS.Status(name).error
    if shared then
        card.info:SetTextColor(1, errorState and 0.48 or 0.9, errorState and 0.45 or 0.79)
    else
        card.info:SetTextColor(errorState and 0.65 or 0.28, 0.13, 0.04)
    end
    if not GameTooltip:IsOwned(card) then card.backplate:SetAlpha(shared and 0 or 0.25) end
    card:Show()
end

-- Keep the full scroll height but bind only the visible two-column rows
-- and a buffer on either side. Scrolling never re-scans installed addons.
local function scrollCards(scroll, offset)
    local w = UI.window
    local list = w.catalogList
    if not list then return end
    local c, viewport = w.content, scroll:GetHeight()
    local y = math.max(0, math.min(offset, list.height - viewport))
    local first = math.max(0, math.floor((y - list.top) / step) - 2) * 2 + 1
    local last = math.min(#list.items, (math.ceil((y + viewport - list.top) / step) + 2) * 2)
    if list.first == first and list.last == last then return end
    list.first, list.last = first, last
    UI.invalidatePress()
    local previous = c.cardCount
    c.cardCount = 0
    for i = first, last do
        local item = list.items[i]
        if list.unsupported then addCard(item.name, item, i, list.top)
        else addCard(item, nil, i, list.top) end
    end
    for i = c.cardCount+1, previous do c.cards[i]:Hide() end
end

local function indexView()
    local w = UI.window
    local c = w.content
    for index, category in ipairs(tabs) do
        local selected = state.category == category[1]
        w.catalogTabs[index]:SetGazetteSelected(selected)
        if selected then w.catalogHeading:SetText(category[2]) end
    end
    local messageWidth = UI.contentWidth - 2*inset
    c.offset = headingTop + 64
    local query = NS.Query(state.catalogQuery)
    local entries, unsupported = {}, state.category == "unsupported"
    if unsupported then
        entries = unsupportedAddons(query)
        if #entries > 0 then
            UI.text(L("Missing patch notes here? You can ask the addon's developer to support Addon Gazette."),
                {color=shared and "#FFE9C6" or "#573514", size=13}, inset, messageWidth)
            c.offset = c.offset + 6
        end
    else
        for _, name in ipairs(NS.Catalog()) do
            local profile = NS.Profile(name)
            local category = profile and profile.category or "other"
            if matches(name, NS.Title(name), query) and (state.category == "all" or state.category == category
                or (state.category == "subscribed" and NS.IsSubscribed(name))) then
                entries[#entries+1] = name
            end
        end
    end
    w.catalogCount:SetText(L("Results: %d", #entries))
    if #entries == 0 then
        local reason = query ~= "" and "No matching addons."
            or state.category == "unsupported" and "No unsupported addons found."
            or state.category == "subscribed" and "No subscribed addons." or "No addons in this category."
        UI.text(L(reason), {color=shared and "#FFE9C6" or "#43230B"}, inset, messageWidth)
    else
        local top = c.offset
        c.offset = top + (math.ceil(#entries / 2)-1)*step + rowHeight
        w.catalogList = {items=entries, unsupported=unsupported, top=top, height=c.offset}
        scrollCards(w.scroll, w.scroll:GetVerticalScroll())
    end
end

local errors = {
    provider_error="The provider failed while loading its notes.",
    invalid_batch="Invalid release data. Check IDs, versions, formats and size limits.",
    invalid_profile="Invalid addon profile. Check the category and logo.",
    unsupported_schema="Unsupported API schema. Use schemaVersion 1.1.",
    invalid_provider="Invalid registration. Check the provider fields.",
}

function UI.toggleHistoryRow(row)
    local name, release = row.group.name, row.release
    if name ~= state.addon or NS.GetRelease(name, release.id) ~= release then return UI.refresh() end
    state.expandedVersions = state.expandedVersions or {}
    state.expandedVersions[release.id] = not row.expanded
    UI.refresh()
end

local function subscription(owner)
    local name = state.addon
    if not NS.IsSubscribed(name) then return UI.subscribe(name) end
    UI.readerMenu(owner, function(root, guard)
        local muted = NS.IsMuted(name)
        root:CreateButton(L(muted and "Enable alerts" or "Mute alerts"), guard(function()
            NS.SetMuted(name, not muted)
            UI.refresh()
        end))
        root:CreateButton(L("Pause subscription"), guard(function() UI.subscribe(name) end))
    end)
end

local function profileHeading(name, w)
    local profile, status = NS.Profile(name), NS.Status(name)
    local info = {}
    if status and not status.error then info[1] = L("Installed: %s", safe(status.version)) end
    if profile and profile.author then info[#info+1] = L("By %s", safe(profile.author)) end
    if profile and profile.locale and profile.locale:sub(1,2) ~= GetLocale():sub(1,2) then
        info[#info+1] = profile.locale
    end
    UI.heading(name, table.concat(info, "  ·  "))
    if profile and profile.description then
        UI.text(safe(profile.description), {size=UI.readerSize(13), color="#E8D9C5"}, 54, UI.contentWidth - 66)
    end
    if status and status.error then
        local code = status.error .. (status.detail and " / " .. status.detail or "")
        UI.text(L(errors[status.error]) .. "  (" .. code .. ")", "warning", 54)
        w.retry:SetShown(status.provider ~= nil)
    elseif not status then
        UI.text(L("This addon has not registered this session."), "date", 54)
    end
end

function UI.drawCatalog()
    local name, w = state.addon, UI.window
    if not name then return indexView() end
    local overview = state.versions
    local subscribed = NS.IsSubscribed(name)
    w.back:Show()
    w.overview:Show()
    w.overview:SetText(L(overview and "Patch notes" or "Version overview"))
    w.subscribe:Show()
    w.subscribe:SetText(L(subscribed and "Subscribed" or "Subscribe"))
    w.subscribe.arrow:SetShown(subscribed)
    UI.setHelp(w.subscribe, safe(NS.Title(name)), L(subscribed and "Manage your subscription and alerts."
        or "Follow the addons you use and read their updates here."))
    profileHeading(name, w)
    UI.divider()

    -- Both views expand in place. Only search hits open an isolated release.
    local function showRelease(release)
        if not overview and w.content.foldCount > 0 then UI.divider() end
        local expanded = state.expandedVersions and state.expandedVersions[release.id]
        if expanded == nil then expanded = not overview end
        if expanded and not w.measureHistory and w.content.labelCount + #release.lines > 64 then
            w.measureHistory = {base=w.content.labelCount}
        end
        UI.historyRow(name, release, expanded, state.releaseId and state.highlight)
    end
    if state.releaseId then
        showRelease(NS.GetRelease(name, state.releaseId))
    else
        local releases = NS.Releases(name)
        if #releases == 0 then UI.text(L("No archived releases."), "date", 54) end
        UI.paginate(releases, overview and 20 or NS.DB.pageSize, showRelease)
    end
    if w.measureHistory then
        w.historyLines, w.measureHistory = w.measureHistory, nil
        UI.scrollHistory(w.scroll, w.scroll:GetVerticalScroll())
    end
    UI.drawHistoryFooter(name)
end

function UI.createCatalog(w)
    w.scroll:HookScript("OnVerticalScroll", scrollCards)
    w.scroll:HookScript("OnVerticalScroll", UI.scrollHistory)
    -- Anchors can settle after the initial draw, without a scroll event.
    w.scroll:HookScript("OnSizeChanged", function(scroll)
        if w.catalogList then scrollCards(scroll, scroll:GetVerticalScroll())
        elseif w.historyLines then UI.scrollHistory(scroll, scroll:GetVerticalScroll()) end
    end)
    if shared then
        w.catalogEdge = w:CreateTexture(nil, "ARTWORK")
        if UI.hasAtlas("_GeneralFrame-HorizontalBar") then
            w.catalogEdge:SetAtlas("_GeneralFrame-HorizontalBar", false)
            w.catalogEdge:SetSize(UI.width - 14, 8)
        else
            w.catalogEdge:SetColorTexture(0.75, 0.55, 0.25, 0.8)
            w.catalogEdge:SetSize(UI.width - 14, 2)
        end
        w.catalogEdge:SetPoint("TOP", w, "TOP", 0, -tabTop-tabHeight)
    else
        w.catalogPaper = w:CreateTexture(nil, "ARTWORK")
        if UI.hasAtlas("spellbook-Page-Right-C60") then
            w.catalogPaper:SetAtlas("spellbook-Page-Right-C60")
        else
            w.catalogPaper:SetColorTexture(0.90, 0.82, 0.65, 1)
        end
        w.catalogPaper:SetPoint("TOPLEFT", 7, -65)
        w.catalogPaper:SetPoint("BOTTOMRIGHT", -7, 9)
    end
    w.catalogTabs = {}
    for index, category in ipairs(tabs) do
        local button = UI.categoryTab(w, category[3], category[2], tabHeight)
        local x = 76+(index-1)*(shared and 50 or 46)+(index>1 and 12 or 0)
        if category[1] == "unsupported" then
            w.unsupportedTab = button
            x = x + 12
            local divider = button:CreateTexture(nil, "ARTWORK")
            divider:SetColorTexture(0.75,0.55,0.25,0.8)
            divider:SetSize(2, 26)
            divider:SetPoint("RIGHT", button, "LEFT", -5, -1)
        end
        button:SetPoint("TOPLEFT", x, -tabTop)
        button:SetScript("OnClick", function()
            state.category, state.page = category[1], 1
            UI.refresh(true)
        end)
        w.catalogTabs[index] = button
    end
    w.subscriptionDivider = w:CreateTexture(nil, "ARTWORK")
    w.subscriptionDivider:SetColorTexture(0.75,0.55,0.25,0.8)
    w.subscriptionDivider:SetSize(2, 26)
    w.subscriptionDivider:SetPoint("LEFT", w.catalogTabs[1], "RIGHT", 5, -1)

    local c = w.content
    w.catalogHeading = c:CreateFontString(nil, "ARTWORK", "SystemFont_Huge2")
    w.catalogHeading:SetPoint("TOPLEFT", inset, -headingTop)
    if shared then w.catalogHeading:SetTextColor(1, 0.82, 0)
    else w.catalogHeading:SetTextColor(0.22, 0.12, 0.06) end
    w.catalogCount = c:CreateFontString(nil, "ARTWORK", shared and "GameFontHighlight" or "GameFontBlack")
    w.catalogCount:SetPoint("RIGHT", w.catalogHeading, "LEFT", UI.contentWidth - 2*inset, 0)
    w.catalogDivider = c:CreateTexture(nil, "ARTWORK")
    if shared then
        w.catalogDivider:SetTexture("Interface/Common/UI-TooltipDivider-Transparent")
        w.catalogDivider:SetVertexColor(1, 0.79, 0.41, 0.75)
        w.catalogDivider:SetSize(UI.contentWidth - 36, 10)
    elseif UI.hasAtlas("spellbook-divider") then
        w.catalogDivider:SetAtlas("spellbook-divider")
        w.catalogDivider:SetSize(UI.contentWidth - 36, 11)
    else
        w.catalogDivider:SetColorTexture(0.38, 0.25, 0.12, 0.75)
        w.catalogDivider:SetSize(UI.contentWidth - 36, 2)
    end
    w.catalogDivider:SetPoint("TOPLEFT", 18, -headingTop-38)

    w.catalogSearch = UI.searchBox(w, "catalogQuery", 265)
    w.catalogSearch:SetPoint("RIGHT", w, "TOPRIGHT", -50, -tabTop - tabHeight / 2)
    w.back = UI.newsButton(w.newsHeader, 94, "‹  " .. L("Back"), UI.back)
    w.back:SetPoint("LEFT", 23, 0)
    w.subscribe = UI.newsButton(w.newsHeader, 124, "", subscription)
    w.subscribe:SetPoint("RIGHT", -8, 0)
    w.subscribe.arrow = UI.newsViewArrow(w.subscribe)
    w.overview = UI.newsButton(w.newsHeader, 170, "", UI.toggleVersions)
    w.overview:SetPoint("RIGHT", w.subscribe, "LEFT", -8, 0)
    w.retry = UI.newsButton(w.newsHeader, 152, L("Retry import"), function()
        NS.Retry(state.addon)
        UI.refresh()
    end)
    w.retry:SetPoint("LEFT", w.back, "RIGHT", 8, 0)
end
