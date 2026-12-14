-- Live 2026-12-14 manifests. Raise instead of accepting an unknown template.
-- The Mists tab exists, but lacks Mainline's icon regions and square mode.
local client = ...
local classic = client=="Era" or client=="Anniversary" or client=="Mists"
local missing = {
    MiniMapButtonTemplate=client=="Retail",
    LargeSideTabButtonTemplate=classic,
    ExpandBarTemplate=classic,
    BarDividerTemplate=classic,
    TabSystemTopButtonTemplate=client=="Era" or client=="Anniversary",
}
function C_XMLUtil.GetTemplateInfo(name)
    if not missing[name] then return {} end
end
if classic then C_Texture.GetAtlasInfo=function() return nil end end

local create=CreateFrame
function CreateFrame(kind,name,parent,template)
    assert(not missing[template],"Missing template: "..tostring(template))
    local frame=create(kind,name,parent,template)
    if client=="Mists" and template=="TabSystemTopButtonTemplate" then
        local inherit=getmetatable(frame).__index
        frame.Icon, frame.IconMask=nil, nil
        setmetatable(frame,{__index=function(self,key)
            if key=="Icon" or key=="IconMask" or key=="SetSquareMode" then return nil end
            return inherit(self,key)
        end})
    end
    return frame
end

function GetLocale() return "enUS" end
function IsLoggedIn() return false end
function InCombatLockdown() return false end
Settings={
    RegisterCanvasLayoutCategory=function() return {GetID=function() return 27 end} end,
    RegisterAddOnCategory=function() end,
    OpenToCategory=function(id) opened=id end,
}
Minimap=CreateFrame("Frame")
NS={}
function selectView(i)
    local f=NS.UI.tabs[i].frame
    if f.activate then f.activate(f,"LeftButton",true) else click(f) end
end
