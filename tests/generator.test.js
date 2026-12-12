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
