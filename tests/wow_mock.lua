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
function methods:CreateTexture() return object() end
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
