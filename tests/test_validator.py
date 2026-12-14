"""Run the public CLI with real providers in a temporary addon folder."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools/gazette"
BASIC = (ROOT / "examples/Basic/GazetteProvider.lua").read_text()


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.provider = self.directory / "GazetteProvider.lua"
        self.provider.write_text(BASIC)

    def validate(self, *args, error=None, path=None):
        result = subprocess.run([sys.executable, CLI, "validate", path or self.provider, *args],
                                text=True, capture_output=True, timeout=16)
        output = result.stdout + result.stderr
        if error is None:
            self.assertEqual(0, result.returncode, output)
            self.assertIn("OK", output)
        else:
            self.assertNotEqual(0, result.returncode, output)
            self.assertIn(error, output)
            self.assertNotIn("Traceback", output)

    def test_examples_and_both_locales(self):
        for toc in sorted((ROOT/"examples").glob("*/*.toc")):
            with self.subTest(toc=toc.name):
                self.validate("--toc",toc,"--locale","deDE",path=toc.parent/"GazetteProvider.lua")
        self.validate("--locale","frFR",path=ROOT/"examples/Localized/GazetteProvider.lua")

    def test_field_errors_and_limits(self):
        for code, error in [
            (BASIC.replace("profile = nil",'profile = {category="bag"}'), "profile.category"),
            (BASIC.replace("local releases = {",'local releases = {{id=1,version="1",lines={"a"}},'), "duplicate_id"),
            (BASIC.replace('"1.0.0"','""'), "currentVersion"),
            (BASIC.replace("Added saved quest filters.", "ä"*1025), "releases[1].lines[1]"),
            (BASIC.replace("local releases = {", '''local releases = {
                {id=2,version="2",lines={}}, {id=3,version="3",lines={}},
                ''' ).replace("-- Addon Gazette API v1.1.", '''for j=1,2 do
                    for i=1,129 do releases[j].lines[i]=string.rep("x",2048) end
                end
                -- Addon Gazette API v1.1.'''), "batch_too_large"),
        ]:
            with self.subTest(error=error):
                self.provider.write_text(code)
                self.validate(error=error)

    def test_toc_path_version_and_name(self):
        toc = self.directory/"!Example.toc"
        self.validate("--toc",toc,error="!Example.toc")
        toc.write_text("## Title: My addon\nOther.lua\n")
        self.validate("--toc",toc,error="TOC")
        toc.write_text("## Version: 2\nGazetteProvider.lua\n")
        self.validate("--toc",toc,error="TOC version")
        toc.write_text("## Version: 1.0.0\nGazetteProvider.lua\n")
        self.validate("--toc",toc)
        self.validate("--name","bad/name",error="name")

    def test_published_ids_and_incremental_content(self):
        previous = self.directory/"previous.lua"
        previous.write_text(BASIC)
        new = BASIC.replace("local releases = {", 'local releases = {{id=2,version="2",lines={"two"}},')
        self.provider.write_text(new)
        self.validate("--previous", previous)
        self.provider.write_text(new.replace("saved quest filters.", "something else."))
        self.validate("--previous", previous, error="published ID 1")
        self.provider.write_text(BASIC.replace("id = 1", "id = 2"))
        self.validate("--previous", previous, error="published ID 1")
        self.provider.write_text(new.replace("local result = {}",'if after then return {{id=2,version="2",lines={"changed"}}} end local result = {}'))
        self.validate(error="after 1")
        self.provider.write_text(new.replace("elseif api == nil then", "elseif false then"))
        self.validate(error="queue")

    def test_limit_execution_and_reject_non_source(self):
        for code,error in [("while true do end","instruction limit"), ("os.exit()","os"),
                           ("\x1bLua","bytecode"), ("local =", "syntax")]:
            self.provider.write_text(code)
            self.validate(error=error)

    @unittest.skipUnless(shutil.which("node"), "Node required to exercise the editor")
    def test_studio_export_passes_the_same_validator(self):
        js = """const g = require('./site/generator.js');
        const text = require('fs').readFileSync('examples/Basic/GazetteProvider.lua','utf8');
        const adapter = text.slice(text.indexOf('-- Addon Gazette API v1.1.'));
        const input = {profile:{title:'World "Atlas" 📚',category:'utility',locale:'deDE'},
            releases:[{id:'2',version:'1.1β',added:'Wegpunkte'}, {id:'1',version:'1',fixed:'Umlaute äöü'}]};
        process.stdout.write(g.build(input,adapter).lua);
        """
        self.provider.write_bytes(subprocess.check_output(["node","-e",js],cwd=ROOT))
        self.validate()
