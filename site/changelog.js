// Shared by the offline editor and the command line. Read Markdown as data only.
const GazetteChangelog = (() => {
    const categories = new Map([
        ["new", ["added","new","neu","hinzugefügt"]],
        ["improved", ["changed","improved","geändert","verbessert"]],
        ["fixed", ["fixed","behoben","fehlerbehebungen","korrigiert"]],
        ["important", ["important","wichtig","deprecated","removed","security","veraltet","entfernt","sicherheit"]]
    ].flatMap(([kind, names]) => names.map(name => [name,kind])));
    const size = text => new TextEncoder().encode(text).length;
    const canonical = version => version.trim().replace(/^v(?=\d)/,"");

    function numericId(version) {
        const parts = canonical(version).split(".");
        const [x,y,z] = parts.map(Number);
        if (parts.length !== 3 || parts.some(p => !/^(0|[1-9][0-9]*)$/.test(p))
            || x>2146 || y>999 || z>999 || x+y+z===0) {
            throw Error("Invalid numeric version " + version + ". Use X.Y.Z or the sequence strategy.");
        }
        return x*1000000+y*1000+z;
    }

    function inline(text) {
        return text.replace(/!?\[([^\[\]]+)\](?:\([^)]*\)|\[[^\]]*\])/g,"$1")
            .replace(/\*\*([^*]+)\*\*/g,"$1").replace(/`([^`]+)`/g,"$1")
            .replace(/\s+/gu," ").trim();
    }

    // A standalone release body (GitHub or annotated tag) already has a version.
    function parse(source, {file="CHANGELOG.md", bodyVersion="", numeric=true, tagSuffix=""}={}) {
        const releases = [], seen = new Set();
        let row, section, pending, fence, comment=false, skipContributors=false;
        function fail(line, reason) { throw Error(file+":"+line+" · "+reason); }
        function flush() {
            if (!pending) return;
            const text = inline(pending.parts.join(" "));
            const at = pending.line;
            pending = null;
            if (!text) fail(at, "empty change");
            const change = section?.prefix ? section.prefix+" · "+text : text;
            if (size(change)>2048) fail(at, "change exceeds 2048 UTF-8 bytes");
            if (/[\x00-\x1f\x7f]/.test(change)) fail(at, "control character in change");
            const key=section ? "changes" : "lines";
            if ((row.lines && section) || (row.changes && !section))
                fail(at, "use either a plain list or change categories in this release");
            const list=row[key] ||= [];
            list.push(section ? {type:section.kind,text:change} : change);
            if (list.length>192) fail(at, "more than 192 changes in one release");
        }
        function finish() {
            flush();
            if (row && !row.changes && !row.lines) fail(row.line,"empty release "+row.version);
            row=null;
            section=null;
        }
        function begin(title, line) {
            finish();
            const match=title.match(/^(?:\[([^\]]+)\](?:\([^)]+\))?|([^\s\[\]]+))(?:\s+[-–—]\s+(\S+))?$/);
            if (!match) fail(line,"expected ## [version] - YYYY-MM-DD or ## version");
            const raw=match[1] || match[2];
            if (/^(unreleased|unveröffentlicht|draft|entwurf)$/i.test(raw)) return;
            let version=canonical(raw);
            if (tagSuffix && version.endsWith(tagSuffix)) version=version.slice(0,-tagSuffix.length);
            if (!version || size(version)>80 || /[\s\x00-\x1f\x7f]/.test(version))
                fail(line,"invalid release version");
            if (seen.has(version)) fail(line,"duplicate version "+version);
            seen.add(version);
            row={version,line};
            if (numeric) {
                try { row.id=numericId(version); } catch (e) { fail(line,e.message); }
            }
            const date=match[3];
            if (date) {
                if (!/^\d{4}-\d\d-\d\d$/.test(date) || date.startsWith("0000") ||
                    !Number.isFinite(Date.parse(date)) || new Date(date).toISOString().slice(0,10)!==date)
                    fail(line,"invalid YYYY-MM-DD date");
                row.date=date;
            }
            releases.push(row);
        }
        if (bodyVersion) begin(bodyVersion,1);
        const lines=source.replace(/^\ufeff/,"").split(/\r\n?|\n/);
        for (let i=0;i<lines.length;i++) {
            const line=i+1;
            let text=lines[i].trim();
            if (fence) {
                if (text.startsWith(fence) && text.split(fence[0]).join("")==="") fence=null;
                continue;
            }
            if (comment) {
                if (text.includes("-->")) comment=false;
                continue;
            }
            if (text.startsWith("<!--")) { comment=!text.includes("-->"); continue; }
            const opening=text.match(/^(`{3,}|~{3,})/);
            if (opening) { flush(); fence=opening[1]; continue; }
            if (!text || /^\[[^\]]+\]:\s/.test(text) || /^[-*_]{3,}$/.test(text)) { flush(); continue; }
            const heading=text.match(/^(#{1,6})\s+(.+)$/);
            if (heading) {
                const level=heading[1].length;
                const title=heading[2].replace(/\s+#+$/,"").trim();
                if (level===2 && !bodyVersion) { begin(title,line); continue; }
                if (!row) continue;
                flush();
                const kind=categories.get(title.toLowerCase());
                skipContributors=bodyVersion && /^new contributors$/i.test(title);
                if (skipContributors || (bodyVersion && /^(what['’]s changed|release notes|changes|changelog)$/i.test(title)))
                    continue;
                if (!kind) fail(line,"unknown change category "+title);
                if (bodyVersion && row.lines?.length===1 && !section && !row.headline && size(row.lines[0])<=240) {
                    row.headline=row.lines[0];
                    delete row.lines;
                }
                section={kind,prefix:kind==="important" && !/^(important|wichtig)$/i.test(title) ? title : ""};
                continue;
            }
            if (!row || skipContributors || (bodyVersion && /^\*{0,2}full changelog\*{0,2}:/i.test(text))) continue;
            const headline=text.match(/^headline:\s*(.*)$/i);
            if (headline) {
                if (row.headline || section || pending || row.lines || row.changes)
                    fail(line,"put one headline before all changes");
                row.headline=inline(headline[1]);
                if (!row.headline || size(row.headline)>240 || /[\x00-\x1f\x7f]/.test(row.headline))
                    fail(line,"headline must be 1–240 UTF-8 bytes of text");
                continue;
            }
            const bullet=text.match(/^(?:[-*+]|\d+\.)\s+(.+)$/);
            if (bullet) { flush(); text=bullet[1]; }
            if (!pending) pending={line,parts:[]};
            pending.parts.push(text);
        }
        if (fence || comment) fail(lines.length,"unclosed fence or comment");
        finish();
        if (!releases.length) fail(1,"no published releases found");
        return releases;
    }

    function select(rows, target) {
        const version=target && canonical(target);
        const selected=version && rows.find(row=>row.version===version);
        if (version && !selected) throw Error("Release "+version+" not found");
        return rows.filter(r=>!selected || r.id<=selected.id).sort((a,b)=>a.id-b.id);
    }
    return {parse,numericId,canonical,select};
})();

if (typeof module!=="undefined") {
    module.exports=GazetteChangelog;
    if (require.main===module) {
        try {
            const requests=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
            const result=requests.map(({source,...opts})=>{
                const rows=GazetteChangelog.parse(source,opts);
                if (opts.target && !rows.some(row=>row.version===opts.target))
                    throw Error(opts.file+":1 · Release "+opts.target+" not found");
                return opts.numeric ? GazetteChangelog.select(rows,opts.target) : rows;
            });
            process.stdout.write(JSON.stringify(result));
        } catch (e) {
            process.stderr.write(e.message+"\n");
            process.exitCode=1;
        }
    }
}
