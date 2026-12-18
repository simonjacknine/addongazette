"use strict";
(() => {
    const g = GazetteGenerator;
    const el = id => document.getElementById(id);
    const input = key => document.querySelector('[name="' + key + '"]');
    const releaseFields = ["id","version","date","headline"];
    const blankProject = () => ({profile:{},releases:[{id:"1"}]});
    let project = blankProject();
    let active = 0, dirty = false, started = false, imported = false;

    // Routes change the visible tools only. Keep each draft alive until explicitly replaced.
    function navigate() {
        const hash = location.hash.slice(1);
        const route = hash==="bigwigs" ? "workflow" : ["write","import","workflow"].includes(hash) ? hash : "start";
        if (route==="workflow") {
            el("workflowPackager").value=hash==="bigwigs" ? "bigwigs" : "standalone";
            workflow();
        }
        for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== route;
        document.querySelector(".toolbar").hidden = route === "start";
        el("projectActions").hidden = route !== "write";
        el("resumeEditor").hidden = !started || route === "write";
        el("writeAction").textContent = started ? "Resume editing" : "Start fresh";
        el("writeHint").textContent = started
            ? "Continue your current project. Your notes and addon profile are still here."
            : "Enter a version and one change. Preview what players will see and download the Lua file.";
        notice("");
        if (hash) el(route).querySelector("h1").focus({preventScroll:true});
        window.scrollTo(0,0);
    }
    window.addEventListener("hashchange", navigate);

    function changed() {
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
        el("kindHint").textContent = plain
            ? "Keep plain text or choose a category such as Added or Fixed."
            : "Only add categories you need. Changing the category keeps your text.";
    }

    function notice(message) {
        el("notice").hidden = !message;
        el("notice").textContent = message;
    }
    function render() {
        const {profile, releases} = project;
        const r = releases[active];
        el("history").replaceChildren(...releases.map((row,i) =>
            new Option("#" + (row.id || "?") + "  ·  " + (row.version || "Draft")+(row.yanked ? " [YANKED]" : ""), i)));
        el("history").value = active;
        el("previewTitle").textContent = profile.title || "Your addon";
        el("previewVersion").textContent = "Version " + (r.version || "—")+(r.yanked ? " [YANKED]" : "");
        el("previewDate").textContent = r.date || "";
        el("byline").textContent = [profile.author,profile.locale].filter(Boolean).join("  ·  ");
        el("previewHeadline").textContent = r.headline || "";
        el("changes").replaceChildren();
        for (const {kind,text} of g.items(r).slice(0,192)) {
            const p = document.createElement("p");
            p.className = kind;
            if (kind !== "lines") {
                const b = document.createElement("b");
                b.textContent = typeLabel(kind);
                p.append(b);
            }
            p.append(text);
            el("changes").append(p);
        }
        const {errors,lua} = g.build(project,GAZETTE_ADAPTER);
        const invalid = errors.length > 0;
        const hasNotes = el("changes").childElementCount > 0;
        el("emptyPreview").hidden = hasNotes;
        el("history").parentElement.hidden = releases.length === 1;
        el("add").hidden = invalid && releases.length === 1;
        el("add").disabled = invalid || releases.length >= 256;

        let prompt = "";
        if (!r.version?.trim()) prompt = hasNotes ? "Enter a version to continue." : "Enter a version and one change to download Lua.";
        else if (!hasNotes) prompt = "Add at least one change to continue.";
        el("status").classList.toggle("invalid", invalid && !prompt);
        el("status").textContent = invalid ? prompt || errors[0] :
            "✓  Ready to export  ·  " + releases.length + (releases.length===1 ? " release" : " releases") +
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
        el("editorTitle").textContent = imported ? "Review imported notes" : "Write release notes";
        el("editorHint").textContent = imported
            ? "Check your imported releases, then download Lua. Studio assigns IDs from the version numbers."
            : "All you need is a version and one change. Studio assigns the release ID for you.";
        el("returnImport").hidden = !imported;
        const keys = [...new Set(g.items(row).map(item => item.kind))];
        showGroups(keys.length ? keys : ["lines"]);
        render();
    }
    const showLua = toggle => {
        el("showLua").setAttribute("aria-pressed",toggle);
        el("showNotes").setAttribute("aria-pressed",!toggle);
        el("paper").hidden = toggle;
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
        started = dirty = true;
        edit(project.releases.length-1);
        input("version").focus();
    };
    el("remove").onclick = () => {
        if (!confirm("Remove this release from the project? Keep previously published releases for new installs.")) return;
        project.releases.splice(active,1);
        started = dirty = true;
        edit(Math.max(active-1,0));
    };

    function replace(data, source) {
        if (dirty && !confirm("Discard unsaved project changes?")) return;
        project = data;
        started = source !== "fresh";
        imported = dirty = source === "import";
        el("profile").open = el("settings").open = false;
        showLua(false);
        edit(project.releases.length-1);
        if (location.hash === "#write") navigate();
        else location.hash = "write";
    }
    el("fresh").onclick = () => replace(blankProject(),"fresh");
    el("open").onclick = () => el("upload").click();
    el("upload").onchange = async event => {
        const file = event.target.files[0];
        if (!file) return;
        event.target.value = "";
        try {
            if (file.size > 16*1024*1024) throw Error();
            replace(g.openProject(await file.text()),"file");
        } catch {
            notice("Could not open this file. Choose a Gazette project JSON file up to 16 MiB.");
        }
    };
    function download(name,text) {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([text],{type:"application/octet-stream"}));
        a.download = name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href),30000);
    }
    el("save").onclick = () => {
        const data = JSON.stringify(project,null,2);
        if (new Blob([data]).size > 16*1024*1024) return notice("Reduce project size to 16 MiB before saving.");
        download("GazetteProject.json",data);
        dirty = false;
    };
    el("exportLog").onclick = ()=>{
        try {
            download("CHANGELOG.md",g.toChangelog(project));
            notice("Markdown saved. Keep your project JSON for IDs, profile and source history.");
        } catch (error) { notice(error.message); }
    };
    el("download").onclick = () => download("GazetteProvider.lua",el("code").textContent);
    async function copy(node,report=notice) {
        try {
            await navigator.clipboard.writeText(node.textContent);
            report("Copied to clipboard.");
        } catch {
            if (node === el("code")) showLua(true);
            if (node === el("yaml")) el("workflowDetails").open=true;
            window.getSelection().selectAllChildren(node);
            report("Text selected. Use your device’s Copy command.");
        }
    }
    el("copy").onclick = () => copy(el("code"));
    el("toc").onclick = () => copy(el("tocLine"));
    function feedback(id,message) {
        el(id).textContent=message;
        el(id).hidden=!message;
    }
    function clearFormat() {
        feedback("formatReport","");
        feedback("importError","");
    }
    el("importTag").oninput=el("importLocale").oninput=el("markdown").oninput=clearFormat;
    el("importStrict").onchange=clearFormat;
    el("checkFormat").onclick=()=>{
        clearFormat();
        try {
            const source=el("markdown").value;
            if (new Blob([source]).size>8*1024*1024) throw Error("Choose a changelog up to 8 MiB.");
            const warnings=[];
            const rows=GazetteChangelog.parse(source,{warnings});
            feedback("formatReport", warnings.length ?
                warnings.slice(0,12).join("\n") + (warnings.length>12 ? "\nMore warnings in the CLI." : "") :
                "Format checked · "+rows.length+(rows.length===1 ? " published release" : " published releases")+" · No warnings.");
        } catch (error) {
            feedback("importError",error.message);
        }
    };
    el("template").onclick=()=>{
        if (el("markdown").value.trim() && !confirm("Replace your Markdown with the template?")) return;
        clearFormat();
        el("markdownFile").value="";
        el("markdown").value=GAZETTE_TEMPLATE;
        el("importTag").value="";
        el("importLocale").value="enUS";
        el("markdown").focus();
        el("markdown").setSelectionRange(0,0);
        el("markdown").scrollTop=0;
    };
    el("saveTemplate").onclick=()=>download("CHANGELOG.md", GAZETTE_TEMPLATE);
    el("markdownFile").onchange=async event=>{
        const file=event.target.files[0];
        if (!file) return;
        clearFormat();
        el("importApply").disabled=true;
        try {
            if (file.size>8*1024*1024) throw Error();
            const text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
            if (el("markdown").value.trim() && !confirm("Replace your Markdown with this file?")) {
                event.target.value="";
                return;
            }
            el("markdown").value=text;
            el("markdown").scrollTop=0;
        } catch {
            event.target.value="";
            feedback("importError","Choose a UTF-8 changelog up to 8 MiB.");
        } finally {
            el("importApply").disabled=false;
        }
    };
    el("importApply").onclick=()=>{
        clearFormat();
        try {
            const result=g.fromChangelog(el("markdown").value,el("importTag").value,el("importLocale").value.trim(),
                {strict:el("importStrict").checked});
            if (result.trimmed && !confirm("Skip the "+result.trimmed+" oldest releases to fit the API limits?")) return;
            replace(result.project,"import");
        } catch (error) {
            feedback("importError",error.message);
        }
    };
    function workflow() {
        function mappings(id) {
            const result=Object.create(null);
            for (const line of el(id).value.split("\n")) {
                if (!line.trim()) continue;
                const match=line.trim().match(/^([a-z]{2}[A-Z]{2})=(.+)$/);
                if (!match || Object.hasOwn(result,match[1])) throw Error("Use one unique locale=value per line.");
                result[match[1]]=match[2];
            }
            return result;
        }
        const packager=el("workflowPackager").value;
        const bigwigs=packager==="bigwigs";
        for (const id of ["bigwigsLog","bigwigsProvider"]) el(id).hidden=el(id).disabled=!bigwigs;
        if (el("workflowSource").selectedOptions[0].disabled) el("workflowSource").value="changelog";
        const source=el("workflowSource").value;
        const checkedIn=source==="provider";
        const idStrategy=bigwigs && !checkedIn ? el("workflowIds").value : "numeric";
        const sequence=idStrategy==="sequence";
        el("bigwigsSettings").hidden=el("bigwigsGuide").hidden=!bigwigs;
        el("workflowLocaleLabel").textContent=checkedIn ? "Test locale" : "Content language";
        el("idSetting").hidden=el("workflowLanguages").hidden=checkedIn;
        const optionalDependency=el("workflowDependency").checked;
        el("workflowMetadata").textContent="plain-copy:\n  - GazetteProvider.lua"+
            (optionalDependency ? "\noptional-dependencies:\n  - addon-gazette" : "");
        el("sequenceSettings").hidden=el("sequenceWarning").hidden=!sequence;
        el("suffixSetting").hidden=el("suffixTitle").hidden=bigwigs;
        el("folderHint").textContent=bigwigs
            ? "Enter the installed addon folder. Match the package name in your .pkgmeta."
            : "Enter the folder name at the root of your repository. It must match your .toc filename.";
        const addon=el("workflowAddon").value.trim();
        const locale=el("workflowLocale").value.trim();
        const changelog=el(source==="bigwigs" ? "workflowCommitFile" : "workflowLog").value.trim();
        el("changelogSettings").hidden = source!=="changelog";
        el("commitSetting").hidden = source!=="bigwigs";
        el("sourceHint").textContent = checkedIn
            ? "Validate a trusted Lua file already in Git. Its existing release IDs and translations stay intact."
            : source === "changelog"
            ? "Bundle release history from " + (changelog || "your Markdown file") + "."
            : source === "bigwigs"
                ? "Review the commit titles that players will see. Use BigWigs automatic changelogs or supply a file below."
                : "Read one release per build. A changelog can supply earlier versions.";
        const suffix = bigwigs ? "" : el("workflowSuffix").value.trim();
        const channel=el("workflowChannel").value;
        const fixed=channel==="fixed";
        const actionRef=fixed ? el("workflowPin").value.trim() : channel;
        el("workflowPinSetting").hidden=!fixed;
        el("workflowChannelLabel").textContent=fixed ? "Fixed" : "@"+channel;
        el("workflowUpdateHint").textContent=fixed
            ? "Only a full commit SHA guarantees an immutable version. Check that the release supports your selected options."
            : channel==="v1" ? "Get compatible 1.x updates on the next build. Switch major versions manually."
            : "Get tested stable releases on your next build. Your addon version and release tags stay yours.";
        let yaml = "";
        try {
            if (fixed && !GazetteWorkflow.isFixedRef(actionRef)) throw Error("Enter a Gazette Action tag like v1.4.2 or a full commit SHA.");
            yaml = GazetteWorkflow.build({addon,source,locale,changelog,packager,idStrategy,actionRef,
                optionalDependency,initState:sequence && el("workflowInit").checked,
                formatCheck:source==="changelog" ? el("workflowCheck").value : "off",projectId:el("workflowProject").value.trim(),
                tagSuffix:suffix,translations:checkedIn ? {} : mappings("workflowTranslations"),
                aliases:checkedIn ? {} : mappings("workflowAliases")});
            feedback("workflowStatus","");
        } catch (error) {
            feedback("workflowStatus",addon ? error.message : "");
        }
        const folder = yaml ? addon : "MyAddon";
        const tag = sequence ? "release" : "vX.Y.Z" + (yaml ? suffix : "");
        el("workflowPath").textContent=".github/workflows/"+workflowFile();
        el("tocHint").textContent=bigwigs ? "each supported TOC, for example" : "your TOC";
        el("workflowToc").textContent = (bigwigs ? "" : folder + "/") + folder + ".toc";
        el("sequenceWarning").textContent="This workflow needs write access to store IDs and notes on gazette-state/"+folder+
            ". Only use trusted releases." + (source==="github" ? "" : " It runs on every tag without a slash.");
        el("workflowCommand").textContent = "/gazette check " + folder;
        el("workflowTip").textContent = checkedIn
            ? "Commit the provider with the exact packaged version, including any leading v. Push a release tag, such as v431.1."
            : source === "github"
            ? "Publish a GitHub release for " + (sequence ? "your tag" : tag) + ". Its description supplies the notes for that version."
            : source === "tag"
                ? "Push an annotated " + tag + " tag. Its message supplies the notes for that version."
                : source === "bigwigs"
                    ? (changelog ? "Include the BigWigs Markdown file in your tagged commit."
                        : "Push a " + tag + " tag. BigWigs prepares the commit changelog with -d -z before Gazette reads it.")
                    : "Update " + (yaml ? changelog : "your changelog") + " and push a " + tag + " tag. The workflow also prepares separate release notes.";
        el("yaml").textContent = yaml;
        el("workflowDetails").hidden = el("workflowSave").disabled = el("workflowCopy").disabled = !yaml;
    }
    function workflowFile() {
        return el("workflowPackager").value==="bigwigs" ? "provider-bigwigs.yml" : "provider-generate.yml";
    }
    el("workflowPackager").oninput = event => {
        // Keep shared links and reloads in sync without moving focus out of the form.
        history.replaceState(null,"",event.target.value==="bigwigs" ? "#bigwigs" : "#workflow");
    };
    el("workflow").oninput = workflow;
    el("workflowSave").onclick = () => download(workflowFile(),el("yaml").textContent);
    el("workflowCopy").onclick = () => copy(el("yaml"),msg => feedback("workflowStatus",msg));
    edit(0);
    workflow();
    navigate();
})();
