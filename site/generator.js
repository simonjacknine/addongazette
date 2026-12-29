// Pure data-to-Lua conversion. Never interpolate user input as Lua identifiers.
const GazetteGenerator = (() => {
    const markdown = typeof module === "undefined" ? GazetteChangelog : require("./changelog.js");
    const kinds = markdown.kinds;
    const profileKeys = ["title", "author", "category", "locale", "logo", "description"];
    const releaseKeys = ["id", "version", "headline", "date", ...kinds, "lines"];
    const bytes = text => new TextEncoder().encode(text).length;
    const validId = text => /^[1-9][0-9]*$/.test(text) && Number(text) <= 2147483647;
    const quote = value => JSON.stringify(value);
    function openProject(text) {
        const data = JSON.parse(text);
        const row = (value, fields) => value && typeof value === "object" && !Array.isArray(value)
            && Object.entries(value).every(([key,v]) => fields.includes(key) && typeof v === "string");
        if (!row(data?.profile,profileKeys) || !Array.isArray(data.releases)
            || !data.releases.length || data.releases.length > 256
            || !data.releases.every(r => row(r,[...releaseKeys,"order","yanked","new","improved"]))) throw Error("Invalid Gazette project");
        for (const release of data.releases) {
            for (const [old,kind] of [["new","added"],["improved","changed"]]) {
                if (!Object.hasOwn(release,old)) continue;
                if (Object.hasOwn(release,kind)) throw Error("Conflicting change types in Gazette project");
                release[kind]=release[old];
                delete release[old];
                if (release.order) release.order=release.order.split(" ").map(k=>k===old ? kind : k).join(" ");
            }
            if (release.yanked!==undefined && release.yanked!=="true") throw Error("Invalid withdrawal status");
        }
        const project = {profile:data.profile, releases:data.releases};
        if (data.idStrategy==="numeric") project.idStrategy="numeric";
        if (typeof data.source==="string") project.source=data.source;
        if (data.earlierWithdrawals!==undefined) project.earlierWithdrawals=data.earlierWithdrawals;
        return project;
    }

    function fromChangelog(text,target,locale,{strict=false,onItem=null}={}) {
        if (bytes(text)>8*1024*1024) throw Error("Choose a changelog up to 8 MiB.");
        if (!/^[a-z]{2}[A-Z]{2}$/.test(locale)) throw Error("Choose a language such as enUS.");
        const all=markdown.parse(text,{strict,onItem});
        const rows=markdown.select(all,target.trim());
        const releases=[];
        let total=0;
        for (const row of rows.slice().reverse()) {
            const content=row.lines || row.changes.map(c=>c.text);
            total+=content.reduce((n,line)=>n+bytes(line),0);
            if (total>524288 || releases.length===256) break;
            const release={id:String(row.id),version:row.version};
            if (row.date) release.date=row.date;
            if (row.yanked) release.yanked="true";
            if (row.headline) release.headline=row.headline;
            if (row.lines) release.lines=row.lines.join("\n");
            else {
                release.order=row.changes.map(c=>c.type).join(" ");
                for (const kind of kinds) {
                    const group=row.changes.filter(c=>c.type===kind);
                    if (group.length) release[kind]=group.map(c=>c.text).join("\n");
                }
            }
            releases.push(release);
        }
        const project={profile:{locale},releases:releases.reverse(),idStrategy:"numeric"};
        // Preserve the authoring file only for a complete import. Never put it in Lua.
        if (all.length===releases.length) project.source=text;
        const earlier=rows.slice(0,rows.length-releases.length).filter(r=>r.yanked).map(r=>r.id);
        if (earlier.length) project.earlierWithdrawals=earlier;
        return {project,trimmed:rows.length-releases.length};
    }

    function autoId(version) {
        try { return String(markdown.numericId(version || "")); } catch { return ""; }
    }

    function lines(text) {
        return (text || "").split(/\r\n?|\n/).map(x => x.trim()).filter(Boolean);
    }

    // Keep repeated categories in their source order. Regroup if the author
    // adds or removes items after importing the file.
    function items(row) {
        const grouped=new Map([...kinds,"lines"].map(k=>[k,lines(row[k])]));
        const all=[...grouped].flatMap(([kind,texts])=>texts.map(text=>({kind,text})));
        const order=row.order?.split(" ");
        if (order?.length!==all.length || all.length>192) return all;
        const sorted=order.map(kind=>({kind,text:grouped.get(kind)?.shift()}));
        return sorted.every(item=>item.text) ? sorted : all;
    }

    function toChangelog(project) {
        const {errors}=build(project,"");
        if (errors.length) throw Error(errors[0]);
        const rows=project.releases.map(r=>{
            const row={id:Number(r.id),version:r.version.trim()};
            if (r.date) row.date=r.date.trim();
            if (r.headline?.trim()) row.headline=r.headline.trim();
            if (r.yanked) row.yanked=true;
            const entries=items(r);
            if (entries[0].kind==="lines") row.lines=entries.map(c=>c.text);
            else row.changes=entries.map(c=>({type:c.kind,text:c.text}));
            return row;
        });
        return markdown.toMarkdown(rows,project.source);
    }

    function build(data, adapter) {
        const errors = [];
        const ids = new Set();
        let size = 0;
        function field(label, value, limit, required=false) {
            if (required && !value) errors.push(label + " is required.");
            if (/[\x00-\x1f\x7f]/.test(value)) errors.push(label + " contains control characters.");
            if (/[\uD800-\uDFFF]/u.test(value)) errors.push(label + " contains invalid Unicode.");
            if (bytes(value)>limit) errors.push(label + " exceeds " + limit + " UTF-8 bytes.");
        }

        const profile = [];
        for (const key of profileKeys) {
            const value = (data.profile[key] || "").trim();
            if (!value) continue;
            field(key,value,({description:240,logo:160,locale:4})[key] || 96);
            if (key==="category" && !["quests","combat","interface","utility","other"].includes(value)) errors.push("Unknown category.");
            if (key==="locale" && !/^[a-z]{2}[A-Z]{2}$/.test(value)) errors.push("Use a language code like enUS.");
            const numeric = key==="logo" && validId(value);
            if (key==="logo" && !numeric && (!/^[\w-][\w .\/-]*\.(blp|tga)$/i.test(value)
                || value.includes("..") || value.includes("//"))) errors.push("Logo needs a file ID or a relative .blp or .tga path.");
            profile.push("    " + key + " = " + (numeric ? value : quote(value)) + ",");
        }

        if (!data.releases.length || data.releases.length>256) errors.push("Include 1–256 releases.");
        const highest = Math.max(...data.releases.map(r=>Number(r.id)));
        const first = Math.min(...data.releases.map(r=>Number(r.id)));
        const earlier = data.earlierWithdrawals ?? [];
        if (!Array.isArray(earlier) || earlier.length + data.releases.filter(r=>r.yanked).length>256
            || new Set(earlier).size!==earlier.length
            || !earlier.every(id=>Number.isSafeInteger(id) && id>0 && id<first)) {
            errors.push("Keep at most 256 distinct withdrawals. Trimmed IDs must precede bundled history.");
        } else {
            adapter=adapter.replace("--[[trimmed withdrawals]]",earlier.join(", "));
        }
        const entries = data.releases.map((r,index) => {
            const id = (r.id || "").trim();
            const label = "Release " + (index+1) + " · ";
            if (data.idStrategy==="numeric" && (!id || id!==autoId(r.version)))
                errors.push(label+"use an X.Y.Z version for automatic IDs.");
            if (!validId(id)) errors.push(label+"ID must be an integer from 1 to 2147483647.");
            if (ids.has(id)) errors.push(label+"ID "+id+" is already used.");
            ids.add(id);
            const fields = ["        id = " + id + ","];
            for (const [key,max] of [["version",80],["date",48],["headline",240]]) {
                const value = (r[key] || "").trim();
                field(label+key,value,max,key==="version");
                if (!value) continue;
                if (key==="date" && (!/^\d{4}-\d\d-\d\d$/.test(value) || !Number.isFinite(Date.parse(value))
                    || new Date(value).toISOString().slice(0,10)!==value || value.startsWith("0000"))) errors.push(label+"use a valid YYYY-MM-DD date.");
                fields.push("        " + key + " = " + quote(value) + ",");
            }
            if (r.yanked) {
                if (r.yanked!=="true" || Number(id)===highest) errors.push(label+"the installed release cannot be [YANKED].");
                fields.push("        yanked = true,");
            }
            const changes = [];
            const plain=lines(r.lines).length>0;
            if (plain && kinds.some(k=>lines(r[k]).length))
                errors.push(label+"use either plain notes or categories for this release.");
            items(r).forEach(({kind,text},i)=>{
                field(label+kind+" line "+(i+1),text,2048);
                size += bytes(text);
                const item=plain ? quote(text) : "{ type = " + quote(kind) + ", text = " + quote(text) + " }";
                changes.push("            "+item+",");
            });
            if (!changes.length || changes.length>192) errors.push(label+"include 1–192 changes, one per line.");
            return "    {\n"+fields.join("\n")+"\n        "+(plain ? "lines" : "changes")+" = {\n"+changes.join("\n")+"\n        },\n    },";
        });
        if (size>524288) errors.push("Change text exceeds 512 KiB across all releases.");
        const lua = errors.length ? "" : "-- Generated by Addon Gazette · API v1.1\nlocal profile = {\n"+profile.join("\n")+
            "\n}\nlocal releases = {\n"+entries.join("\n")+"\n}\n\n"+adapter;
        return {errors,lua};
    }
    return {build,openProject,fromChangelog,toChangelog,autoId,items,lines,kinds,profileKeys,releaseKeys};
})();
if (typeof module !== "undefined") module.exports = GazetteGenerator;
