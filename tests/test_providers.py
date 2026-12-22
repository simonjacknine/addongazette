"""Integration checks for the same provider files that authors download."""
import unittest
from zipfile import ZipFile
import test_addon_gazette as core

EXAMPLES = core.ROOT / "examples"
VARIANTS = ("Basic", "Structured", "Markdown", "Localized", "ExistingChangelog")


class ProviderExamples(unittest.TestCase):
    def runtime(self, locale="deDE"):
        harness = core.GazetteTests()
        harness.setUp()
        harness.lua.execute("""
            local locale = ...
            function GetLocale() return locale end
            db={}
        """,locale)
        return harness.lua

    def test_examples_are_optional_and_work_in_either_load_order(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                code = (EXAMPLES/variant/"GazetteProvider.lua").read_text()
                lua = self.runtime()
                lua.execute("""
                    local code = ...
                    local function loadProvider() assert(loadstring(code))("Example",{}) end
                    C_AddOns={DoesAddOnExist=function() return true end,
                        GetAddOnEnableState=function() return 0 end}
                    loadProvider()
                    assert(not AddonGazettePendingV1)
                    C_AddOns=nil
                    loadProvider()
                    local queue=AddonGazettePendingV1
                    local p=queue[1][2]
                    local all=p.getReleases(nil)
                    for _,r in ipairs(all) do assert(r.lines and #r.lines>0,"missing legacy text") end
                    assert(#p.getReleases(p.currentReleaseId)==0)
                    start(db,queue)
                    local s=AddonGazette.GetStatus("Example")
                    assert(s.state=="ready" and s.current==p.currentReleaseId and #NS.Releases("Example")==#all)
                    start({})
                    loadProvider()
                    assert(AddonGazette.GetStatus("Example").state=="ready")
                """,code)

    def test_starter_does_not_silently_drop_releases_after_a_hole(self):
        code = (EXAMPLES/"Basic/GazetteProvider.lua").read_text()
        code = code.replace("local releases = {", 'local releases = {[3]={id=2,version="2",lines={"Next"}},')
        lua = self.runtime()
        lua.execute("start({})")
        lua.execute(code, "Example", lua.table())
        status = lua.eval('AddonGazette.GetStatus("Example")')
        self.assertEqual(status.state, "error")
        self.assertEqual(status.issue.code, "expected_dense_array")

    def test_localized_project_refreshes_in_place_and_falls_back_to_english(self):
        lua=self.runtime()
        lua.execute("""
            local load=assert(loadstring(...))
            start(db)
            load("Example", {})
            assert(NS.GetRelease("Example",1).locale=="deDE")
            NS.SetUnread("Example",1,false)
            function GetLocale() return "frFR" end
            start(db)
            load("Example", {})
            local note=NS.GetRelease("Example",1)
            assert(note.locale=="enUS" and note.lines[1]:find("quest list"))
            assert(not NS.IsUnread("Example",1))
        """,(EXAMPLES/"Localized/GazetteProvider.lua").read_text())

    def test_structured_text_is_derived_from_changes(self):
        lua=self.runtime()
        lua.execute("""
            assert(loadstring(...))("Example",{})
            local p=AddonGazettePendingV1[1][2]
            local batch=p.getReleases(1)
            assert(#batch==1 and batch[1].id==2)
            for i,c in ipairs(batch[1].changes) do assert(c.text==batch[1].lines[i]) end
            start(db,AddonGazettePendingV1)
            assert(#NS.Search("",{kind="fixed"})==1)
        """,(EXAMPLES/"Structured/GazetteProvider.lua").read_text())

    def test_download_zip_matches_each_installable_project(self):
        expected = {}
        for variant in VARIANTS:
            folder = "GazetteExample" + variant
            expected[f"{folder}/{folder}.toc"] = (EXAMPLES/variant/(variant+".toc")).read_text()
            expected[f"{folder}/GazetteProvider.lua"] = (EXAMPLES/variant/"GazetteProvider.lua").read_text()
        with ZipFile(EXAMPLES/"GazetteExamples.zip") as archive:
            self.assertCountEqual(archive.namelist(),expected.keys())
            for name, text in expected.items():
                self.assertEqual((archive.getinfo(name).external_attr >> 16) & 0o777, 0o644, name)
                self.assertEqual(archive.read(name).decode().replace("\r\n", "\n"), text)

    def test_examples_are_installable_and_share_the_adapter(self):
        adapters = set()
        for variant in VARIANTS:
            directory = EXAMPLES/variant
            toc = (directory / (variant + ".toc")).read_text()
            self.assertIn("GazetteProvider.lua", toc.splitlines())
            provider=(directory/"GazetteProvider.lua").read_text()
            self.assertIn((core.ROOT/"LICENSE").read_text().strip(), provider)
            adapters.add(provider.split("-- Addon Gazette API v1.1.",1)[1])
        self.assertEqual(len(adapters),1)
