-- Travel edition. The window and its scroll children stay at their final
-- size and position throughout the animation.
local _, NS = ...
local UI = NS.UI
local width, height = UI.width / 2, UI.height
local strips = 10
local cover, spread = UI.media .. "TravelCover.tga", UI.media .. "TravelSpread.tga"
local restTime, dipTime, flightTime = 0.5, 0.375, 1.23
local launchTime = restTime + 2 * dipTime
local strokeTime, liftTime = 2.12, 0.15
local pageDuration = 2.0
-- Scale the original keyframes together so the window fades in as the page settles.
local timelineLength = 0.44
local playbackRate = timelineLength / pageDuration

local function progress(t, start, stop)
    return math.max(0, math.min(1, (t - start) / (stop - start)))
end

local function artwork(parent, layer, file, sublevel)
    local region = parent:CreateTexture(nil, layer, nil, sublevel or 0)
    if not region.SetVertexOffset or not region:SetTexture(file) then return end
    -- Adjacent strips must share a vertex even at fractional UI scales.
    region:SetSnapToPixelGrid(false)
    region:SetTexelSnappingBias(0)
    return region
end

-- Each pose holds the nib (x, y), the active strip (left, width) on the
-- 512 px cover and its (u, v) pixel origin in TravelInk. The first 96 px
-- of the atlas are blank parchment. Only the changing strokes need tiles.
local poses = {
    -- A
    {16,88,9,0,0,0}, {27,78,15,22,2,102}, {41,74,15,42,28,102},
    {48,61,15,43,74,102}, {55,48,15,45,121,102}, {60,35,15,55,170,102},
    {66,22,15,56,229,102}, {48,22,15,58,289,102}, {38,29,15,59,351,102},
    {51,21,26,48,414,102}, {66,18,26,55,2,202}, {75,26,26,57,61,202},
    {79,40,26,62,122,202}, {84,53,26,66,188,202}, {89,66,26,72,258,202},
    {100,76,26,77,334,202}, {82,71,26,78,415,202}, {83,64,26,78,2,302},
    {75,54,26,78,84,302}, {60,54,26,78,166,302}, {44,54,26,78,248,302},
    {30,60,26,78,330,302},
    -- d
    {44,55,95,9,466,102}, {63,49,95,9,479,102}, {83,45,95,9,492,102},
    {103,43,95,9,497,202}, {122,42,95,33,412,302}, {107,43,95,34,449,302},
    {101,55,95,35,2,402}, {107,67,99,31,41,402}, {121,62,113,18,487,302},
    {122,47,113,18,76,402}, {117,29,113,18,98,402}, {126,20,118,17,120,402},
    {125,34,118,17,141,402}, {124,48,118,17,162,402}, {124,62,122,13,183,402},
    -- d
    {134,64,130,8,200,402}, {146,49,133,5,505,102}, {158,41,133,33,212,402},
    {144,44,133,34,249,402}, {139,57,133,35,287,402}, {147,68,139,29,326,402},
    {160,61,151,18,359,402}, {159,44,151,18,381,402}, {153,27,151,18,403,402},
    {165,22,156,17,425,402}, {163,36,156,17,446,402}, {162,50,156,17,467,402},
    {162,64,160,13,488,402},
    -- o
    {172,62,168,9,2,502}, {182,45,172,20,15,502}, {182,43,172,24,39,502},
    {178,56,172,25,67,502}, {187,67,178,19,96,502}, {199,64,194,13,119,502},
    {202,50,194,15,136,502}, {193,40,194,15,155,502},
    -- n
    {198,37,206,3,505,402}, {213,41,206,17,174,502}, {217,48,206,18,195,502},
    {215,62,206,19,217,502}, {223,66,220,10,240,502}, {218,49,225,5,254,502},
    {229,40,226,14,263,502}, {238,47,230,15,281,502}, {237,61,230,15,300,502},
    {244,67,233,24,319,502},
    -- G
    {255,54,257,0,0,0}, {269,41,257,0,0,0}, {286,31,257,0,0,0},
    {306,32,257,61,347,502}, {304,22,257,61,412,502}, {289,19,257,61,2,602},
    {275,25,257,61,67,602}, {267,37,257,61,132,602}, {267,51,257,61,197,602},
    {276,62,263,55,262,602}, {288,70,279,39,321,602}, {301,65,285,33,477,502},
    {304,52,285,33,364,602}, {299,36,285,33,401,602}, {289,48,285,33,438,602},
    {300,46,292,26,475,602}, {315,44,311,9,2,702},
    -- a
    {323,45,312,19,15,702}, {335,38,312,34,38,702}, {338,47,312,37,76,702},
    {325,54,312,37,117,702}, {324,67,312,37,158,702}, {337,65,331,18,199,702},
    {342,51,336,13,221,702}, {342,54,339,10,238,702}, {344,68,340,11,252,702},
    -- z
    {352,60,351,3,505,602}, {356,44,351,13,267,702}, {369,39,351,28,284,702},
    {378,42,351,36,316,702}, {370,54,351,36,356,702}, {360,65,351,36,396,702},
    {361,69,356,31,436,702}, {376,70,369,18,471,702},
    -- e
    {382,58,375,17,493,702}, {395,53,382,23,2,802}, {407,45,382,30,29,802},
    {396,39,382,30,63,802}, {388,51,382,30,97,802}, {392,65,385,27,131,802},
    {403,70,395,17,162,802},
    -- t
    {411,57,400,16,183,802}, {416,39,400,16,203,802}, {422,27,400,28,223,802},
    {421,41,411,17,255,802}, {421,55,411,18,276,802}, {424,69,411,22,298,802},
    {433,63,411,29,324,802}, {422,47,411,29,357,802}, {413,39,411,29,390,802},
    {429,37,429,11,423,802},
    -- t
    {440,25,435,17,438,802}, {446,32,435,17,459,802}, {445,46,435,18,480,802},
    {445,60,435,19,2,902}, {452,70,435,27,25,902}, {453,57,435,27,56,902},
    {441,42,435,27,87,902}, {443,37,453,9,118,902}, {459,36,453,9,131,902},
    -- e
    {464,52,457,13,144,902}, {474,51,457,26,161,902}, {482,42,457,33,191,902},
    {470,42,457,33,228,902}, {464,54,457,33,265,902}, {469,67,462,28,302,902},
    {480,74,472,18,334,902}, {490,63,512,0,0,0},
}

local pageSize, band, atlasHeight = 512, 96, 1024
local penSize = 116

-- Positions are measured right and down from the top left of the cover.
-- Leave the neck almost vertically, arc over the page, then slow down
-- into the exact first stroke. The drops use this same path at release.
local nibX, nibY = 12, height - 53
local function flight(t)
    local s = t * t * (3 - 2 * t)
    local arc = math.sin(math.pi * t ^ 1.25)
    local x = nibX + (poses[1][1] * width / pageSize - nibX) * s + 205 * arc * arc
    local y = nibY + (poses[1][2] * height / pageSize - nibY) * s - 40 * math.sin(math.pi * s)
    return x, y, s
end

-- Each dip rises clear of the brass rim and settles back below it.
-- Reverse the lean on the shorter second lift, then leave from rest.
local function dip(elapsed)
    local phase = math.max(0, elapsed - restTime) / dipTime
    local wave = math.sin(math.pi * phase)
    local lift = wave * wave
    local sway = lift * wave
    return nibX - 4 * sway, nibY - 38 * lift - 4 * sway, .5 + .08 * sway
end

local function createInkwell(paper, title)
    local file = UI.media .. "TravelInkwell.tga"
    local back = artwork(title, "ARTWORK", file, 1)
    if not back then return end
    local lip = artwork(title, "OVERLAY", file, 2)
    local drop = artwork(title, "OVERLAY", file, -1)
    -- The stains outlive the writing layer and travel with the front page.
    local layer = CreateFrame("Frame", nil, paper)
    layer:SetAllPoints(title)
    layer:SetFrameLevel(title:GetFrameLevel() + 1)
    layer:EnableMouse(false)
    local function blot(t, dx, dy, w, h, top, bottom)
        local region = artwork(layer, "ARTWORK", file)
        if not region then return end
        region:SetTexCoord(176/256, 1, top/256, bottom/256)
        local x, y = flight(t)
        return {region=region, release=launchTime + t * flightTime, x=x, y=y,
            dx=dx, dy=dy, width=w, height=h}
    end
    local first = blot(.21, 28, 54, 33, 32, 89, 163)
    local second = blot(.60, -10, 43, 34, 28, 176, 230)
    if not (lip and drop and first and second) then return end

    -- Split the 256 px sheet across the dark mouth. The shaft sits
    -- between the two slices until the nib actually clears the rim.
    back:SetTexCoord(0, 176/256, 26/256, 64/256)
    back:SetSize(88, 19)
    back:SetPoint("TOPLEFT", title, "TOPLEFT", nibX - 46, -nibY + 27)
    lip:SetTexCoord(0, 176/256, 64/256, 230/256)
    lip:SetSize(88, 83)
    lip:SetPoint("TOPLEFT", back, "BOTTOMLEFT")
    drop:SetTexCoord(195/256, 235/256, 16/256, 84/256)
    return {back=back, lip=lip, drop=drop, layer=layer, blots={first, second}}
end

local function createTitle(paper)
    local title = CreateFrame("Frame", nil, paper)
    title:Hide()
    title:SetSize(width, height)
    title:SetPoint("TOPLEFT", paper, "TOP")
    title:EnableMouse(false)
    local ink = UI.media .. "TravelInk.tga"
    local quill = UI.media .. "TravelQuill.tga"
    local body = artwork(title, "BACKGROUND", cover)
    title.written = artwork(title, "ARTWORK", cover)
    title.ink = artwork(title, "ARTWORK", ink)
    title.blank = artwork(title, "ARTWORK", ink)
    title.shadow = artwork(title, "OVERLAY", quill)
    title.pen = artwork(title, "OVERLAY", quill, 1)
    if not (body and title.written and title.ink and title.blank and title.shadow and title.pen) then
        return nil
    end

    body:SetPoint("BOTTOMLEFT", title, "BOTTOMLEFT")
    body:SetSize(width, height * (1 - band / pageSize))
    body:SetTexCoord(0, 1, band / pageSize, 1)
    title.written:SetPoint("TOPLEFT", title, "TOPLEFT")
    title.ink:SetPoint("TOPLEFT", title.written, "TOPRIGHT")
    title.blank:SetPoint("TOPRIGHT", title, "TOPRIGHT")
    for _, piece in ipairs({title.written, title.ink, title.blank}) do
        piece:SetHeight(height * band / pageSize)
    end
    for _, piece in ipairs({title.pen, title.shadow}) do
        piece:SetSize(penSize, penSize)
        piece:SetPoint("BOTTOMLEFT", title, "TOPLEFT")
    end
    title.shadow:SetVertexColor(0.17, 0.065, 0.02)
    title.well = createInkwell(paper, title)
    title.approach = title.well and launchTime + flightTime or 0.23
    return title
end

local function slice(region, pixels, u, v, textureHeight)
    if pixels == 0 then return region:Hide() end
    region:SetWidth(width * pixels / pageSize)
    region:SetTexCoord(u / pageSize, (u + pixels) / pageSize, v / textureHeight, (v + band) / textureHeight)
    region:Show()
end

-- Pivot about the nib, 6 pixels in and 4 up on the 256 px sprite.
local function placePen(region, x, y, a, b, alpha)
    x, y = x - (6 * a - 4 * b) / 256, y - (6 * b + 4 * a) / 256
    region:SetVertexOffset(LOWER_LEFT_VERTEX, x, y)
    region:SetVertexOffset(LOWER_RIGHT_VERTEX, x + a - penSize, y + b)
    region:SetVertexOffset(UPPER_LEFT_VERTEX, x - b, y + a - penSize)
    region:SetVertexOffset(UPPER_RIGHT_VERTEX, x + a - b - penSize, y + a + b - penSize)
    region:SetAlpha(alpha)
end

-- Compute both impacts from elapsed time, even if a slow frame skipped
-- a complete fall. No timers or new regions are needed on replay.
local function spill(title, elapsed, tipX, tipY)
    local well = title.well
    local falling = false
    for _, blot in ipairs(well.blots) do
        local time = elapsed - blot.release
        if time < -.075 then
            blot.region:Hide()
        elseif time < .20 then
            -- A bead grows on the nib, then falls away under gravity.
            local t = math.max(0, time / .20)
            local x = time < 0 and tipX or blot.x + blot.dx * t
            local y = time < 0 and tipY or blot.y + blot.dy * t * t
            local size = 1 + 11 * progress(time, -.075, .035)
            local h = size * (1.35 + .4 * t)
            well.drop:SetSize(size, h)
            well.drop:SetPoint("CENTER", title, "TOPLEFT", x, -y - h * .35 * (1 - t))
            blot.region:Hide()
            falling = true
        else
            local t = progress(time, .20, .29)
            local scale = 1 - .66 * (1 - t) ^ 3
            blot.region:SetPoint("CENTER", well.layer, "TOPLEFT", blot.x + blot.dx, -blot.y - blot.dy)
            blot.region:SetSize(blot.width * scale, blot.height * scale)
            blot.region:Show()
        end
    end
    well.drop:SetShown(falling)
end

local function writeTitle(title, elapsed)
    local time = elapsed - title.approach
    local position = 1 + (#poses - 1) * progress(time, 0, strokeTime)
    local pose = poses[math.floor(position + 0.5)]
    if title.pose ~= pose then
        title.pose = pose
        local left, size = pose[3], pose[4]
        slice(title.written, left, 0, 0, pageSize)
        slice(title.ink, size, pose[5], pose[6], atlasHeight)
        slice(title.blank, pageSize - left - size, left + size, 2, atlasHeight)
    end

    -- Interpolate the tip independently of the atlas frame rate.
    local i = math.floor(position)
    local from, to, t = poses[i], poses[i + 1] or poses[i], position - i
    local x = from[1] + t * (to[1] - from[1])
    local y = from[2] + t * (to[2] - from[2])
    local lift = progress(time, strokeTime, strokeTime + liftTime)
    if not title.well then
        lift = lift + 1 - progress(elapsed, 0.03, title.approach)
    end
    local angle = -0.16 + (y - 54) * 0.004 + lift * 0.12
    x, y = x * width / pageSize + lift * 9, y * height / pageSize - lift * 24
    local shadowLift = lift
    if title.well then
        local fade = 1 - progress(time, strokeTime - .22, strokeTime + liftTime)
        title.well.back:SetAlpha(fade)
        title.well.lip:SetAlpha(fade)
        if elapsed < launchTime then
            local lean
            x, y, lean = dip(elapsed)
            angle, shadowLift = angle + lean, 1
        elseif time < 0 then
            local s
            x, y, s = flight(progress(elapsed, launchTime, title.approach))
            shadowLift = 1 - s
            angle = angle + .5 * (1 - s) - .24 * math.sin(math.pi * s)
        end
        if time < 0 or not title.well.settled then
            spill(title, elapsed, x, y)
            title.well.settled = time >= 0
        end
    end
    local a, b = penSize * math.cos(angle), penSize * math.sin(angle)
    placePen(title.shadow, x + 2, -y - 3 - shadowLift * 11, a, b - 7, 0.22 * (1 - shadowLift))
    placePen(title.pen, x, -y, a, b, 1 - lift)
end

local function texture(paper, layer, file, x, size, u1, u2)
    local region = artwork(paper, layer, file)
    if not region then return end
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
    -- Older installs may have the page textures but not the quill yet.
    p.title = createTitle(p)
    p.prelude = p.title and p.title.approach + strokeTime + liftTime or 0
    p.duration = p.prelude + pageDuration
    return p
end

-- Project a point on the sheet, including the curl towards the free corner.
local function project(u, cosine, lift)
    local depth = u * lift
    local perspective = 1 / (1 - 0.12 * depth)
    local x = width * u * cosine * perspective
    local curl = math.abs(x) * 0.085 * depth
    return x, curl, perspective
end

local function turnBlots(well, cosine, lift)
    for _, blot in ipairs(well.blots) do
        local region = blot.region
        region:SetShown(cosine > 0)
        if cosine > 0 then
            local x, curl, perspective = project((blot.x + blot.dx) / width, cosine, lift)
            local y = height / 2 - blot.y - blot.dy
            region:SetPoint("CENTER", well.layer, "TOPLEFT",
                x - 2 * y * curl / height, y * perspective - height / 2)
            region:SetSize(blot.width * cosine * perspective, blot.height * perspective)
        end
    end
end

-- Each face stays on its own side of the spine. At the edge-on position
-- swap faces instead of mirroring text or turning a texture inside out.
local function turn(p, t)
    -- Child alpha blends per texture. Keep the map out of the cover's fade.
    p.right:SetShown(t >= 0.060)
    local angle = math.pi * progress(t, 0.065, 0.345)
    local cosine, lift = math.cos(angle), math.sin(angle)
    if p.title and p.title.well then turnBlots(p.title.well, cosine, lift) end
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
        local projected, curl, perspective = project(u, cosine, lift)
        local offset = projected - direction * width * u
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
end

function UI.attachOpening(window)
    local started, opacity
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
        local elapsed = GetTime() - started
        if elapsed >= p.duration then return finish() end
        local t = (elapsed - p.prelude) * playbackRate
        p:SetAlpha(progress(elapsed * playbackRate, 0, 0.060) * (1 - progress(t, 0.355, timelineLength)))
        if t < 0 then
            writeTitle(p.title, elapsed)
            return
        end
        if p.title and p.title:IsShown() then p.title:Hide() end
        turn(p, t)
        window:SetAlpha(opacity * progress(t, 0.305, 0.355))
    end
    -- Always restore the window, even if the client stops ticking the layer.
    local function restoreIfOverdue()
        if started and GetTime() - started >= window.opening.duration then finish() end
    end
    window.stopOpening = finish
    window:HookScript("OnHide", finish)
    window:HookScript("OnDragStart", finish)
    window.scroll:HookScript("OnMouseWheel", finish)
    window.playOpening = function()
        local mode = NS.DB.openingAnimation
        local play = NS.DB.firstOpeningPending or mode == "always" or (mode == "login" and NS.loginOpeningPending)
        -- Consume on open, even if the player skips the intro or art is unavailable.
        NS.DB.firstOpeningPending, NS.loginOpeningPending = nil, nil
        if not play then return end
        if window.opening == nil then window.opening = createPaper(window) end
        local p = window.opening
        if not p then return end
        if p.title then
            p.facingFront = nil
            p.right:Hide()
            for i = 1, strips do
                p.front[i]:Hide()
                p.inside[i]:Hide()
            end
            p.title:Show()
        end
        started, opacity = GetTime(), window:GetAlpha()
        p:SetScript("OnEvent", finish)
        p:RegisterEvent("GLOBAL_MOUSE_DOWN")
        p:SetScript("OnUpdate", update)
        window:SetAlpha(0)
        update(p)
        p:Show()
        C_Timer.After(p.duration + 0.05, restoreIfOverdue)
    end
end
