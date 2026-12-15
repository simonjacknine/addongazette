-- Live 2026-12-14 manifests. Raise instead of accepting an unknown template.
-- The Mists tab exists, but lacks Mainline's icon regions and square mode.
local client = ...
WOW_PROJECT_MAINLINE = 1
WOW_PROJECT_CLASSIC, WOW_PROJECT_BURNING_CRUSADE_CLASSIC, WOW_PROJECT_MISTS_CLASSIC = 2, 5, 19
WOW_PROJECT_CAMELOT = 18
local projects = {
    Retail=WOW_PROJECT_MAINLINE, Era=WOW_PROJECT_CLASSIC, Anniversary=WOW_PROJECT_BURNING_CRUSADE_CLASSIC,
    Mists=WOW_PROJECT_MISTS_CLASSIC, Forever=WOW_PROJECT_CAMELOT,
}
WOW_PROJECT_ID = assert(projects[client])
local classic = client=="Era" or client=="Anniversary" or client=="Mists"
if client == "Retail" then
    C_Texture.GetAtlasInfo = function(name)
        if not name:find("C60") then return {} end
    end
elseif classic then
    local available = {
        ["_GeneralFrame-HorizontalBar"]=true,
        ["auctionhouse-icon-favorite"]=true,
        ["auctionhouse-icon-favorite-off"]=true,
        ["ui-hud-actionbar-iconframe"]=true,
        ["ui-hud-actionbar-iconframe-down"]=true,
        ["ui-hud-actionbar-iconframe-mouseover"]=true,
    }
    C_Texture.GetAtlasInfo = function(name)
        if available[name] then return {} end
    end
end
if client ~= "Forever" then
    local setText = GameTooltip.SetText
    function GameTooltip:SetText(title, ...)
        assert(select("#", ...) < 4 or type(select(4, ...)) ~= "boolean",
            "bad argument #5 to SetText (expected numeric alpha)")
        setText(self, title, ...)
    end
end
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
    RegisterCanvasLayoutCategory=function(frame)
        panel=frame
        return {GetID=function() return 27 end}
    end,
    RegisterAddOnCategory=function() end,
    OpenToCategory=function(id) opened=id end,
}
Minimap=CreateFrame("Frame")
NS={}
function selectView(i)
    local f=NS.UI.tabs[i].frame
    if f.activate then f.activate(f,"LeftButton",true) else click(f) end
end
