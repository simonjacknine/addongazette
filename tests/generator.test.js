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

test("workflow downloads default to stable, read-only access and checked paths", () => {
    const workflow = require("../site/workflow.js");
    const options={addon:"MyAddon",changelog:"CHANGELOG.md",locale:"enUS",source:"changelog"};
    const yaml=workflow.build(options);
    const example = require("node:fs").readFileSync("docs/provider-generate.yml","utf8");
    assert.equal(yaml, example.replace(/\r\n/g, "\n"));
    const bigwigs = require("node:fs").readFileSync("docs/provider-bigwigs.yml","utf8");
    assert.equal(workflow.build({...options, packager:"bigwigs"}), bigwigs.replace(/\r\n/g, "\n"));
    const checkedIn = require("node:fs").readFileSync("docs/provider-bigwigs-checked-in.yml","utf8");
    assert.equal(workflow.build({...options, packager:"bigwigs", source:"provider"}), checkedIn.replace(/\r\n/g, "\n"));
    assert.match(yaml,/contents: read/);
    assert.equal(yaml.match(/simonjacknine\/addongazette@stable\b/g).length,3);
    // Every offline preset needs the same parser for generation, verification and release notes.
    const pins=text=>text.match(/simonjacknine\/addongazette@\S+/g);
    const [revision]=pins(yaml);
    assert.deepEqual(pins(yaml),Array(3).fill(revision));
    assert.deepEqual(pins(bigwigs),Array(3).fill(revision));
    assert.deepEqual(pins(checkedIn),Array(2).fill(revision));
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

test("BigWigs stages a provider, builds without publishing and verifies all archived variants", () => {
    const workflow = require("../site/workflow.js");
    const options={addon:"Atlas",source:"changelog",changelog:"docs/Changes.md",locale:"deDE",packager:"bigwigs"};
    const yaml=workflow.build({...options,projectId:"42",formatCheck:"strict",translations:{esES:"es.md"},aliases:{esMX:"esES"}});
    const build=yaml.indexOf("uses: BigWigsMods/packager@");
    assert.ok(yaml.indexOf("mode: generate")<build && build<yaml.indexOf("mode: verify-zip"));
    assert.ok(yaml.indexOf("mode: verify-zip")<yaml.indexOf("uses: actions/upload-artifact@"));
    assert.equal(yaml.match(/packager: bigwigs\n +addon-name: 'Atlas'\n +optional-dependency: 'true'/g).length,2);
    assert.match(yaml,/BigWigsMods\/packager@[a-f0-9]{40}[^\n]*\n +with:\n +args: -d\n/);
    assert.match(yaml,/archive: '\.release\/\*\.zip'/);
    assert.match(yaml,/mode: verify-zip[\s\S]*locale: deDE\n +archive:/);
    assert.match(yaml,/path: '\.release\/\*\.zip'\n +include-hidden-files: true/);
    assert.match(yaml,/contents: read[\s\S]*persist-credentials: false\n +fetch-depth: 0/);
    assert.match(yaml,/format-check: strict[\s\S]*esES=es.md[\s\S]*esMX=esES/);
    assert.match(yaml,/mode: verify-zip\n +directory-registration: 'true'\n +curseforge-project-id: '42'/);
    assert.doesNotMatch(yaml,/zip -qr|gazette-build|CF_API|secrets\.|state-branch/);
    const noRelation=workflow.build({...options,optionalDependency:false});
    assert.equal(noRelation.match(/optional-dependency: 'false'/g).length,2);
    assert.doesNotMatch(noRelation,/optional-dependency: 'true'|directory-registration/);
});

test("BigWigs validates a checked-in provider on short tags with read access and the selected locale", () => {
    const workflow=require("../site/workflow.js");
    const options={addon:"Atlas",source:"provider",locale:"frFR",packager:"bigwigs",optionalDependency:false};
    const yaml=workflow.build(options);
    assert.match(yaml,/tags: \['\*'\][\s\S]*contents: read[\s\S]*persist-credentials: false/);
    assert.match(yaml,/mode: validate[\s\S]*BigWigsMods\/packager@[\da-f]{40}[\s\S]*args: -d\n[\s\S]*mode: verify-zip/);
    assert.equal(yaml.match(/optional-dependency: 'false'\n +locale: frFR/g).length,2);
    assert.doesNotMatch(yaml,/content-locale|source:|mode: generate|changelog|release-notes|setup-node|state-|id-strategy|write/);
    for (const edit of [{idStrategy:"sequence"},{initState:true},{translations:{deDE:"de.md"}},
        {aliases:{frCA:"frFR"}},{packager:"standalone"}]) assert.throws(()=>workflow.build({...options,...edit}));
});

test("Studio uses stable regardless of the Pages commit and accepts explicit release or SHA pins", () => {
    const js=require("node:fs").readFileSync("site/workflow.js","utf8");
    const sha="06b3".repeat(10);
    for (const packager of ["standalone","bigwigs"]) {
        const settings={addon:"Atlas",source:"changelog",changelog:"CHANGELOG.md",locale:"enUS",packager};
        const render=actionRef=>require("node:vm").runInNewContext(js+"\nGazetteWorkflow.build(settings)",{
            GAZETTE_PAGES_REF:sha,settings:{...settings,actionRef}
        });
        assert.equal(render().split("addongazette@stable").length-1,3);
        for (const ref of ["stable","v1","v1.4.2","v1.4.2-hotfix",sha])
            assert.equal(render(ref).split("addongazette@"+ref+"\n").length-1,3);
        for (const ref of ["main","",null,"v1.4","v1.4.0\nrun: bad",sha+"\n","stable # yaml",{}])
            assert.throws(()=>render(ref),/Gazette Action/);
    }
});

test("migration respects a caller's pinned Gazette version while local projects default to stable", () => {
    const settings={addon:"Atlas",source:"changelog",changelog:"CHANGELOG.md",locale:"enUS",migrated:true};
    const run=ref=>require("node:child_process").execFileSync(process.execPath,["site/workflow.js"],{
        env:{...process.env,GAZETTE_ACTION_REF:ref}, input:JSON.stringify(settings),encoding:"utf8"
    });
    for (const ref of ["stable","v1","v1.4.2","abcd".repeat(10)])
        assert.equal(run(ref).split("addongazette@"+ref+"\n").length-1,3);
    for (const ref of ["","main","other\nrun: bad"])
        assert.equal(run(ref).split("addongazette@stable\n").length-1,3);
});

test("BigWigs commit source prebuilds its input or reads the specified Markdown", () => {
    const workflow = require("../site/workflow.js");
    const opts={addon:"MyAddon",source:"bigwigs",locale:"enUS",packager:"bigwigs"};
    const auto=workflow.build(opts);
    assert.match(auto,/args: -d -z[\s\S]*mode: generate\n +source: bigwigs\n +changelog: '\.release\/MyAddon\/CHANGELOG.md'[\s\S]*args: -d\n/);
    assert.doesNotMatch(auto,/mode: release-notes/);
    const supplied=workflow.build({...opts,changelog:"notes/commits.md"});
    assert.match(supplied,/changelog: 'notes\/commits.md'/);
    assert.doesNotMatch(supplied,/args: -d -z/);
    for (const edit of [{changelog:"../wrong.md"},{changelog:"bad\nrun: bad.md"},{formatCheck:"strict"},
        {optionalDependency:"false"},{packager:"standalone"},{packager:"bad"},{migrated:true},{tagSuffix:"-hotfix"}])
        assert.throws(()=>workflow.build({...opts,...edit}));
});

test("BigWigs sequence writes and initialization require separate opt-ins", () => {
    const workflow = require("../site/workflow.js");
    const opts={addon:"Atlas",source:"tag",locale:"enUS",packager:"bigwigs",idStrategy:"sequence"};
    const yaml=workflow.build(opts);
    assert.match(yaml,/contents: write\nconcurrency:\n +group: gazette-Atlas/);
    assert.match(yaml,/persist-credentials: true[\s\S]*id-strategy: sequence\n +state-branch: 'gazette-state\/Atlas'/);
    assert.match(yaml,/tags: \['\*'\]/);
    assert.doesNotMatch(yaml,/init-state/);
    assert.match(workflow.build({...opts,initState:true}),/init-state: 'true'/);
    const release=workflow.build({...opts,source:"github"});
    assert.match(release,/types: \[published\][\s\S]*release-file: .*github.event_path/);
    assert.doesNotMatch(release,/push:|tags:/);
    assert.match(workflow.build({...opts,addon:"!Atlas"}), /state-branch: 'gazette-state\/!Atlas'/);
    for (const edit of [{idStrategy:"numeric",initState:true},{idStrategy:"other"},
        {packager:"standalone"},{initState:"false"}]) assert.throws(()=>workflow.build({...opts,...edit}));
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
    assert.throws(()=>changelog.parse("## [1.0.0] - 2026-02-31\n- A"),/:1 · invalid/);
    const german="## [1.0.0]\n"+["Hinzugefügt","Geändert","Veraltet","Entfernt","Behoben","Sicherheit"]
        .map(h=>"### "+h+"\n- A").join("\n");
    assert.deepEqual(changelog.parse(german)[0].changes.map(c=>c.type),g.kinds.slice(0,6));
});

test("Studio keeps mixed notes in order and preserves custom headings on each item", () => {
    const source=["## [Unreleased]", "### Tooling", "- Draft", "## 1.2.3",
        "Library updated.", "", "- Map refresh", "### Added", "- Filter", "### For **addon** authors",
        "- New callback", "- Neuer Menüpunkt", "### Fixed", "- Search", "## 1.2.2", "- Earlier"
    ].join("\n");
    const {project}=g.fromChangelog(source,"","enUS");
    const saved=g.openProject(JSON.stringify(project));
    const expected=[
        {kind:"changed",text:"Library updated."}, {kind:"changed",text:"Map refresh"},
        {kind:"added",text:"Filter"}, {kind:"changed",text:"For addon authors · New callback"},
        {kind:"changed",text:"For addon authors · Neuer Menüpunkt"}, {kind:"fixed",text:"Search"}
    ];
    assert.equal(saved.releases[0].lines,"Earlier");
    assert.deepEqual(g.items(saved.releases[1]),expected);
    assert.equal(g.toChangelog(saved),source);
    assert.doesNotMatch(g.build(saved,"").lua,/Draft/);
    assert.match(changelog.releaseNotes(source,{target:"1.2.3"}),/### For \*\*addon\*\* authors/);
    saved.releases[1].added="Two filters";
    const edited=g.fromChangelog(g.toChangelog(saved),"","enUS");
    assert.deepEqual(g.items(edited.project.releases[1]),expected.with(2,{kind:"added",text:"Two filters"}));
});

test("strict Studio imports reject custom and mixed sections with source lines", () => {
    const header="## [Unreleased]\n## [1.0.0] - 2026-12-01\n";
    for (const [body,line] of [["### Fixxed\n- Typo",3],["- First\n### Added\n- Second",4]]) {
        const warnings=[];
        const [row]=changelog.parse(header+body,{warnings});
        assert.equal(row.changes[0].type,"changed");
        assert.equal(warnings.length,1);
        assert.match(warnings[0],new RegExp("CHANGELOG.md:"+line+" · "));
        assert.throws(()=>g.fromChangelog(header+body,"","enUS",{strict:true}),new RegExp(":"+line+" · "));
    }
    assert.throws(()=>g.fromChangelog("## 1.0.0\n- Plain","","enUS",{strict:true}),/:1 · /);
    assert.deepEqual(g.fromChangelog(starter,"","enUS",{strict:true}),g.fromChangelog(starter,"","enUS"));
});

test("mixed notes respect the combined count and the UTF-8 size including labels", () => {
    const prefix="## 1.2.3\n";
    const mixed=prefix+"- A\n".repeat(191)+"### Added\n- B";
    assert.equal(changelog.parse(mixed)[0].changes.length,192);
    assert.throws(()=>changelog.parse(mixed+"\n- C"),/more than 192/);
    const section=prefix+"### Tools\n- "+"ä".repeat(1019)+"!";
    assert.equal(Buffer.byteLength(changelog.parse(section)[0].changes[0].text),2048);
    assert.throws(()=>changelog.parse(section+"!"),/:3 · .*2048/);
    assert.throws(()=>changelog.parse(prefix+"### Tools"),/empty release/);
    assert.deepEqual(changelog.parse(prefix+"- Plain\n### Fixed")[0].lines,["Plain"]);
});

test("standalone release bodies keep their source-specific heading rules", () => {
    const source="### Tools\n- Update";
    assert.throws(()=>changelog.parse(source,{bodyVersion:"1.2.3"}),/unknown change category/);
    assert.deepEqual(changelog.parse(source,{bodyVersion:"1.2.3",github:true})[0].changes,
        [{type:"important",text:"Tools · Update"}]);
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

test("existing-job steps reuse the workflow's selected Gazette inputs and isolate staging paths", () => {
    const workflow = require("../site/workflow.js");
    const options = {addon:"Atlas", locale:"deDE", source:"changelog", changelog:"docs/Changes.md",
        aliases:{esMX:"esES"}, translations:{esES:"es.md"}, formatCheck:"strict", projectId:"42",
        actionRef:"a".repeat(40)};
    for (const packager of ["standalone", "bigwigs"]) {
        const settings = {...options, packager, optionalDependency:packager==="standalone"};
        const {before, after} = workflow.steps(settings);
        const yaml = workflow.build(settings);
        assert.match(before, /mode: generate[\s\S]*content-locale: deDE[\s\S]*format-check: strict/);
        assert.match(before, /translations: \|\n      esES=es.md\n    locale-aliases: \|\n      esMX=esES/);
        assert.match(after, /id: gazette_check[\s\S]*mode: verify-zip[\s\S]*curseforge-project-id: '42'/);
        assert.match(after, packager==="bigwigs" ? /archive: '\.release\/\*\.zip'/ : /archive: 'dist\/Atlas.zip'/);
        for (const step of [before, after]) {
            assert.ok(step.includes("simonjacknine/addongazette@"+settings.actionRef));
            assert.match(step, packager==="bigwigs" ? /optional-dependency: 'false'/ : /toc: 'dist\/Atlas\/Atlas.toc'/);
            assert.doesNotMatch(step, /runner\.temp|actions\/upload-artifact/);
            const embedded = step.replace("  id: gazette_check\n","").replaceAll("dist/","${{ runner.temp }}/gazette-build/");
            assert.ok(yaml.includes(embedded.replace(/^/gm, "      ")));
        }
    }
    const checkedIn = workflow.steps({addon:"Atlas", locale:"frFR", packager:"bigwigs", source:"provider"});
    assert.match(checkedIn.before, /mode: validate[\s\S]*optional-dependency: 'true'\n    locale: frFR/);
    assert.doesNotMatch(checkedIn.before, /generate|source:|content-locale/);
});

test("existing-job steps require valid settings without extra triggers, prebuilds or ledger writes", () => {
    const workflow = require("../site/workflow.js");
    const options = {addon:"Atlas", locale:"enUS", changelog:"CHANGELOG.md", source:"changelog"};
    for (const extra of [{source:"tag"}, {source:"github"}, {tagSuffix:"-hotfix"}, {migrated:true},
        {packager:"bigwigs", source:"bigwigs", changelog:""}, {packager:"bigwigs", idStrategy:"sequence"}]) {
        assert.equal(workflow.steps({...options, ...extra}), null);
    }
    assert.throws(() => workflow.steps({...options, changelog:"../private.md"}));
    assert.throws(() => workflow.steps({...options, actionRef:"main"}));
});

test("the public author guides link all three Studio routes and show the generated steps", () => {
    const read = path => require("node:fs").readFileSync(path, "utf8");
    const workflow = require("../site/workflow.js");
    const options = {addon:"MyAddon", locale:"enUS", changelog:"CHANGELOG.md", source:"changelog"};
    for (const file of ["README.md", "docs/CURSEFORGE.md", "docs/QUICKSTART.md", "docs/GENERATION.md", "docs/BIGWIGS.md"]) {
        const markdown = read(file);
        for (const route of ["existing","bigwigs","workflow"])
            assert.ok(markdown.includes("https://simonjacknine.github.io/addongazette/#"+route), file+" #"+route);
        if (["README.md","docs/GENERATION.md","docs/BIGWIGS.md"].includes(file)) {
            const packager = file==="docs/BIGWIGS.md" ? "bigwigs" : "standalone";
            const {before,after} = workflow.steps({...options, packager});
            assert.ok(markdown.includes(before+"\n"), file+" preparation");
            assert.ok(markdown.includes(after+"\n"), file+" verification");
        }
    }
});

test("custom build paths apply only to the two existing-job steps", () => {
    const workflow = require("../site/workflow.js");
    const options = {addon:"!Atlas", locale:"enUS", changelog:"CHANGELOG.md", source:"changelog"};
    for (const packager of ["standalone", "bigwigs"]) {
        const defaults = {...options, packager};
        assert.deepEqual(workflow.steps({...defaults, stagedToc:"", archivePath:""}), workflow.steps(defaults));
        const stagedToc = "./build/retail/!Atlas/!Atlas.toc";
        const archivePath = "packages/!Atlas-1.2.3.zip";
        const custom = {...defaults, stagedToc, archivePath};
        const {before, after} = workflow.steps(custom);
        for (const step of [before, after]) {
            assert.equal(step.includes("toc: '"+stagedToc+"'"), packager==="standalone");
        }
        assert.ok(after.includes("archive: '"+archivePath+"'"));
        assert.equal(workflow.build(custom), workflow.build(defaults));
    }
    for (const archivePath of ["packages/*.zip", ".release/!Atlas-*.zip", "Atlas.zip"]) {
        const {after} = workflow.steps({...options, packager:"bigwigs", archivePath});
        assert.ok(after.includes("archive: '"+archivePath+"'"));
    }
});

test("existing-job paths reject unsafe YAML, mismatched manifests and ambiguous ZIPs", () => {
    const workflow = require("../site/workflow.js");
    const options = {addon:"Atlas", locale:"enUS", changelog:"CHANGELOG.md", source:"changelog"};
    for (const prefix of ["../", "build/../", "/", "build//", "C:/", "out\\", "tag'/", "build\n/", "${{ github.ref }}/", "*/"]) {
        assert.throws(() => workflow.steps({...options, stagedToc:prefix+"Atlas.toc"}));
        for (const packager of ["standalone", "bigwigs"]) {
            assert.throws(() => workflow.steps({...options, packager, archivePath:prefix+"Atlas.zip"}));
        }
    }
    for (const stagedToc of ["atlas.toc", "OtherAtlas.toc", "Atlas.toc\n", "Atlas.lua", ["Atlas.toc"]]) {
        assert.throws(() => workflow.steps({...options, stagedToc}));
    }
    for (const archivePath of ["dist/*.zip", "build/Atlas.tar", "a.zip\n", ".zip", "out/${{github.ref}}.zip", ["Atlas.zip"]]) {
        assert.throws(() => workflow.steps({...options, archivePath}));
    }
});
