-- Travel edition. Only the paper moves. The window and its scroll children
-- stay at their final size and position throughout the handoff.
local _, NS = ...
local UI = NS.UI
local width, height = UI.width / 2, UI.height
local strips = 10
local cover, spread = UI.media .. "TravelCover.tga", UI.media .. "TravelSpread.tga"
local duration, reopenDelay = 0.44, 0.65

local function progress(t, start, stop)
    return math.max(0, math.min(1, (t - start) / (stop - start)))
end

local function texture(paper, layer, file, x, size, u1, u2)
    local region = paper:CreateTexture(nil, layer)
    if not region.SetVertexOffset or not region:SetTexture(file) then return end
    -- Adjacent strips must share a vertex even at fractional UI scales.
    region:SetSnapToPixelGrid(false)
    region:SetTexelSnappingBias(0)
    region:SetSize(size, height)
    region:SetPoint("LEFT", paper, "CENTER", x, 0)
    region:SetTexCoord(u1, u2, 0, 1)
    return region
end

local function createPaper(window)
    local p = CreateFrame("Frame", nil, window)
    p:Hide()
    p:SetAllPoints(window)
    p:SetIgnoreParentAlpha(true)
    p:SetFrameLevel(window:GetFrameLevel() + 8)
    p:EnableMouse(false)
    p.right = texture(p, "BACKGROUND", spread, 0, width, 0.5, 1)
    if not p.right then return false end
    p.shade, p.light = CreateColor(1, 1, 1, 1), CreateColor(1, 1, 1, 1)
    p.front, p.inside = {}, {}
    for i = 1, strips do
        local a, b = (i - 1) / strips, i / strips
        p.front[i] = texture(p, "ARTWORK", cover, width * a, width / strips, a, b)
        p.inside[i] = texture(p, "ARTWORK", spread, -width * b, width / strips,
            (1 - b) / 2, (1 - a) / 2)
        if not p.front[i] or not p.inside[i] then return false end
    end
    return p
end

-- Each face stays on its own side of the spine. At the edge-on position
-- swap faces instead of mirroring text or turning a texture inside out.
local function turn(p, t)
    -- Child alpha blends per texture. Keep the map out of the cover's fade.
    p.right:SetShown(t >= 0.060)
    local angle = math.pi * progress(t, 0.065, 0.345)
    local cosine, lift = math.cos(angle), math.sin(angle)
    local front = cosine >= 0
    if p.facingFront ~= front then
        p.facingFront = front
        for i = 1, strips do
            p.front[i]:SetShown(front)
            p.inside[i]:SetShown(not front)
        end
    end
    local face = front and p.front or p.inside
    local nearTop, nearBottom, farTop, farBottom = UPPER_LEFT_VERTEX, LOWER_LEFT_VERTEX,
        UPPER_RIGHT_VERTEX, LOWER_RIGHT_VERTEX
    if not front then
        nearTop, nearBottom, farTop, farBottom = farTop, farBottom, nearTop, nearBottom
    end
    local direction = front and 1 or -1
    local x1, x2, y = 0, 0, 0
    for i = 1, strips do
        local section = face[i]
        section:SetVertexOffset(nearTop, x1, y)
        section:SetVertexOffset(nearBottom, x2, -y)
        -- Project the raised sheet towards the viewer. The free bottom
        -- corner trails the top slightly while the spine stays fixed.
        local u = i / strips
        local depth = u * lift
        local perspective = 1 / (1 - 0.12 * depth)
        local projected = width * u * cosine * perspective
        local offset = projected - direction * width * u
        local curl = math.abs(projected) * 0.085 * depth
        x1, x2 = offset - curl, offset + curl
        y = height * 0.5 * (perspective - 1)
        section:SetVertexOffset(farTop, x1, y)
        section:SetVertexOffset(farBottom, x2, -y)
        local ink = 1 - lift * (front and 0.26 or 0.09) * (1 - 0.5 * u)
        section:SetVertexColor(ink, ink, ink)
    end
    -- Darken the actual map near the spine, with no separate shadow quad.
    local shade = 1 - lift * 0.32
    p.shade:SetRGB(shade, shade, shade)
    p.right:SetGradient("HORIZONTAL", p.shade, p.light)
    p:SetAlpha(progress(t, 0, 0.060) * (1 - progress(t, 0.355, duration)))
end

function UI.attachOpening(window)
    local lastClosed, started, opacity
    local function finish()
        if not started then return end
        started = nil
        local p = window.opening
        p:SetScript("OnUpdate", nil)
        p:UnregisterEvent("GLOBAL_MOUSE_DOWN")
        p:Hide()
        window:SetAlpha(opacity)
    end
    local function update(p)
        local t = GetTime() - started
        if t >= duration or NS.DB.skipOpeningAnimation then return finish() end
        turn(p, t)
        window:SetAlpha(opacity * progress(t, 0.305, 0.355))
    end
    -- Always restore the window, even if the client stops ticking the layer.
    local function restoreIfOverdue()
        if started and GetTime() - started >= duration then finish() end
    end
    window:HookScript("OnHide", function()
        lastClosed = GetTime()
        finish()
    end)
    window:HookScript("OnDragStart", finish)
    window.scroll:HookScript("OnMouseWheel", finish)
    window.playOpening = function()
        if NS.DB.skipOpeningAnimation or (lastClosed and GetTime() - lastClosed < reopenDelay) then return end
        if window.opening == nil then window.opening = createPaper(window) end
        local p = window.opening
        if not p then return end
        turn(p, 0)
        started, opacity = GetTime(), window:GetAlpha()
        p:SetScript("OnEvent", finish)
        p:RegisterEvent("GLOBAL_MOUSE_DOWN")
        p:SetScript("OnUpdate", update)
        p:Show()
        C_Timer.After(duration + 0.05, restoreIfOverdue)
        window:SetAlpha(0)
    end
end
