-- Disposable in-game test addons. Kept out of both distribution archives.
local name = ...
local legacy = name == "GazetteTestV1"
local note = {id=1, version="1.0.0"}
if legacy then
    note.lines = {"Orchid legacy notes"}
else
    note.changes = {{type="fixed", text="Orchid structured notes"}}
end
local provider = {
    schemaVersion = legacy and 1 or 1.1,
    currentReleaseId = note.id,
    currentVersion = note.version,
    getReleases = function(after)
        if after and after >= note.id then return {} end
        return {note}
    end,
}

if AddonGazette and AddonGazette.Register then
    return AddonGazette.Register(name, provider)
end
AddonGazettePendingV1 = AddonGazettePendingV1 or {}
table.insert(AddonGazettePendingV1, {name, provider})
