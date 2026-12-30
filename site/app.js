"use strict";
(() => {
    const g = GazetteGenerator;
    const el = id => document.getElementById(id);
    const input = key => document.querySelector('[name="' + key + '"]');
    const releaseFields = ["id","version","date","headline"];
    const blankProject = () => ({profile:{},releases:[{id:"1"}]});
    let project = blankProject();
    let active = 0, dirty = false, started = false, imported = false;

    let editorFolder = "", sample = false, route = "", timer;
    let markdownDraft, importIndex = 0, parseTimer, loading = 0;
    const all = selector => [...document.querySelectorAll(selector)];
    function feedback(id,message) {
        el(id).textContent = message;
        el(id).hidden = !message;
    }
    function notice(message) {
        clearTimeout(timer);
        el("notice").textContent = message;
        timer = setTimeout(() => el("notice").textContent = "", 4400);
    }
    function closePopups() {
        for (const dlg of all("dialog[open]")) dlg.close();
    }
    function popup(id) {
        closePopups();
        el(id).showModal();
        el(id).scrollTop = 0;
    }
    for (const dlg of all("dialog")) {
        // The manual copy dialog can sit above another dialog. Keep its caller open.
        const dismiss = () => dlg.close();
        const close = document.createElement("button");
        close.className = "close";
        close.setAttribute("aria-label","Close");
        close.innerHTML = '<svg aria-hidden="true"><use href="#cross"/></svg>';
        close.onclick = dismiss;
        dlg.append(close);
        dlg.setAttribute("aria-label",dlg.querySelector("h2").textContent);
        dlg.addEventListener("click", event => {
            const r = dlg.getBoundingClientRect();
            if (event.target === dlg && (event.clientX < r.left || event.clientX > r.right ||
                event.clientY < r.top || event.clientY > r.bottom)) dismiss();
        });
        for (const a of dlg.querySelectorAll('a[href^="#"]')) a.onclick = dismiss;
    }
    for (const link of all('a[href^="https://"]')) {
        link.target = "_blank";
        link.rel = "noopener";
    }
    for (const trigger of all("[data-dialog]")) trigger.onclick = () => popup(trigger.dataset.dialog);
    el("prompt").textContent = GAZETTE_PROMPT;
    el("copyPrompt").hidden = !GAZETTE_PROMPT;
    el("copyPrompt").onclick = () => copy(el("prompt"), text => feedback("promptStatus",text));
    el("motion").hidden = matchMedia("(prefers-reduced-motion: reduce)").matches;
    el("motion").onclick = () => {
        const reduced = document.documentElement.classList.toggle("reduce");
        el("motion").textContent = reduced ? "Enable motion" : "Reduce motion";
        if (reduced) GazetteScene.finish();
    };
    async function copy(node,report=notice) {
        try {
            await navigator.clipboard.writeText(node.textContent);
            report("Copied to clipboard.");
        } catch {
            el("clipboard").value = node.textContent;
            el("selection").showModal();
            el("clipboard").select();
        }
    }

    const automation = GazetteAutomation({el,download,copy,feedback});
    const inspector = GazetteCheck({el,notice,copy,download,useFolder});
    el("workflowAddon").addEventListener("input", inspector.clear);
    const publish = GazettePublish({el});
    function go(name) {
        if (location.hash === "#" + name) navigate();
        else location.hash = name;
    }
    function useFolder(folder, version) {
        if (started && !sample && project.releases[active].version &&
            (editorFolder && editorFolder !== folder || version && project.releases[active].version !== version)) {
            if (dirty && !confirm("Use this package for a new project? Unsaved editor changes will be lost.")) return;
            dirty = false;
            started = false;
        }
        if (!started || sample) {
            project = blankProject();
            active = 0;
            sample = imported = false;
        }
        editorFolder = el("workflowAddon").value = folder;
        if (version) {
            project.releases[active].version = version;
            if (project.idStrategy === "numeric") project.releases[active].id = g.autoId(version);
        }
        started = dirty = true;
        showLua(false);
        edit(active);
        go("write");
    }
    function inspectContext() {
        const folder = el("workflowAddon").value.trim() || editorFolder;
        const row = project.releases.reduce((a,b) => +b.id > +a.id ? b : a);
        if (!started || editorFolder && editorFolder !== folder) return {folder};
        return {folder,version:row.version || "",phrase:g.items(row)[0]?.text || ""};
    }
    // Only switch views. Keep each project's draft, imports and workflow fields in memory.
    function navigate() {
        closePopups();
        clearTimeout(parseTimer);
        const key = location.hash.slice(1);
        route = key === "bigwigs" || key === "existing" ? "workflow" :
            ["write","import","workflow","check","publish"].includes(key) ? key : "start";
        document.body.dataset.chapter = route;
        for (const view of all(".view")) view.hidden = view.id !== route;
        const step = route === "import" ? "write" : route;
        for (const a of all("#trail a")) {
            if (a.hash === "#" + step || (step === "workflow" && a.id === "buildStep")) a.setAttribute("aria-current","step");
            else a.removeAttribute("aria-current");
        }
        el("writeAction").textContent = started ? "Resume editing" : "Write notes";
        if (route === "workflow") automation.enter(key);
        if (route === "check") inspector.enter(inspectContext());
        if (route === "publish") {
            const current = inspectContext().folder;
            const folder = inspector.folder() || current;
            const same = current === folder && (!editorFolder || !folder || editorFolder === folder);
            publish.enter(folder, same ? project.profile.title : "");
        }
        if (route === "write" || route === "import") {
            el(route).querySelector(".reader").append(el("proofView"));
            el("toggle").hidden = route === "import";
            showLua(false);
            if (route === "write") render();
            else parseImport();
        }
        if (key) el(route).querySelector("h1").focus({preventScroll:true});
        el("workspace").scrollTop = 0;
        if (route !== "start" && GazetteScene.moving()) {
            const [copy, visual] = el(route).children;
            const options = {duration:350,easing:"cubic-bezier(.2,.7,.21,1)"};
            copy.animate?.([{opacity:0,translate:"0 10px"},{opacity:1,translate:"0 0"}],options);
            visual?.animate?.([{opacity:0,translate:"12px 0"},{opacity:1,translate:"0 0"}],options);
        }
    }
    window.addEventListener("hashchange", navigate);
    for (const button of all("[data-automate]")) button.addEventListener("click", () => {
        const locale = route === "import" ? el("importLocale").value : project.profile.locale;
        if (locale && el("workflowLocale").value === "enUS") el("workflowLocale").value = locale;
        const origin = route === "import" ? markdownDraft : started;
        if (origin) {
            el("returnDraft").dataset.origin = route;
            el("returnDraft").href = "#" + route;
            const name = el("filename").textContent;
            if (route === "import" && el("workflowLog").value === "CHANGELOG.md" && /^[\w-][\w.-]*\.md$/i.test(name))
                el("workflowLog").value = name;
        }
        if (editorFolder && !el("workflowAddon").value) el("workflowAddon").value = editorFolder;
    });

    // The preview and the editor use the same normalized entries, even for repeated headings.
    function focusLine(field, index) {
        const lines = field.value.split("\n");
        const start = index ? lines.slice(0,index).join("\n").length + 1 : 0;
        const line = lines[index] || "";
        const offset = field.id === "markdown" ? (line.match(/^\s*(?:[-*+]|\d+\.)\s+/)?.[0].length || 0) : 0;
        field.focus();
        field.setSelectionRange(start+offset,start+line.length);
        field.scrollTop = Math.max(0, (index-1)*parseFloat(getComputedStyle(field).lineHeight));
    }
    function proof(data,index) {
        const count = data?.releases.length || 0;
        const row = data?.releases[index] || {};
        const profile = data?.profile || {};
        const importing = route === "import";
        el("printTitle").textContent = profile.title || (!importing && editorFolder) || "Your addon";
        el("printDate").textContent = row.date || "";
        el("printLead").textContent = row.headline || (row.version ? "Version " + row.version : "Release notes");
        el("byline").textContent = [profile.author,profile.locale].filter(Boolean).join(" · ");
        el("folioCount").textContent = row.version ? row.version+(row.yanked?" · Withdrawn":"")+" / ID "+row.id : "Draft";
        el("older").disabled = index <= 0;
        el("newer").disabled = index >= count-1;
        const entries = g.items(row).slice(0,192);
        el("proofIndex").textContent = count > 1 ? "Release " + (index+1) + " of " + count :
            entries.length ? "Select a line to edit" : "Live preview";
        const body = el("printBody"), scroll = body.scrollTop;
        body.replaceChildren();
        const lines = new Map();
        let prior;
        entries.forEach(({kind,text},i) => {
            if (kind !== prior && kind !== "lines") {
                const label = document.createElement("div");
                label.className = "kind";
                label.textContent = kind;
                body.append(label);
            }
            prior = kind;
            const button = document.createElement("button");
            button.textContent = text;
            if (!lines.has(kind)) lines.set(kind,(row[kind] || "").split("\n").flatMap((t,n) => t.trim() ? [n] : []));
            const position = importing ? markdownDraft.locations.get(row.version)[i] - 1 : lines.get(kind).shift();
            button.onclick = () => {
                focusLine(importing ? el("markdown") : input(kind),position);
                for (const entry of body.querySelectorAll("button")) entry.classList.toggle("active",entry===button);
            };
            body.append(button);
        });
        if (!entries.length) for (let i=0;i<5;i++) {
            const line = document.createElement("div");
            line.className = "blankline";
            body.append(line);
        }
        body.scrollTop = scroll;
    }
    function turn(by) {
        if (route === "import") {
            importIndex += by;
            proof(markdownDraft.project,importIndex);
        } else edit(active+by);
        el("printBody").scrollTop = 0;
        if (GazetteScene.moving()) el("paper").animate?.([
            {transform:"perspective(900px) rotateY("+by*18+"deg)",opacity:.65},
            {transform:"perspective(900px) rotateY(0deg)",opacity:1}
        ], {duration:300,easing:"ease-out"});
    }
    el("older").onclick = () => turn(-1);
    el("newer").onclick = () => turn(1);

    function changed() {
        sample = false;
        started = dirty = true;
        notice("");
        render();
    }

    const noteTypes = ["lines", ...g.kinds];
    const typeLabel = key => key === "lines" ? "Plain text" : key[0].toUpperCase()+key.slice(1);

    // Rebuild controls only when the chosen categories change, never while typing.
    function showGroups(keys) {
        const row = project.releases[active];
        const available = g.kinds.filter(key => !keys.includes(key));
        el("groups").replaceChildren();
        for (const [index,key] of keys.entries()) {
            const group = el("noteGroup").content.firstElementChild.cloneNode(true);
            const select = group.querySelector("select");
            const remove = group.querySelector("button");
            const text = group.querySelector("textarea");
            const choices = keys.length === 1 ? noteTypes : [key,...available];
            select.replaceChildren(...choices.map(k => new Option(typeLabel(k),k)));
            select.value = key;
            text.id = "note" + index;
            text.name = key;
            text.setAttribute("aria-label", typeLabel(key) + " notes");
            text.value = row[key] || "";
            text.oninput = () => {
                row[key] = text.value;
                changed();
            };
            select.onchange = () => {
                const next = select.value;
                row[next] = text.value;
                delete row[key];
                // Preserve repeated changelog sections when relabelling a group.
                if (row.order) row.order = row.order.split(" ").map(k => k === key ? next : k).join(" ");
                showGroups(keys.map(k => k === key ? next : k));
                changed();
                el(text.id).focus();
            };
            remove.hidden = keys.length === 1;
            remove.onclick = () => {
                if (text.value.trim() && !confirm("Remove these " + typeLabel(key) + " notes?")) return;
                delete row[key];
                showGroups(keys.filter(k => k !== key));
                changed();
                el("note" + Math.max(0,index-1)).focus();
            };
            el("groups").append(group);
        }
        const plain = keys.includes("lines");
        el("moreKinds").hidden = plain || !available.length;
        el("moreKinds").replaceChildren(new Option("＋ Add category",""),
            ...available.map(key => new Option(typeLabel(key),key)));
        el("moreKinds").firstChild.disabled = true;
        el("moreKinds").onchange = e => {
            showGroups([...keys,e.target.value]);
            el("note" + keys.length).focus();
        };
    }
    function render() {
        const {releases} = project;
        const r = releases[active];
        el("history").replaceChildren(...releases.map((row,i) =>
            new Option("#" + (row.id || "?") + "  ·  " + (row.version || "Draft")+(row.yanked ? " [YANKED]" : ""), i)));
        el("history").value = active;
        if (route === "write") proof(project, active);
        el("sampleLabel").hidden = !sample;
        const {errors,lua} = g.build(project,GAZETTE_ADAPTER);
        const invalid = errors.length > 0;
        const hasNotes = g.items(r).length > 0;
        el("history").parentElement.hidden = releases.length === 1;
        el("add").hidden = invalid && releases.length === 1;
        el("add").disabled = invalid || releases.length >= 256;

        let prompt = "";
        if (!r.version?.trim()) prompt = hasNotes ? "Enter a version to continue." : "One change per line. Add a version to export.";
        else if (!hasNotes) prompt = "Add at least one change to continue.";
        el("status").classList.toggle("invalid", invalid && !prompt);
        el("status").textContent = invalid ? prompt || errors[0] :
            "Ready  ·  " + releases.length + (releases.length===1 ? " release" : " releases") +
            "  ·  Installed ID " + Math.max(...releases.map(row => Number(row.id)));
        el("code").textContent = lua || prompt || errors.slice(0,12).join("\n");
        el("exportLog").disabled = el("copy").disabled = el("download").disabled = invalid;
    }
    function edit(index) {
        active = index;
        const row = project.releases[active];
        for (const key of g.profileKeys) input(key).value = project.profile[key] || (key==="category" ? "other" : "");
        for (const key of releaseFields) input(key).value = row[key] || "";
        el("yanked").checked = Boolean(row.yanked);
        input("id").readOnly = project.idStrategy==="numeric";
        el("idHint").textContent = input("id").readOnly
            ? "Automatic ID from X.Y.Z. Use a higher version for each new release."
            : "The highest ID is installed. Always give new updates a higher ID.";
        el("returnImport").textContent = imported ? "Back to Markdown" : "Import changelog";
        const keys = [...new Set(g.items(row).map(item => item.kind))];
        showGroups(keys.length ? keys : ["lines"]);
        render();
    }
    const showLua = toggle => {
        el("showLua").setAttribute("aria-pressed",toggle);
        el("showNotes").setAttribute("aria-pressed",!toggle);
        el("proofStack").hidden = toggle;
        el("code").hidden = !toggle;
    };
    for (const key of [...releaseFields,...g.profileKeys]) {
        input(key).oninput = event => {
            const row = g.profileKeys.includes(key) ? project.profile : project.releases[active];
            row[key] = event.target.value;
            if (key==="version" && project.idStrategy==="numeric") {
                row.id = input("id").value = g.autoId(row.version);
            }
            changed();
        };
    }
    el("yanked").onchange = e => {
        if (e.target.checked) project.releases[active].yanked="true";
        else delete project.releases[active].yanked;
        changed();
    };
    el("showNotes").onclick = () => showLua(false);
    el("showLua").onclick = () => showLua(true);
    el("history").onchange = e => edit(Number(e.target.value));
    el("add").onclick = () => {
        const highest = Math.max(0,...project.releases.map(r => Number(r.id)||0));
        project.releases.push({id:project.idStrategy==="numeric" ? "" : String(highest+1)});
        sample = false;
        started = dirty = true;
        edit(project.releases.length-1);
        input("version").focus();
    };
    el("remove").onclick = () => {
        if (!confirm("Remove this release from the project? Keep previously published releases for new installs.")) return;
        project.releases.splice(active,1);
        sample = false;
        started = dirty = true;
        edit(Math.max(active-1,0));
    };

    function replace(data, source) {
        if (dirty && !confirm("Discard unsaved project changes?")) return;
        inspector.clear();
        publish.reset();
        delete el("returnDraft").dataset.origin;
        sample = source === "sample";
        project = data;
        el("draftWarning").hidden = el("projectWarning").hidden = sample || !project.source;
        editorFolder = sample ? "QuestAtlas" : "";
        el("workflowAddon").value = editorFolder;

        started = source !== "fresh";
        imported = source === "import";
        dirty = imported || source === "paste";
        el("profile").open = el("settings").open = false;
        showLua(false);
        edit(project.releases.length-1);
        go("write");
    }
    el("fresh").onclick = () => replace(blankProject(),"fresh");
    el("open").onclick = () => el("upload").click();
    function download(name,text) {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([text],{type:"application/octet-stream"}));
        a.download = name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href),30000);
    }
    el("save").onclick = el("keepProject").onclick = () => {
        const data = JSON.stringify(project,null,2);
        if (new Blob([data]).size > 16*1024*1024) return notice("Reduce project size to 16 MiB before saving.");
        download("GazetteProject.json",data);
        dirty = false;
        feedback("installStatus", "Project downloaded.");
    };
    el("exportLog").onclick = ()=>{
        try {
            download("CHANGELOG.md",g.toChangelog(project));
            notice("Markdown saved. Keep your project JSON for IDs, profile and source history.");
        } catch (error) { notice(error.message); }
    };
    el("download").onclick = () => {
        download("GazetteProvider.lua",el("code").textContent);
        feedback("installStatus","");
        popup("install");
    };
    el("copy").onclick = () => copy(el("code"));
    el("toc").onclick = () => copy(el("tocLine"),text => feedback("installStatus",text));

    function importProblem(message) {
        feedback("importError",message);
        const line = message.match(/^CHANGELOG\.md:(\d+)/)?.[1];
        el("goError").hidden = !line;
        if (line) {
            el("goError").textContent = "Go to line " + line;
            el("goError").onclick = () => focusLine(el("markdown"),Number(line)-1);
        }
    }
    function parseImport() {
        clearTimeout(parseTimer);
        feedback("formatReport","");
        importProblem("");
        const text = el("markdown").value;
        const previous = markdownDraft?.project.releases[importIndex]?.version;
        markdownDraft = null;
        if (text.trim()) {
            try {
                const locations = new Map();
                const result = g.fromChangelog(text,el("importTag").value,el("importLocale").value.trim(),{
                    strict:el("importStrict").checked,
                    onItem(version,line) {
                        if (!locations.has(version)) locations.set(version,[]);
                        locations.get(version).push(line);
                    }
                });
                markdownDraft = {...result,locations};
                const rows = result.project.releases;
                const current = rows.findIndex(row => row.version === previous);
                importIndex = current < 0 ? rows.length-1 : current;
            } catch (error) {
                importProblem(error.message);
            }
        }
        el("importApply").disabled = !markdownDraft;
        if (route === "import") proof(markdownDraft?.project,markdownDraft ? importIndex : 0);
    }
    function updateDraft() {
        clearTimeout(parseTimer);
        if (el("markdown").value.length <= 24000) return parseImport();
        el("importApply").disabled = true;
        parseTimer = setTimeout(parseImport,250);
    }
    el("importTag").oninput = el("importLocale").oninput = el("markdown").oninput = updateDraft;
    el("importStrict").onchange = parseImport;
    el("checkFormat").onclick = () => {
        parseImport();
        if (!markdownDraft) return;
        const warnings = [];
        const rows = GazetteChangelog.parse(el("markdown").value,{warnings});
        feedback("formatReport",warnings.length ?
            warnings.slice(0,12).join("\n") + (warnings.length>12 ? "\nMore warnings in the CLI." : "") :
            "Format checked · "+rows.length+(rows.length===1 ? " published release" : " published releases")+" · No warnings.");
    };
    function setMarkdown(text,name) {
        if (el("markdown").value.trim() && el("markdown").value !== text &&
            !confirm("Replace the open Markdown draft?")) return;
        markdownDraft = null;
        el("filename").textContent = name;
        el("markdown").value = text;
        el("markdown").scrollTop = 0;
        el("importTag").value = "";
        if (route === "import") parseImport();
        else go("import");
    }
    el("template").onclick = () => setMarkdown(GAZETTE_TEMPLATE,"CHANGELOG.md");
    el("saveTemplate").onclick = () => download("CHANGELOG.md", GAZETTE_TEMPLATE);
    el("browse").onclick = () => el("markdownFile").click();
    el("importApply").onclick = () => {
        if (!markdownDraft) return;
        const {project,trimmed} = markdownDraft;
        if (trimmed && !confirm("Skip the "+trimmed+" oldest releases to fit the API limits?")) return;
        replace(project,"import");
    };
    el("example").onclick = el("exampleText").onclick = () => {
        const {project} = g.fromChangelog("## 1.2.1\nheadline: A clearer quest map\n### Added\n- Filter quests by zone.\n### Fixed\n- Pinned quests stay visible after a reload.\n\n## 1.2.0\n- Saved quest filters.","","enUS");
        project.profile.title = "QuestAtlas";
        replace(project,"sample");
    };

    async function readFile(file) {
        if (!file) return;
        const token = ++loading;
        closePopups();
        if (/\.(zip|toc)$/i.test(file.name)) {
            const context = inspectContext();
            inspector.enter(context);
            if (route !== "check") go("check");
            return inspector.load(file,context.folder || inspector.folder());
        }
        const json = /\.json$/i.test(file.name);
        if (!json && !/\.(md|markdown|txt)$/i.test(file.name)) return notice("Choose a Markdown, JSON, TOC or ZIP file.");
        try {
            if (file.size > (json ? 16 : 8)*1024*1024) throw Error();
            const text = new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
            if (token !== loading) return;
            if (json) replace(g.openProject(text),"file");
            else setMarkdown(text,file.name);
        } catch {
            notice(json ? "Choose a valid Gazette project JSON up to 16 MiB." : "Choose a UTF-8 changelog up to 8 MiB.");
        }
    }
    for (const id of ["upload","markdownFile"]) el(id).onchange = e => {
        readFile(e.target.files[0]);
        e.target.value = "";
    };
    let depth = 0;
    window.addEventListener("dragenter",e => {
        if (!e.dataTransfer.types.includes("Files")) return;
        e.preventDefault();
        depth++;
        el("drop").hidden = false;
    });
    window.addEventListener("dragleave",() => {
        depth = Math.max(depth-1,0);
        if (!depth) el("drop").hidden = true;
    });
    window.addEventListener("dragover",e => {
        if (e.dataTransfer.types.includes("Files")) e.preventDefault();
    });
    window.addEventListener("drop",e => {
        e.preventDefault();
        depth = 0;
        el("drop").hidden = true;
        const files = e.dataTransfer.files;
        if (files.length > 1) return notice("Drop one file at a time.");
        readFile(files[0]);
    });
    window.addEventListener("paste",e => {
        if (route !== "start" || document.querySelector("dialog[open]")) return;
        const text = e.clipboardData?.getData("text/plain");
        if (!text) return;
        e.preventDefault();
        if (/^##\s+/m.test(text)) setMarkdown(text,"CHANGELOG.md");
        else replace({profile:{},releases:[{id:"1",lines:text}]},"paste");
    });
    edit(0);
    el("trail").hidden = false;
    navigate();
})();
