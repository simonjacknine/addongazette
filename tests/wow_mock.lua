-- Minimal WoW frame surface for the Gazette Lua integration tests.
UISpecialFrames = {}
SlashCmdList = {}
function InCombatLockdown() return combat end
-- Most tests use the full set of templates. Client tests restrict this to
-- the templates loaded by the relevant Blizzard manifests.
C_XMLUtil = {GetTemplateInfo=function() return {} end}
C_Texture = {GetAtlasInfo=function() return {} end}
tinsert = table.insert
local methods={}
local mt={__index=function(_,key)
    if key=="ExpandButton" or key=="Icon" or key=="IconMask" or key=="ScrollBar" then return nil end
    return methods[key] or (key:match('^[A-Z]') and function() end) or nil
end}
local function object() return setmetatable({scripts={},shown=true},mt) end
function methods:SetScript(event,fn) self.scripts[event]=fn end
function methods:SetFontString(label) self.fontString=label end
function methods:SetText(text)
    self.text=text
    if self.fontString then self.fontString:SetText(text) end
end
function methods:SetScale(value) self.scale=value end
function methods:SetAlpha(value) self.alpha=value end
function methods:GetAlpha() return self.alpha or 1 end
function methods:SetIgnoreParentAlpha(value) self.independentAlpha=value end
function methods:SetTexCoord(...) self.texCoord={...} end
local function setRGB(self,r,g,b) self.r,self.g,self.b=r,g,b end
function CreateColor(r,g,b,a) return {r=r,g=g,b=b,a=a,SetRGB=setRGB} end
function methods:SetGradient(axis,first,last)
    self.gradient={axis,first.r,last.r}
end
function methods:SetVertexOffset(i,x,y)
    assert(i>=1 and i<=4 and x==x and y==y)
    self.vertices=self.vertices or {}
    self.vertices[i]={x,y}
end
UPPER_LEFT_VERTEX,LOWER_LEFT_VERTEX,UPPER_RIGHT_VERTEX,LOWER_RIGHT_VERTEX=1,2,3,4
mockTime=100
function GetTime() return mockTime end
function methods:SetPoint(...) self.point={...} end
function methods:SetHitRectInsets(...) self.hitInsets={...} end
function methods:SetMotionScriptsWhileDisabled(value) self.motionWhenDisabled=value end
function methods:CreateFontString() return object() end
function methods:CreateTexture(name,layer)
    local texture=object()
    texture.parent,texture.layer=self,layer
    if name then _G[name]=texture end
    return texture
end
function methods:SetPortraitTextureRaw(asset) self.portrait=asset end
function methods:AddMaskTexture(mask) self.mask=mask end
function methods:GetNormalTexture() return object() end
function methods:GetPushedTexture() return object() end
function methods:GetDisabledTexture() return object() end
function methods:SetEnabled(value) assert(type(value)=='boolean'); self.enabled=value end
function methods:Show() self.shown=true end
function methods:Hide()
    if not self.shown then return end
    self.shown=false
    if self.scripts.OnHide then self.scripts.OnHide(self) end
end
function methods:SetShown(value) self.shown=value end
function methods:IsShown() return self.shown end
function methods:IsEnabled() return self.enabled end
function methods:GetWidth() return self.width or 1920 end
function methods:GetHeight() return self.height or 1080 end
UIParent=object()
function CreateFrame(kind,name,parent,template)
    local f=object(); f.template=template
    if parent and template=="UIPanelButtonTemplate" then
        parent.panelButtons=parent.panelButtons or {}
        table.insert(parent.panelButtons,f)
    end
    if name then _G[name]=f end
    return f
end
function hasPanelButton(parent)
    for _,button in ipairs(parent.panelButtons or {}) do
        if button:IsShown() then return true end
    end
    return false
end

-- Exercise navigation, reused regions and timers without the WoW renderer.
function methods:GetName() return self.name end
function methods:GetFrameLevel() return 1 end
function methods:SetHeight(h) self.height=h end
function methods:SetWidth(w) self.width=w end
function methods:SetSize(w,h) self.width,self.height=w,h end
function methods:GetText() return self.text or "" end
function methods:SetChecked(v) self.checked=v end
function methods:GetChecked() return self.checked end
function methods:SetVerticalScroll(n)
    if self.scrollOffset==n then return end
    self.scrollOffset=n
    if self.scripts.OnVerticalScroll then self.scripts.OnVerticalScroll(self,n) end
end
function methods:GetVerticalScroll() return self.scrollOffset or 0 end
function methods:SetSpacing(value) self.spacing=value end
function methods:SetWordWrap(value) self.wordWrap=value end
function methods:SetMaxLines(value) self.maxLines=value end
function methods:GetStringHeight()
    local lines = 0
    for line in (self:GetText().."\n"):gmatch("([^\n]*)\n") do
        local wrap = mockWrap and self.wordWrap~=false and self.width and self.width>0
        lines = lines + (wrap and math.max(1,math.ceil(#line*7/self.width)) or 1)
    end
    if self.maxLines and self.maxLines>0 then lines=math.min(lines,self.maxLines) end
    return (self.size or 14)*lines + (self.spacing or 0)*(lines-1)
end
function methods:GetStringWidth() return #self:GetText() * 7 end
function methods:GetWrappedWidth() return 100 end
function methods:SetJustifyH(v) self.align=v end
function methods:SetFont(file,size) self.path,self.size=file,size; return true end
function methods:SetTextColor(...) self.color={...} end
function methods:SetRotation(angle) self.rotation=angle end
function methods:SetTexture(asset) self.asset=asset; return true end
function methods:SetAtlas(asset)
    assert(C_Texture.GetAtlasInfo(asset), "Unavailable atlas: "..asset)
    self.atlas=asset
end
function methods:SetNormalAtlas(asset) self:SetAtlas(asset) end
function methods:SetHighlightAtlas(asset) self:SetAtlas(asset) end
function methods:SetAllPoints(target) self.allPoints=target end
function methods:CreateAnimationGroup() return object() end
function methods:CreateAnimation() return object() end
function methods:CreateFontString(_,_,font)
    local f=object()
    f.font=font
    self.fontStrings=self.fontStrings or {}
    self.fontStrings[#self.fontStrings+1]=f
    return f
end
function methods:CreateMaskTexture() return object() end
function methods:SetCustomOnMouseUpHandler(fn) self.activate=fn end
function methods:SetupMenu(fn) self.menu=fn end
-- DropdownButton's intrinsic mouse-down opens the menu before OnClick.
-- Generating its selected label alone never transfers menu focus.
function methods:OpenMenu()
    self:GenerateMenu()
    self.nativeOpens=(self.nativeOpens or 0)+1
end
function methods:HookScript(event,fn)
    local before=self.scripts[event]
    self.scripts[event]=function(...)
        if before then before(...) end
        fn(...)
    end
end
local create=CreateFrame
function CreateFrame(kind,name,parent,template)
    local f=create(kind,name,parent,template)
    f.name=name
    if parent then
        parent.children=parent.children or {}
        parent.children[#parent.children+1]=f
    end
    if template=="PortraitFrameTemplate" then
        f.TitleContainer=object()
        -- The inherited X normally sends even unregistered windows through HideUIPanel.
        f.CloseButton=object()
        f.CloseButton:SetScript("OnClick",function() HideUIPanel(f) end)
    end
    if template=="TabSystemTopButtonTemplate" then
        f.IconMask=object()
        f.RotatedTextures={object(),object(),object()}
        f.SquareBackground,f.SquareBackgroundActive,f.SquareBackgroundActiveGlow=object(),object(),object()
        function f:SetTabSelected(selected)
            if self.squareMode then
                self.SquareBackground:SetShown(not selected)
                self.SquareBackgroundActive:SetShown(selected)
                self.SquareBackgroundActiveGlow:SetShown(selected)
            end
            self:SetEnabled(not selected)
        end
    end
    if kind=="DropdownButton" then
        f.scripts.OnMouseDown=function(self) self:OpenMenu() end
    end
    if template=="ExpandBarTemplate" then f.ExpandButton=object() end
    if template=="TabSystemTopButtonTemplate" or template=="LargeSideTabButtonTemplate" then f.Icon=object() end
    if template=="ScrollFrameTemplate" then
        f.height=472
        f.ScrollBar={SetHideIfUnscrollable=function(self,v) self.hideIfUnscrollable=v end}
    end
    return f
end
local gameFont={
    GetFont=function() return "Standard.ttf",12,"" end,
    GetTextColor=function() return 1,1,1,1 end,
}
GameFontHighlight, GameFontNormal, GameFontNormalLarge=gameFont,gameFont,gameFont
GameFontBlack, QuestFont, ChatFontNormal=gameFont,gameFont,gameFont
GameTooltip={
    SetOwner=function(self,owner) self.owner=owner end,
    IsOwned=function(self,owner) return self.owner==owner end,
    SetText=function(self,text) self.title=text; self.lines={} end,
    AddLine=function(self,text)
        self.description=text
        self.lines[#self.lines+1]=text
    end,
    Show=function() end,
    Hide=function(self) self.owner=nil end,
}
local timers={}
C_Timer={After=function(seconds,fn) timers[#timers+1]=fn end}
function flush()
    local queue=timers
    timers={}
    for _,fn in ipairs(queue) do fn() end
end
function click(f)
    assert(f and f:IsShown(),"expected visible button")
    f.scripts.OnClick(f,"LeftButton")
end
function typeText(f,value)
    f:SetText(value)
    f.scripts.OnTextChanged(f,true)
    flush()
end
function methods:GetScale() return self.scale or 1 end
function methods:GetCenter() return self.cx or 960,self.cy or 540 end
function methods:RegisterEvent(event)
    events = events or {}
    events[event] = self
end
function methods:UnregisterEvent(event)
    if events[event] == self then events[event] = nil end
end
function dispatch(event, ...)
    local frame = events[event]
    if frame then frame.scripts.OnEvent(frame,event,...) end
end
function methods:GenerateMenu()
    local options = {}
    self.scrollHeight=nil
    self.tooltips={}
    local root = {
        CreateRadio=function(_,label,selected,action)
            options[label]=action
            if selected() then self:SetText(label) end
            return {SetTooltip=function(_,fn) self.tooltips[label]=fn end}
        end,
        SetScrollMode=function(_,height) self.scrollHeight=height end,
    }
    self.menu(self,root)
    self.options=options
end
function choose(menu,text)
    menu:GenerateMenu()
    assert(menu.options[text],"missing menu option "..text)()
    menu:GenerateMenu()
end

-- Context menus are built at click time. Retain the actual callbacks so a
-- test can dispatch an old selection after a pooled row has been reassigned.
MenuUtil = {}
function MenuUtil.CreateContextMenu(owner,build)
    local entries,root={},{}
    function root:CreateButton(text,action)
        local item={text=text,action=action,enabled=true}
        function item:SetTooltip(fn) self.tooltip=fn end
        function item:SetEnabled(enabled) self.enabled=enabled end
        entries[#entries+1]=item
        return item
    end
    function root:CreateRadio(text,selected,action)
        local item=self:CreateButton(text,action)
        item.checked=selected()
        return item
    end
    function root:CreateDivider() end
    build(owner,root)
    MenuUtil.current=entries
    local menu=object()
    function menu:GetOwnerRegion() return owner end
    function menu:SetClosedCallback(fn) self.onClose=fn end
    local function close(self)
        if MenuUtil.current==entries then MenuUtil.current=nil end
        self:Hide()
        if self.onClose then self.onClose() end
    end
    menu.Close=close
    -- Blizzard's menu manager dismisses a menu on its next update when
    -- the owner disappears, independent of calls to the public Close method.
    function menu:update()
        if self:IsShown() and not self:GetOwnerRegion():IsShown() then close(self) end
    end
    MenuUtil.menu=menu
    return menu
end
function openMenu(button)
    MenuUtil.current=nil
    click(button)
    return assert(MenuUtil.current,"expected a context menu")
end
function GameTooltip:AddDoubleLine(left,right) self.lastRow={left,right} end

StaticPopupDialogs={}
function StaticPopup_Show(key)
    error("unexpected confirmation: "..key)
end
function markAll(window)
    assert(not StaticPopupDialogs.ADDONGAZETTE_MARK_ALL)
    click(window.approve)
end
