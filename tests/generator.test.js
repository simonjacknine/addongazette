const {test} = require("node:test");
const assert = require("node:assert/strict");
const g = require("../site/generator.js");
function example() {
    return {
        profile: {title:'Map "Tools"', category:"quests", locale:"deDE", logo:"123"},
        releases: [
            {id:"2", version:"1.1β", fixed:"Fix paths \\ and quotes \"\nText ]]"},
            {id:"1", version:"1.0", added:"Map pins"}
        ]
    };
}

test("a blank Studio draft needs only a version and one plain note to export Lua", () => {
    const draft={profile:{},releases:[{id:"1"}]};
    const project=g.openProject(JSON.stringify(draft));
    assert.deepEqual(project,draft);
    const [row]=project.releases;
    assert.deepEqual(g.items(row),[]);
    assert.equal(g.build(project,"ADAPTER").lua,"");
    row.version="1.0.0";
    assert.equal(g.build(project,"ADAPTER").lua,"");
    row.lines="Track nearby quests.";
    const {errors,lua}=g.build(project,"ADAPTER");
    assert.deepEqual(errors,[]);
    assert.match(lua,/local profile = \{\s*\}/);
    assert.match(lua,/id = 1,\s*version = "1\.0\.0",\s*lines = \{\s*"Track nearby quests\."/);
    assert.ok(lua.endsWith("ADAPTER"));
});

test("switching a plain note to Fixed keeps one change across JSON, Lua and Markdown", () => {
    const row={id:"1",version:"1.0.0",lines:"Pins stay visible."};
    assert.deepEqual(g.items(row),[{kind:"lines",text:"Pins stay visible."}]);
    row.fixed=row.lines;
    delete row.lines;
    const saved=g.openProject(JSON.stringify({profile:{},releases:[row]}));
    assert.deepEqual(g.items(saved.releases[0]),[{kind:"fixed",text:"Pins stay visible."}]);
    const {errors,lua}=g.build(saved,"");
    assert.deepEqual(errors,[]);
    assert.doesNotMatch(lua,/lines =/);
    assert.match(lua,/changes = \{\s*\{ type = "fixed", text = "Pins stay visible\." \}/);
    assert.match(g.toChangelog(saved),/### Fixed\s+- Pins stay visible\./);
});

test("escape Lua strings, preserve Unicode, convert numeric logos and emit every release", () => {
    const data=example();
    const result=g.build(data,"ADAPTER");
    assert.deepEqual(result.errors,[]);
    assert.match(result.lua,/logo = 123/);
    assert.ok(result.lua.includes('title = "Map \\"Tools\\""'));
    assert.ok(result.lua.includes("Fix paths \\\\ and quotes"));
    assert.ok(result.lua.includes("1.1β"));
    assert.ok(result.lua.endsWith("ADAPTER"));
    assert.equal(result.lua.split('type = "fixed"').length,3);
    assert.deepEqual(data,example());
});

test("reject invalid fields, duplicate IDs, empty or oversized content and invalid profiles", () => {
    for(const [key,value] of [["id","1"],["id","0"],["id","1.5"],["id","2147483648"],["version",""],
        ["fixed"," "],["fixed","ü".repeat(1025)],["fixed","note\n".repeat(193)],["date","2026-02-31"]]){
        const data=example();
        data.releases[0][key]=value;
        const result=g.build(data,"tail");
        assert.ok(result.errors.length,key);
        assert.equal(result.lua,"");
    }
    for (const [key,value] of [["logo","../test.tga"],["category","bags"],["locale","de-de"],["title","\x01"]]) {
        const data=example();
        data.profile[key]=value;
        assert.ok(g.build(data,"").errors.length,key);
    }
    const data=example();
    data.releases=[1,2].map(n=>({id:String(n), version:"1", important:("x".repeat(2048)+"\n").repeat(129)}));
    assert.ok(g.build(data,"").errors.length);
    assert.throws(()=>g.openProject('{"releases":[7]}'));
    assert.deepEqual(g.openProject(JSON.stringify(example())),example());
});

test("reject lone surrogates that Lua 5.1 cannot read as JSON escapes", () => {
    const data=example();
    data.releases[1].added="\ud800";
    assert.ok(g.build(data,"").errors.length);
    data.releases[1].added="📚";
    assert.deepEqual(g.build(data,"").errors,[]);
});

const changelog = require("../site/changelog.js");
test("headline metadata survives Markdown, project JSON and Lua with categories or plain lists", () => {
    const source="## 1.2.3\nheadline: **New maps**\n### Fixed\n- A\n## 1.2.2\nHeadline: Hello\n- B";
    const {project}=g.fromChangelog(source,"","enUS");
    const opened=g.openProject(JSON.stringify(project));
    assert.deepEqual(opened.releases.map(r=>r.headline),["Hello","New maps"]);
    assert.equal(opened.releases[1].fixed,"A");
    assert.match(g.build(opened,"").lua,/headline = "New maps"/);
    for (const bad of ["headline:", "headline: "+"ö".repeat(121),
        "headline: A\nheadline: B", "### Fixed\nheadline: A", "- A\nheadline: B"]) {
        assert.throws(()=>changelog.parse("## 1.0.0\n"+bad+"\n- Note"),/headline/);
    }
    assert.equal(changelog.parse("## 1.0.0\n- Headline: plain")[0].lines[0],"Headline: plain");
});
test("import plain and grouped releases with numeric IDs and original category order", () => {
    const source = "# Log\n## [Unreleased]\n- draft\n## [v1.10.0] - 2026-02-28\n### Fixed\n- First\n### Added\n- Neu\n### Fixed\n- Last\n## 1.9.9\n- Hello\n world";
    const data = g.fromChangelog(source,"","deDE").project;
    assert.equal(data.profile.locale,"deDE");
    assert.equal(data.releases[1].id,"1010000");
    assert.equal(data.releases[0].lines,"Hello world");
    assert.equal(data.releases[1].fixed,"First\nLast");
    assert.deepEqual(g.openProject(JSON.stringify(data)),data);
    const {errors,lua}=g.build(data,"ADAPTER");
    assert.deepEqual(errors,[]);
    assert.ok(lua.includes("lines = {"));
    assert.ok(lua.indexOf("First") < lua.indexOf("Neu") && lua.indexOf("Neu") < lua.indexOf("Last"));
    assert.ok(!lua.includes("draft"));
    assert.equal(g.fromChangelog(source,"v1.9.9","enUS").project.releases.length,1);
    data.releases[0].added="Mixed";
    assert.ok(g.build(data,"").errors.length);
    assert.throws(()=>g.fromChangelog(source,"1.2.3","enUS"),/not found/);
    assert.throws(()=>g.fromChangelog(source,"","unknown"),/language/);
});

test("editing imported notes preserves interleaved categories and Unicode after reopening", () => {
    const source="## 1.0.0\n### Behoben\n- Menü\n### Added\n- 地図\n### Behoben\n- Größe";
    const {project}=g.fromChangelog(source,"","deDE");
    project.releases[0].fixed="Menü öffnen\nGröße";
    const saved=g.openProject(JSON.stringify(project));
    const expected=[
        {kind:"fixed",text:"Menü öffnen"},
        {kind:"added",text:"地図"},
        {kind:"fixed",text:"Größe"}
    ];
    assert.deepEqual(g.items(saved.releases[0]),expected);
    const {errors,lua}=g.build(saved,"");
    assert.deepEqual(errors,[]);
    assert.match(lua,/locale = "deDE"[\s\S]*Menü öffnen[\s\S]*地図[\s\S]*Größe/);
    const imported=g.fromChangelog(g.toChangelog(saved),"","deDE");
    assert.deepEqual(g.items(imported.project.releases[0]),expected);
});

test("numeric IDs have no overlapping fields and studio reports truncated history", () => {
    assert.equal(changelog.numericId("v2146.999.999"),2146999999);
    for (const bad of ["0.0.0","2147.0.0","1.1000.0","1.0.1000","1.00.0","1.2.3+build","1.2.3-rc"])
        assert.throws(()=>changelog.numericId(bad));
    const text=Array.from({length:257},(_,i)=>"## 1.0."+i+"\n- Hello").join("\n");
    const {project,trimmed}=g.fromChangelog(text,"","enUS");
    assert.equal(trimmed,1);
    assert.equal(project.releases[0].id,"1000001");
    assert.equal(project.releases.at(-1).id,"1000256");
});

test("workflow downloads are pinned, read-only and use checked paths", () => {
    const workflow = require("../site/workflow.js");
    const options={addon:"MyAddon",changelog:"CHANGELOG.md",locale:"enUS",source:"changelog"};
    const yaml=workflow.build(options);
    const example = require("node:fs").readFileSync("docs/provider-generate.yml","utf8");
    assert.equal(yaml, example.replace(/\r\n/g, "\n"));
    assert.match(yaml,/contents: read/);
    assert.equal(yaml.match(/simonjacknine\/addongazette@[a-f0-9]{40}/g).length,3);
    assert.ok(yaml.indexOf("mode: generate")<yaml.indexOf("mode: verify-zip"));
    assert.match(workflow.build({...options,source:"github"}),/types: \[published\]/);
    assert.match(workflow.build({...options,source:"tag"}),/fetch-depth: 0/);
    const extended=workflow.build({...options,translations:{esES:"CHANGELOG.es.md"},
        aliases:{esMX:"esES",enGB:"enUS"},tagSuffix:"-hotfix"});
    assert.match(extended,/esES=CHANGELOG.es.md/);
    assert.match(extended,/esMX=esES/);
    assert.match(extended,/removesuffix\("-hotfix"\)/);
    assert.match(extended,/tag-suffix: '-hotfix'/);
    for (const bad of [{aliases:{esMX:"esES"}},{aliases:{enUS:"enUS"}},{tagSuffix:"-fix'\nrun: bad"},
        {translations:{esES:"../x.md"}},{translations:{esES:"x.md\nrun: x"}}])
        assert.throws(()=>workflow.build({...options,...bad}));
    for (const edit of [{addon:"../test"},{addon:"abc\nrun: x"},{changelog:"../bad.md"},
        {changelog:"x$"+"{{ content }}.md"},{source:"other"},{locale:"bad"}])
        assert.throws(()=>workflow.build({...options,...edit}));
});

test("directory links are optional and only added to the final ZIP check", () => {
    const workflow = require("../site/workflow.js");
    const options = {addon:"MyAddon",changelog:"CHANGELOG.md",locale:"enUS",source:"changelog"};
    assert.ok(!workflow.build(options).includes("directory-registration"));
    const yaml = workflow.build({...options,projectId:"1849454"});
    assert.match(yaml,/mode: verify-zip\n +directory-registration: 'true'\n +curseforge-project-id: '1849454'/);
    for (const projectId of ["0","-12","123456789012","1\nrun: bad","foo"])
        assert.throws(() => workflow.build({...options,projectId}));
});

const starter = require("node:fs").readFileSync("examples/CHANGELOG.md","utf8");
test("all six Keep a Changelog categories reach Lua and the Markdown export", () => {
    const file=starter.replace("2026-11-02","2026-11-02 [YANKED]");
    const {project}=g.fromChangelog(file,"","enUS");
    const saved=g.openProject(JSON.stringify(project));
    assert.equal(g.toChangelog(saved),file);
    assert.deepEqual(g.items(saved.releases[1]).map(item=>item.kind),
        ["added","changed","deprecated","removed","fixed","security"]);
    const code=g.build(saved,"").lua;
    assert.ok(code.includes("yanked = true") && code.includes('type = "security"'));
    assert.ok(!code.includes("Preview a route") && !code.includes("Security ·"));
    saved.releases[1].added="Changed by the author & **literal** [link](URL)";
    const edited=g.toChangelog(saved);
    assert.match(edited,/Preview a route/);
    assert.match(edited,/## \[1\.0\.0\] - 2026-11-02 \[YANKED\]/);
    assert.ok(edited.includes("[1.1.0]: https://"));
    assert.deepEqual(g.fromChangelog(edited,"","enUS").project.releases,saved.releases);
    assert.throws(()=>g.fromChangelog(file,"1.0.0","enUS"),/YANKED/);
    const old=g.fromChangelog(starter,"1.0.0","enUS").project;
    assert.ok(!g.toChangelog(old).includes("## [1.1.0]"));
    old.releases[0].yanked="true";
    assert.match(g.build(old,"").errors[0],/YANKED/);
});

test("format diagnostics are optional, line-specific and separate from schema errors", () => {
    const warnings=[];
    changelog.parse(starter,{warnings});
    assert.deepEqual(warnings,[]);
    const sample="## [1.0.0]\n### Fixed\n### Added\n- A\n## 1.1.0\n- B";
    assert.equal(changelog.parse(sample,{warnings}).length,2);
    for(const pattern of [/:1 · Missing release date/,/:2 · Remove empty/,/:5 · List the newest/,/Unreleased/])
        assert.ok(warnings.some(text=>pattern.test(text)));
    assert.throws(()=>changelog.parse("## 1.0.0\n### Fixxed\n- Typo"),/:2 · unknown change category/);
    const german="## [1.0.0]\n"+["Hinzugefügt","Geändert","Veraltet","Entfernt","Behoben","Sicherheit"]
        .map(h=>"### "+h+"\n- A").join("\n");
    assert.deepEqual(changelog.parse(german)[0].changes.map(c=>c.type),g.kinds.slice(0,6));
});

test("release extraction preserves author Markdown, selected links and real headings", () => {
    const log=[
        "# Changes","## [Unreleased]","- hidden","## [2.0.0]","- later",
        "## [1.2.0] - 2026-12-01","headline: Map notes","### Fixed",
        "- **Save** the [route][map]","<!-- editor only -->","~~~md","## [9.9.9]","~~~",
        "## [1.1.0] - 2026-10-25 [YANKED]","- earlier",
        "[map]: https://example.org","[unused]: https://example.org/draft"
    ].join("\n");
    const result=changelog.releaseNotes(log,{target:"v1.2.0"});
    assert.equal(result,"**Map notes**\n\n### Fixed\n- **Save** the [route][map]\n~~~md\n## [9.9.9]\n~~~\n\n[map]: https://example.org\n");
    assert.throws(()=>changelog.releaseNotes(log,{target:"1.1.0"}),/YANKED/);
    assert.throws(()=>changelog.releaseNotes(log,{target:"9.9.9"}),/not found/);
});

test("GitHub wrappers, extra sections and author headings stay distinct", () => {
    const body="An overview\n## What’s new\n### 🧭 Added\n- A\n## Try it in game\n### Added\n- hidden\n"+
        "## Install or update\n1. Download\n## Security\n- B\n## Extra details\n- C\n## For addon developers\n- dev";
    const [row]=changelog.parse(body,{github:true,bodyVersion:"1.0.0"});
    assert.equal(row.headline,"An overview");
    assert.deepEqual(row.changes,[{type:"added",text:"A"},{type:"security",text:"B"},
        {type:"important",text:"Extra details · C"}]);
});

test("workflow check is opt-in and GitHub events don't refetch notes", () => {
    const w=require("../site/workflow.js");
    const opts={addon:"Probe",changelog:"CHANGELOG.md",locale:"enUS",source:"changelog"};
    assert.match(w.build({...opts,formatCheck:"strict"}),/format-check: strict/);
    assert.match(w.build(opts),/release-notes-path/);
    assert.doesNotMatch(w.build({...opts,source:"github"}),/mode: release-notes/);
    assert.throws(()=>w.build({...opts,formatCheck:"warn\nbad"}));
});

test("GitHub introductory bullet remains a change instead of a headline", () => {
    const [row]=changelog.parse("- Review your settings\n### Fixed\n- A bug",{bodyVersion:"1.2.3",github:true});
    assert.equal(row.headline,undefined);
    assert.deepEqual(row.changes,[{type:"important",text:"Review your settings"},{type:"fixed",text:"A bug"}]);
});

test("v1 project imports keep change order and migrate old category names", () => {
    const old={profile:{},releases:[{id:"1",version:"1.0.0",new:"Map",improved:"Zone",order:"improved new"}]};
    const project=g.openProject(JSON.stringify(old));
    assert.deepEqual(g.items(project.releases[0]),[{kind:"changed",text:"Zone"},{kind:"added",text:"Map"}]);
    assert.match(g.toChangelog(project),/### Changed[\s\S]+### Added/);
    old.releases[0].added="Ambiguous";
    assert.throws(()=>g.openProject(JSON.stringify(old)),/Conflicting/);
});

test("GitHub draft sections never enter player notes", () => {
    const source="## [Unreleased]\n### Added\n- Private\n## What’s new\n### Changed\n- Released";
    const [row]=changelog.parse(source,{bodyVersion:"1.2.0",github:true});
    assert.deepEqual(row.changes,[{type:"changed",text:"Released"}]);
});

test("trimming a withdrawn release keeps its ID and validates saved projects before Lua output", () => {
    const source=Array.from({length:257},(_,i)=>"## 1.0."+i+(i===0?" [YANKED]":"")+"\n- Example").join("\n");
    const {project}=g.fromChangelog(source,"","enUS");
    const adapter="local yankedIds = {--[[trimmed withdrawals]]}";
    const saved=g.openProject(JSON.stringify(project));
    assert.match(g.build(saved,adapter).lua,/local yankedIds = \{1000000\}/);
    for (const invalid of [[-1],[1000001],[1,1],["1} print(1) --"],{}]) {
        saved.earlierWithdrawals=invalid;
        assert.equal(g.build(saved,adapter).lua,"");
    }
});
