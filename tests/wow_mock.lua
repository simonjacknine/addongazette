-- Minimal WoW frame surface for the Gazette Lua integration tests.
UISpecialFrames = {}
SlashCmdList = {}
tinsert = table.insert
local methods={}
local mt={__index=function(_,key) return methods[key] or (key:match('^[A-Z]') and function() end) or nil end}
local function object() return setmetatable({scripts={},shown=true},mt) end
function methods:SetScript(event,fn) self.scripts[event]=fn end
function methods:SetText(text) self.text=text end
function methods:SetScale(value) self.scale=value end
function methods:SetAlpha(value) self.alpha=value end
function methods:SetPoint(...) self.point={...} end
function methods:CreateFontString() return object() end
function methods:CreateTexture(name)
    local texture=object()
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
function methods:Hide() self.shown=false end
function methods:SetShown(value) self.shown=value end
function methods:IsShown() return self.shown end
function methods:IsEnabled() return self.enabled end
function methods:GetWidth() return self.width or 1920 end
function methods:GetHeight() return self.height or 1080 end
UIParent=object()
function CreateFrame(kind,name,parent,template)
    local f=object(); f.template=template
    if name then _G[name]=f end
    return f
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
function methods:SetVerticalScroll(n) self.scrollOffset=n end
function methods:GetVerticalScroll() return self.scrollOffset or 0 end
function methods:GetStringHeight() return self.size or 14 end
function methods:GetStringWidth() return #self:GetText() * 7 end
function methods:GetWrappedWidth() return 100 end
function methods:SetJustifyH(v) self.align=v end
function methods:SetFont(file,size) self.path,self.size=file,size; return true end
function methods:SetTextColor(...) self.color={...} end
function methods:SetTexture(asset) self.asset=asset; return true end
function methods:SetAllPoints(target) self.allPoints=target end
function methods:CreateFontString(_,_,font)
    local f=object()
    f.font=font
    return f
end
function methods:CreateMaskTexture() return object() end
function methods:SetCustomOnMouseUpHandler(fn) self.activate=fn end
function methods:SetupMenu(fn) self.menu=fn end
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
    if template=="TabSystemTopButtonTemplate" then f.IconMask=object() end
    if template=="TabSystemTopButtonTemplate" or template=="LargeSideTabButtonTemplate" then f.Icon=object() end
    if template=="ScrollFrameTemplate" then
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
    SetText=function(self,text) self.title=text end,
    AddLine=function(self,text) self.description=text end,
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
function dispatch(event, ...)
    local frame = events[event]
    frame.scripts.OnEvent(frame,event,...)
end
function methods:GenerateMenu()
    local options = {}
    local root = {
        CreateRadio=function(_,label,selected,action)
            options[label]=action
            if selected() then self:SetText(label) end
        end,
        SetScrollMode=function() end,
    }
    self.menu(self,root)
    self.options=options
end
function choose(menu,text)
    menu:GenerateMenu()
    assert(menu.options[text],"missing menu option "..text)()
    menu:GenerateMenu()
end
function GameTooltip:AddDoubleLine(left,right) self.lastRow={left,right} end
