// Shared by the offline editor and the command line. Read Markdown as data only.
const GazetteChangelog = (() => {
    const categories = new Map([
        ["added", ["added","new","neu","hinzugefügt"]],
        ["changed", ["changed","improved","geändert","verbessert"]],
        ["deprecated", ["deprecated","veraltet","abgekündigt"]],
        ["removed", ["removed","entfernt"]],
        ["fixed", ["fixed","behoben","fehlerbehebungen","korrigiert"]],
        ["security", ["security","sicherheit"]],
        ["important", ["important","wichtig","breaking changes"]]
    ].flatMap(([kind, names]) => names.map(name => [name,kind])));
    const kinds = Object.freeze([...new Set(categories.values())]);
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
            .replace(/\s+/gu," ").trim()
            .replace(/&#(38|42|60|91|96);/g,(_,n)=>String.fromCharCode(Number(n)));
    }

    // Release descriptions often include web-only sections. Keep unknown
    // change headings visible with their text, never discard an entire release.
    const extra=/^(?:new contributors|contributors|credits|installation|install(?: or update)?|how to install|downloads?|assets|try it in game|for addon developers|full changelog|installation und update|im spiel ausprobieren|für addon-entwickler)$/i;
    const wrapper=/^(?:what['’]?s (?:new|changed)|release notes|changes|changelog|highlights|neuigkeiten|was ist neu|änderungen)$/i;

    // A standalone release body (GitHub or annotated tag) already has a version.
    function parse(source, {file="CHANGELOG.md", bodyVersion="", github=false, numeric=true,
        tagSuffix="", warnings=null, strict=false, document=null, onItem=null}={}) {
        const releases = [], seen = new Set();
        const diagnostics=warnings || (strict ? [] : null);
        let row, section, pending, fence, comment=false, skipLevel=0;
        function fail(line, reason) { throw Error(file+":"+line+" · "+reason); }
        let unreleased=false, lastDate, lastId, intro=false;
        function warn(line, reason) {
            if (diagnostics && !bodyVersion) diagnostics.push(file+":"+line+" · "+reason);
        }
        function endSection() {
            flush();
            if (section && !section.used) warn(section.line,"Remove empty categories.");
            section=null;
        }
        function flush() {
            if (!pending) return;
            const text = inline(pending.parts.join(" "));
            const at = pending.line;
            if (bodyVersion && !section && !row.lines) intro=!pending.bullet;
            pending = null;
            if (!text) fail(at, "empty change");
            const change = section?.prefix ? section.prefix+" · "+text : text;
            if (size(change)>2048) fail(at, "change exceeds 2048 UTF-8 bytes");
            if (/[\x00-\x1f\x7f]/.test(change)) fail(at, "control character in change");
            if (github && row.changes && !section) section={kind:"important"};
            // Wait for the first actual section item. An empty heading must
            // not change a previously valid plain release or its stored hash.
            if (!bodyVersion && row.lines && section) {
                warn(section.line,"Mixed lists. Put the opening notes under ### Changed.");
                row.changes=row.lines.map(text=>({type:"changed",text}));
                delete row.lines;
            }
            const key=section ? "changes" : "lines";
            if ((row.lines && section) || (row.changes && !section))
                fail(at, "use either a plain list or change categories in this release");
            if (section) section.used=true;
            const list=row[key] ||= [];
            // Optional source locations for Studio. Never include line numbers in provider data.
            onItem?.(row.version, at);
            list.push(section ? {type:section.kind,text:change} : change);
            if (list.length>192) fail(at, "more than 192 changes in one release");
        }
        function finish() {
            endSection();
            if (row && !row.changes && !row.lines) fail(row.line,"empty release "+row.version);
            if (row?.lines) warn(row.line,"Group changes under ### Added, Changed, Deprecated, Removed, Fixed or Security.");
            row=null;
        }
        function begin(title, line) {
            finish();
            const yanked=/\s+\[YANKED\]$/i.test(title);
            if (yanked) title=title.replace(/\s+\[YANKED\]$/i,"");
            const match=title.match(/^(?:\[([^\]]+)\](?:\([^)]+\))?|([^\s\[\]]+))(?:\s+[-–—]\s+(\S+))?$/);
            if (!match) fail(line,"expected ## [version] - YYYY-MM-DD or ## version");
            const raw=match[1] || match[2];
            if (/^(unreleased|unveröffentlicht|draft|entwurf)$/i.test(raw)) {
                if (/^(unreleased|unveröffentlicht)$/i.test(raw)) {
                    if (unreleased || releases.length) warn(line,"Use one [Unreleased] section at the top.");
                    unreleased=true;
                }
                return;
            }
            if (!match[1]) warn(line,"Use a linkable ## [version] heading.");
            let version=canonical(raw);
            if (tagSuffix && version.endsWith(tagSuffix)) version=version.slice(0,-tagSuffix.length);
            if (!version || size(version)>80 || /[\s\x00-\x1f\x7f]/.test(version))
                fail(line,"invalid release version");
            if (seen.has(version)) fail(line,"duplicate version "+version);
            seen.add(version);
            row={version,line};
            if (yanked) row.yanked=true;
            if (numeric) {
                try { row.id=numericId(version); } catch (e) { fail(line,e.message); }
            }
            const date=match[3];
            if (date) {
                if (!/^\d{4}-\d\d-\d\d$/.test(date) || date.startsWith("0000") ||
                    !Number.isFinite(Date.parse(date)) || new Date(date).toISOString().slice(0,10)!==date)
                    fail(line,"invalid YYYY-MM-DD date");
                row.date=date;
            } else warn(line,"Missing release date. Use YYYY-MM-DD.");
            if ((lastDate && date>lastDate) || (numeric && row.id>lastId))
                warn(line,"List the newest release first.");
            lastDate=date || lastDate;
            lastId=row.id;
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
                document?.omit.add(line);
                if (text.includes("-->")) comment=false;
                continue;
            }
            if (text.startsWith("<!--")) { document?.omit.add(line); comment=!text.includes("-->"); continue; }
            const opening=text.match(/^(`{3,}|~{3,})/);
            if (opening) { flush(); fence=opening[1]; continue; }
            const reference=text.match(/^\[([^\]]+)\]:\s/);
            if (reference) {
                document?.omit.add(line);
                document?.links.set(reference[1].toLowerCase(),text);
            }
            if (!text || reference || /^[-*_]{3,}$/.test(text)) { flush(); continue; }
            const heading=text.match(/^(#{1,6})\s+(.+)$/);
            if (heading) {
                const level=heading[1].length;
                const title=heading[2].replace(/\s+#+$/,"").trim();
                if (level===2 && !bodyVersion) { document?.headings.push(line); begin(title,line); continue; }
                if (!row) continue;
                endSection();
                if (skipLevel && level>skipLevel) continue;
                skipLevel=0;
                const label=github ? inline(title).replace(/^[^\p{L}\d\[]+/u,"").replace(/[?:]+$/,"").trim() : title;
                if (bodyVersion && (github ? extra.test(label) || /^\[?(unreleased|draft|unveröffentlicht|entwurf)\]?$/i.test(label)
                    : /^new contributors$/i.test(title))) {
                    skipLevel=level;
                    section=null;
                    continue;
                }
                if (github && /\[YANKED\]/i.test(title)) fail(line,"cannot import a [YANKED] release");
                if (bodyVersion && wrapper.test(label)) {
                    section=null;
                    continue;
                }
                const kind=categories.get(label.toLowerCase());
                if (!kind && !github) {
                    if (bodyVersion) fail(line,"unknown change category "+title+
                        ". Try Added, Changed, Deprecated, Removed, Fixed or Security.");
                    warn(line,"Custom section “"+title+"” maps to Changed. Use a standard heading for strict checks.");
                    section={kind:"changed",prefix:inline(title),line};
                    continue;
                }
                if (bodyVersion && intro && row.lines?.length===1 && !row.headline && size(row.lines[0])<=240) {
                    row.headline=row.lines[0];
                    delete row.lines;
                }
                if (github && row.lines) {
                    row.changes=row.lines.map(text=>({type:"important",text}));
                    delete row.lines;
                }
                if (level!==3 || !kind || kind==="important" || title!==kind[0].toUpperCase()+kind.slice(1))
                    warn(line,"Use a standard ### category. "+title+" is a Gazette extension.");
                section={kind:kind || "important",prefix:!kind ? inline(title) : "",line};
                continue;
            }
            if (!row || skipLevel || (bodyVersion && /^\*{0,2}full changelog\*{0,2}:/i.test(text))) continue;
            const headline=text.match(/^headline:\s*(.*)$/i);
            if (headline) {
                if (row.headline || section || pending || row.lines || row.changes)
                    fail(line,"put one headline before all changes");
                document?.titles.add(line);
                row.headline=inline(headline[1]);
                if (!row.headline || size(row.headline)>240 || /[\x00-\x1f\x7f]/.test(row.headline))
                    fail(line,"headline must be 1–240 UTF-8 bytes of text");
                continue;
            }
            const bullet=text.match(/^(?:[-*+]|\d+\.)\s+(.+)$/);
            if (bullet) { flush(); text=bullet[1]; }
            if (!pending) pending={line,parts:[],bullet:!!bullet};
            pending.parts.push(text);
        }
        if (fence || comment) fail(lines.length,"unclosed fence or comment");
        finish();
        if (!unreleased) warn(1,"Add ## [Unreleased] above the latest release.");
        if (!releases.length && !(warnings && unreleased)) fail(1,"no published releases found");
        if (strict && diagnostics.length) throw Error(diagnostics.slice(0,30).join("\n"));
        return releases;
    }

    function indexDocument(source, options) {
        const document={headings:[],omit:new Set(),titles:new Set(),links:new Map()};
        const rows=parse(source,{...options,numeric:false,document});
        return {document, rows};
    }

    // Text copied from an API record may contain literal Markdown punctuation.
    function escapeText(text) {
        return text.replace(/[&*<[\x60]/g, c=>"&#"+c.charCodeAt(0)+";");
    }

    function equivalent(a,b) {
        return a && b && canonical(a.version)===canonical(b.version)
            && a.date===b.date && a.headline===b.headline && !!a.yanked===!!b.yanked
            && JSON.stringify(a.lines)===JSON.stringify(b.lines)
            && JSON.stringify(a.changes)===JSON.stringify(b.changes);
    }

    function releaseHeading(row) {
        if (!/^[^\s\[\]]+$/.test(row.version)) throw Error("Cannot represent version "+row.version+" in a heading");
        const lines=["## ["+row.version+"]"+(row.date ? " - "+row.date : "")+(row.yanked ? " [YANKED]" : "")];
        if (row.headline) lines.push("headline: "+escapeText(row.headline));
        return lines.join("\n");
    }

    function formatRelease(row) {
        const lines=[releaseHeading(row)];
        if (row.changes) {
            let previous;
            for (const change of row.changes) {
                const kind=change.type;
                if (!kinds.includes(kind)) throw Error("Unknown category "+kind);
                if (kind!==previous) lines.push("", "### "+kind[0].toUpperCase()+kind.slice(1),"");
                lines.push("- "+escapeText(change.text));
                previous=kind;
            }
        } else {
            lines.push("", ...row.lines.map(line=>"- "+escapeText(line)));
        }
        return lines.join("\n");
    }

    function toMarkdown(rows, original="", migration=false) {
        const retained=new Map(), links=[];
        const entries=rows.map(row=>{
            if (!row.markdown) return row;
            // Keep a provider's Markdown body when it represents a single
            // valid release. Other WoW styles have a rendered text fallback.
            const raw=releaseHeading(row)+"\n\n"+row.markdown.trim();
            try {
                const {rows,document}=indexDocument(raw);
                if (rows.length===1 && document.headings.length===1) {
                    retained.set(canonical(row.version),raw);
                    return {...rows[0],id:row.id};
                }
            } catch { /* The in-game renderer supports additional syntax. */ }
            return row;
        }).sort((a,b)=>b.id-a.id);
        const header=["# Changelog", "Based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)."];
        if (migration) header.push("<!-- Migrated releases use their published snapshots. Add new versions above them. -->");
        header.push("## [Unreleased]");
        if (original) {
            const {rows:prior,document}=indexDocument(original);
            const byVersion=new Map(entries.map(r=>[canonical(r.version),r]));
            if (prior.length===entries.length && prior.every(r=>equivalent(r,byVersion.get(r.version))))
                return original;
            const source=original.split(/\r\n?|\n/);
            const published=new Map(prior.map(row=>[row.line,row]));
            const ref=line=>document.omit.has(line) && /^\[[^\]]+\]:\s/.test(source[line-1].trim());
            const part=(start,end)=>source.slice(start-1,end-1).filter((_,j)=>!ref(start+j)).join("\n").trim();
            header.length=0;
            header.push(part(1,document.headings[0]) || "# Changelog");
            for (const [index,start] of document.headings.entries()) {
                const end=document.headings[index+1] || source.length+1;
                const old=published.get(start);
                if (!old) header.push(part(start,end));
                else if (equivalent(old,byVersion.get(old.version))) retained.set(old.version,part(start,end));
            }
            if (header.length===1) header.push("## [Unreleased]");
            if (document.links.size) links.push([...document.links.values()].join("\n"));
        }
        const body=entries.map(r=>retained.get(canonical(r.version)) || formatRelease(r));
        const text=[...header,...body,...links].join("\n\n")+"\n";
        const check=parse(text,{numeric:false});
        if (check.length!==entries.length || !check.every((row,i)=>equivalent(row, entries[i])))
            throw Error("Cannot round-trip this version or text as a changelog. Keep your project JSON.");
        return text;
    }

    // Use the parser's real boundaries so code samples and hidden drafts cannot
    // change the selection. Preserve Markdown in the public GitHub description.
    function releaseNotes(source, options) {
        const {document, rows}=indexDocument(source, options);
        const target=canonical(options.target);
        const row=rows.find(r=>r.version===target);
        if (!row) throw Error("Release "+target+" not found");
        checkTarget(row);
        const lines=source.split(/\r\n?|\n/);
        const end=document.headings.find(i=>i>row.line) || lines.length+1;
        const body=[];
        for (let i=row.line+1;i<end;i++) {
            if (document.omit.has(i)) continue;
            const line=lines[i-1];
            body.push(document.titles.has(i) ? "**"+line.replace(/^\s*headline:\s*/i,"").trim()+"**\n" : line);
        }
        let notes=body.join("\n").trim();
        if (!notes) throw Error("Empty release notes for "+target);
        const refs=new Set(Array.from(notes.matchAll(/\[([^\]\n]+)\]/g),m=>m[1].toLowerCase()));
        const definitions=[...refs].filter(key=>document.links.has(key)).map(key=>document.links.get(key));
        if (definitions.length) notes+="\n\n"+definitions.join("\n");
        return notes+"\n";
    }

    function checkTarget(row) {
        if (row?.yanked) throw Error("Line "+row.line+" · "+row.version+" is [YANKED]. Choose a published, available version.");
    }

    function select(rows, target) {
        const version=target && canonical(target);
        const selected=version && rows.find(row=>row.version===version);
        if (version && !selected) throw Error("Release "+version+" not found");
        const sorted=rows.filter(r=>!selected || r.id<=selected.id).sort((a,b)=>a.id-b.id);
        checkTarget(sorted.at(-1));
        return sorted;
    }
    return {kinds,parse,releaseNotes,toMarkdown,numericId,canonical,select,checkTarget};
})();

if (typeof module!=="undefined") {
    module.exports=GazetteChangelog;
    if (require.main===module) {
        try {
            const requests=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
            const result=requests.map(({source,...opts})=>{
                if (opts.exportRows) return GazetteChangelog.toMarkdown(opts.exportRows,"",opts.migration);
                if (opts.notes) return GazetteChangelog.releaseNotes(source,opts);
                const warnings=opts.check && opts.check!=="off" ? [] : null;
                const rows=GazetteChangelog.parse(source,{...opts,warnings,strict:opts.check==="strict"});
                if (warnings?.length) process.stderr.write(warnings.slice(0,30).join("\n")+"\n");
                if (opts.lint) return [];
                if (!rows.length) throw Error(opts.file+":1 · no published releases found");
                if (opts.target && !rows.some(row=>row.version===opts.target))
                    throw Error(opts.file+":1 · Release "+opts.target+" not found");
                if (!opts.numeric) GazetteChangelog.checkTarget(opts.target ? rows.find(r=>r.version===opts.target) : rows[0]);
                return opts.numeric ? GazetteChangelog.select(rows,opts.target) : rows;
            });
            process.stdout.write(JSON.stringify(result));
        } catch (e) {
            process.stderr.write(e.message+"\n");
            process.exitCode=1;
        }
    }
}
