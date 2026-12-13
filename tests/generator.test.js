const {test} = require("node:test");
const assert = require("node:assert/strict");
const g = require("../site/generator.js");
function example() {
    return {
        profile: {title:'Map "Tools"', category:"quests", locale:"deDE", logo:"123"},
        releases: [
            {id:"2", version:"1.1β", fixed:"Fix paths \\ and quotes \"\nText ]]"},
            {id:"1", version:"1.0", new:"Map pins"}
        ]
    };
}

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
    data.releases[1].new="\ud800";
    assert.ok(g.build(data,"").errors.length);
    data.releases[1].new="📚";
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
    data.releases[0].new="Mixed";
    assert.ok(g.build(data,"").errors.length);
    assert.throws(()=>g.fromChangelog(source,"1.2.3","enUS"),/not found/);
    assert.throws(()=>g.fromChangelog(source,"","unknown"),/language/);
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
    assert.equal(yaml.match(/simonjacknine\/addongazette@[a-f0-9]{40}/g).length,2);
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
