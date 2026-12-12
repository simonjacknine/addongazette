local _, NS = ...
local UI, L, safe = NS.UI, NS.L, NS.SafeText
local state = UI.state
local inset, rowHeight, step = 38, 76, 84
local width = (UI.contentWidth - inset*2 - 24) / 2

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

local function hideTooltip(card)
    card.backplate:SetAlpha(0.25)
    if GameTooltip:IsOwned(card) or GameTooltip:IsOwned(card.star) then GameTooltip:Hide() end
end

local function addCard(name)
    local c = UI.window.content
    c.cardCount = c.cardCount + 1
    local index = c.cardCount
    local card = c.cards[index]
    if not card then
        card = CreateFrame("Button", nil, c)
        card:SetSize(width, rowHeight)
        card.backplate = card:CreateTexture(nil, "BACKGROUND")
        card.backplate:SetAtlas("spellbook-item-backplate")
        card.backplate:SetAllPoints(card)
        card.backplate:SetAlpha(0.25)
        card.logo = card:CreateTexture(nil, "ARTWORK")
        card.logo:SetSize(UI.logoSize, UI.logoSize)
        card.logo:SetPoint("LEFT", 6, 0)
        local rim = card:CreateTexture(nil, "OVERLAY")
        local special = C_Texture and C_Texture.GetAtlasInfo("spellbook-item-iconframe-c60")
        rim:SetAtlas(special and "spellbook-item-iconframe-c60" or "spellbook-item-iconframe")
        rim:SetSize(UI.logoSize+8, UI.logoSize+8)
        rim:SetPoint("CENTER", card.logo, "CENTER")
        local hover = card:CreateTexture(nil, "HIGHLIGHT")
        hover:SetAtlas("spellbook-item-iconframe-hover")
        hover:SetBlendMode("ADD")
        hover:SetAlpha(0.25)
        hover:SetAllPoints(rim)

        card.label = card:CreateFontString(nil, "ARTWORK", "SystemFont_Large")
        card.label:SetJustifyH("LEFT")
        card.label:SetPoint("LEFT", card.logo, "RIGHT", 12, 10)
        card.label:SetWidth(width - 110)
        card.label:SetMaxLines(2)
        card.label:SetNonSpaceWrap(true)
        card.label:SetTextColor(0.20, 0.11, 0.05)
        card.info = card:CreateFontString(nil, "ARTWORK", "GameFontBlack")
        card.info:SetPoint("BOTTOMLEFT", 66, 8)
        card.info:SetJustifyH("LEFT")
        card.info:SetWidth(width - 110)
        card.info:SetWordWrap(false)
        card.star = CreateFrame("Button", nil, card)
        card.star:SetSize(28, 28)
        card.star:SetPoint("RIGHT", -8, 0)
        card.star:SetHighlightAtlas("auctionhouse-icon-favorite", "ADD")
        UI.setPageClick(card.star, function()
            GameTooltip:Hide()
            UI.subscribe(card.addon)
        end)
        card.star:SetScript("OnEnter", function(self)
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(L(NS.IsSubscribed(card.addon) and "Pause subscription" or "Subscribe"))
            GameTooltip:Show()
        end)
        card.star:SetScript("OnLeave", function() GameTooltip:Hide() end)
        UI.setPageClick(card, function(self)
            GameTooltip:Hide()
            UI.navigate("catalog", self.addon)
        end)
        card:SetScript("OnEnter", function(self)
            self.backplate:SetAlpha(1)
            local profile = NS.Profile(self.addon)
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(safe(NS.Title(self.addon)))
            GameTooltip:AddLine(statusLine(self.addon), 1, 0.85, 0.5, true)
            if NS.IsSubscribed(self.addon) then GameTooltip:AddLine(L("Subscribed")) end
            if profile and profile.description then GameTooltip:AddLine(safe(profile.description), 1, 1, 1, true) end
            GameTooltip:Show()
        end)
        card:SetScript("OnLeave", hideTooltip)
        card:SetScript("OnHide", hideTooltip)
        c.cards[index] = card
    end
    local column, row = (index-1) % 2, math.floor((index-1)/2)
    card:SetPoint("TOPLEFT", c, "TOPLEFT", inset + column*(width+24), -c.offset-row*step)
    if card.addon and card.addon ~= name then hideTooltip(card) end
    card:SetEnabled(true)
    card.star:SetEnabled(true)
    card.addon = name
    card.label:SetText(safe(NS.Title(name)))
    card.info:SetText(statusLine(name))
    local errorState = NS.Status(name) and NS.Status(name).error
    card.info:SetTextColor(errorState and 0.65 or 0.28, 0.13, 0.04)
    card.star:SetNormalAtlas(NS.IsSubscribed(name) and "auctionhouse-icon-favorite" or "auctionhouse-icon-favorite-off")
    UI.setLogo(card.logo, name)
    card:Show()
end

local function indexView()
    local w = UI.window
    local c = w.content
    for index, category in ipairs(UI.categories) do
        local selected = state.category == category[1]
        w.catalogTabs[index]:SetTabSelected(selected)
        if selected then w.catalogHeading:SetText(category[2]) end
    end
    c.offset = 62
    local query = NS.Query(state.catalogQuery)
    for _, name in ipairs(NS.Catalog()) do
        local profile = NS.Profile(name)
        local category = profile and profile.category or "other"
        local matches = query == "" or NS.Fold(name):find(query,1,true) or NS.Fold(NS.Title(name)):find(query,1,true)
        if matches and (state.category == "all" or state.category == category
            or (state.category == "subscribed" and NS.IsSubscribed(name))) then
            addCard(name)
        end
    end
    w.catalogCount:SetText(L("Results: %d", c.cardCount))
    if c.cardCount == 0 then
        local reason = query ~= "" and "No matching addons."
            or state.category == "subscribed" and "No subscribed addons." or "No addons in this category."
        UI.text(L(reason), {color="#43230B"}, inset)
    else
        c.offset = c.offset + (math.ceil(c.cardCount / 2)-1)*step + rowHeight
    end
end

local errors = {
    provider_error="The provider failed while loading its notes.",
    invalid_batch="Invalid release data. Check IDs, versions, formats and size limits.",
    invalid_profile="Invalid addon profile. Check the category and logo.",
    unsupported_schema="Unsupported API schema. Use schemaVersion 1.",
    invalid_provider="Invalid registration. Check the provider fields.",
}

local function showRelease(name, release)
    UI.divider()
    UI.release(release, false, state.releaseId and state.highlight)
    local unread = NS.IsUnread(name, release.id)
    UI.actions({{L(unread and "Mark as read" or "Mark as unread"), 210, function()
        NS.SetUnread(name, release.id, not unread)
        UI.refresh()
    end}})
end

function UI.drawCatalog()
    local name, w = state.addon, UI.window
    if not name then return indexView() end
    w.back:Show()
    w.overview:Show()
    w.overview:SetText(L(state.versions and not state.releaseId and "Patch notes" or "Version overview"))
    w.subscribe:Show()
    w.subscribe:SetText(L(NS.IsSubscribed(name) and "Pause subscription" or "Subscribe"))
    w.mute:SetShown(NS.IsSubscribed(name))
    w.mute:SetText(L(NS.IsMuted(name) and "Enable alerts" or "Mute alerts"))
    UI.heading(name)
    local profile, status = NS.Profile(name), NS.Status(name)
    if profile and (profile.author or profile.locale) then
        local byline = profile.author and L("By %s", safe(profile.author)) or ""
        if profile.locale then byline = byline .. (profile.author and "  ·  " or "") .. profile.locale end
        UI.text(byline, "date")
    end
    if profile and profile.description then UI.text(safe(profile.description)) end
    if status and status.error then
        local code = status.error .. (status.detail and " / " .. status.detail or "")
        UI.text(L(errors[status.error]) .. "  (" .. code .. ")", "warning")
        w.retry:SetShown(status.provider ~= nil)
    elseif status then
        UI.text(L("Installed: %s", safe(status.version)), "date")
    else
        UI.text(L("This addon has not registered this session."), "date")
    end
    if state.releaseId then
        showRelease(name, NS.GetRelease(name, state.releaseId))
        return
    end
    local releases = NS.Releases(name)
    if #releases == 0 then UI.text(L("No archived releases.")) end
    if state.versions then
        UI.paginate(releases, 20, function(release)
            UI.link(UI.releaseTitle(release), function() UI.navigate("catalog", name, release, true) end,
                release.date and safe(release.date))
        end)
    elseif UI.paginate(releases, NS.DB.pageSize, function(release) showRelease(name, release) end) then
        UI.actions({{L("Older releases"), 180, function() UI.changePage(1) end}})
    end
end

function UI.createCatalog(w)
    w.catalogPaper = w:CreateTexture(nil, "ARTWORK")
    w.catalogPaper:SetAtlas("spellbook-Page-Right-C60")
    w.catalogPaper:SetPoint("TOPLEFT", 7, -65)
    w.catalogPaper:SetPoint("BOTTOMRIGHT", -7, 9)
    w.catalogTabs = {}
    for index, category in ipairs(UI.categories) do
        local button = CreateFrame("Button", nil, w, "TabSystemTopButtonTemplate")
        button:SetSize(44, 34)
        button:HandleRotation()
        button.Icon:SetTexture(category[3])
        button.Icon:Show()
        button.IconMask:Show()
        button:SetSquareMode(true)
        button:SetTooltipText(category[2])
        button:SetPoint("TOPLEFT", 76+(index-1)*46+(index>1 and 12 or 0), -42)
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
    w.catalogHeading:SetPoint("TOPLEFT", inset, -4)
    w.catalogHeading:SetTextColor(0.22,0.12,0.06)
    w.catalogCount = c:CreateFontString(nil, "ARTWORK", "GameFontBlack")
    w.catalogCount:SetPoint("TOPRIGHT", -inset, -12)
    w.catalogDivider = c:CreateTexture(nil, "ARTWORK")
    w.catalogDivider:SetAtlas("spellbook-divider")
    w.catalogDivider:SetSize(UI.contentWidth - 36, 11)
    w.catalogDivider:SetPoint("TOPLEFT", 18, -40)

    w.catalogSearch = UI.searchBox(w, "catalogQuery", 265)
    w.catalogSearch:SetPoint("TOPRIGHT", -50, -41)
    w.back = UI.button(w, 90, UI.back, L("Back"))
    w.back:SetPoint("TOPLEFT", 70, -48)
    w.overview = UI.button(w, 165, UI.toggleVersions)
    w.overview:SetPoint("LEFT", w.back, "RIGHT", 8, 0)
    w.subscribe = UI.button(w, 156, function() UI.subscribe(state.addon) end)
    w.subscribe:SetPoint("LEFT", w.overview, "RIGHT", 8, 0)
    w.mute = UI.button(w, 165, function()
        NS.SetMuted(state.addon, not NS.IsMuted(state.addon))
        UI.refresh()
    end)
    w.mute:SetPoint("LEFT", w.subscribe, "RIGHT", 8, 0)
    w.retry = UI.button(w, 148, function() NS.Retry(state.addon); UI.refresh() end, L("Retry import"))
    w.retry:SetPoint("LEFT", w.mute, "RIGHT", 8, 0)
end
