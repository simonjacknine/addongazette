"use strict";
(() => {
    const g = GazetteGenerator;
    const el = id => document.getElementById(id);
    const input = key => document.querySelector('[name="' + key + '"]');
    let project = {
        profile:{title:"Quest Atlas",author:"Northwind",category:"quests",locale:"enUS"},
        releases:[{id:"1",version:"1.0.0",headline:"Find your way through the Barrens",
            added:"Track nearby quests on your map.", changed:"Filter quests by zone and level.",
            fixed:"Map pins now stay in place after a reload."}]
    };
    let active = 0, dirty = false;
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
        el("add").disabled = releases.length >= 256;
        el("remove").disabled = releases.length === 1;
        el("previewTitle").textContent = profile.title || "Your addon";
        el("previewVersion").textContent = "Version " + (r.version || "—")+(r.yanked ? " [YANKED]" : "");
        el("previewDate").textContent = r.date || "";
        el("byline").textContent = [profile.author,profile.locale].filter(Boolean).join("  ·  ");
        el("previewHeadline").textContent = r.headline || "";
        el("changes").replaceChildren();
        for (const {kind,text} of g.items(r).slice(0,192)) {
            const p = document.createElement("p");
            const b = document.createElement("b");
            p.className = kind;
            b.textContent = kind==="lines" ? "Note" : kind[0].toUpperCase()+kind.slice(1);
            p.append(b, text);
            el("changes").append(p);
        }
        const {errors,lua} = g.build(project,GAZETTE_ADAPTER);
        const invalid = errors.length > 0;
        el("status").classList.toggle("invalid", invalid);
        el("status").textContent = invalid ? errors[0] :
            "✓  Ready to export  ·  " + releases.length + (releases.length===1 ? " release" : " releases") +
            "  ·  Installed ID " + Math.max(...releases.map(row => Number(row.id)));
        el("code").textContent = lua || errors.slice(0,12).join("\n");
        el("exportLog").disabled = el("copy").disabled = el("download").disabled = invalid;
    }
    function edit(index) {
        active = index;
        for (const key of g.profileKeys) input(key).value = project.profile[key] || (key==="category" ? "other" : "");
        for (const key of g.releaseKeys) input(key).value = project.releases[active][key] || "";
        el("yanked").checked = Boolean(project.releases[active].yanked);
        input("id").readOnly = project.idStrategy==="numeric";
        el("idHint").textContent = input("id").readOnly
            ? "Automatic ID from X.Y.Z. Use a higher version for each new release."
            : "The highest ID is installed. Always give new updates a higher ID.";
        el("plain").open = Boolean(project.releases[active].lines);
        render();
    }
    function selectPanel(panel) {
        for (const button of document.querySelectorAll("[data-panel]")) {
            const selected = panel === button.dataset.panel;
            button.setAttribute("aria-pressed",selected);
            el(button.dataset.panel).hidden = !selected;
        }
    }
    const showLua = toggle => {
        el("showLua").setAttribute("aria-pressed",toggle);
        el("showNotes").setAttribute("aria-pressed",!toggle);
        el("paper").hidden = toggle;
        el("code").hidden = !toggle;
    };
    for (const button of document.querySelectorAll("[data-panel]")) {
        button.onclick = () => selectPanel(button.dataset.panel);
    }
    for (const key of [...g.releaseKeys,...g.profileKeys]) {
        input(key).oninput = event => {
            const row = g.profileKeys.includes(key) ? project.profile : project.releases[active];
            row[key] = event.target.value;
            if (key==="version" && project.idStrategy==="numeric") {
                row.id = input("id").value = g.autoId(row.version);
            }
            notice("");
            dirty = true;
            render();
        };
    }
    el("yanked").onchange = e => {
        if (e.target.checked) project.releases[active].yanked="true";
        else delete project.releases[active].yanked;
        dirty = true;
        render();
    };
    el("back").onclick = () => selectPanel("notes");
    el("showNotes").onclick = () => showLua(false);
    el("showLua").onclick = () => showLua(true);
    el("history").onchange = e => edit(Number(e.target.value));
    el("add").onclick = () => {
        const highest = Math.max(0,...project.releases.map(r => Number(r.id)||0));
        project.releases.push({id:project.idStrategy==="numeric" ? "" : String(highest+1)});
        dirty = true;
        edit(project.releases.length-1);
        input("version").focus();
    };
    el("remove").onclick = () => {
        if (!confirm("Remove this release from the project? Keep previously published releases for new installs.")) return;
        project.releases.splice(active,1);
        dirty = true;
        edit(Math.max(active-1,0));
    };

    function replace(data) {
        if (dirty && !confirm("Discard unsaved project changes?")) return;
        project = data;
        dirty = false;
        notice("");
        selectPanel("notes");
        showLua(false);
        edit(project.releases.length-1);
        return true;
    }
    el("fresh").onclick = () => replace({profile:{},releases:[{id:"1"}]});
    el("open").onclick = () => el("upload").click();
    el("upload").onchange = async event => {
        const file = event.target.files[0];
        if (!file) return;
        event.target.value = "";
        try {
            if (file.size > 16*1024*1024) throw Error();
            replace(g.openProject(await file.text()));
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
    el("toc").onclick = () => copy(document.querySelector(".line code"));
    function feedback(id,message) {
        el(id).textContent=message;
        el(id).hidden=!message;
    }
    for (const button of document.querySelectorAll("dialog .close")) {
        button.onclick=()=>button.closest("dialog").close();
    }
    el("importOpen").onclick=()=>{
        feedback("importError","");
        el("importLocale").value=project.profile.locale || "enUS";
        el("importDialog").showModal();
    };
    function clearFormat() {
        feedback("formatReport","");
        feedback("importError","");
    }
    el("markdown").oninput=clearFormat;
    el("checkFormat").onclick=()=>{
        clearFormat();
        try {
            const source=el("markdown").value;
            if (new Blob([source]).size>8*1024*1024) throw Error("Choose a changelog up to 8 MiB.");
            const warnings=[];
            const rows=GazetteChangelog.parse(source,{warnings});
            feedback("formatReport", warnings.length ?
                warnings.slice(0,12).join("\n") + (warnings.length>12 ? "\nMore warnings in the CLI." : "") :
                "Format checked · "+rows.length+" published releases · No warnings.");
        } catch (error) {
            feedback("importError",error.message);
        }
    };
    el("template").onclick=()=>{
        if (el("markdown").value.trim() && !confirm("Replace the text in this dialog with the template?")) return;
        clearFormat();
        el("markdown").value=GAZETTE_TEMPLATE;
        el("importTag").value="";
        el("importLocale").value="enUS";
        feedback("importError","");
        el("markdown").focus();
    };
    el("saveTemplate").onclick=()=>download("CHANGELOG.md", GAZETTE_TEMPLATE);
    el("markdownFile").onchange=async event=>{
        const file=event.target.files[0];
        if (!file) return;
        clearFormat();
        el("importApply").disabled=true;
        el("markdown").value="";
        try {
            if (file.size>8*1024*1024) throw Error();
            el("markdown").value=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
            feedback("importError","");
        } catch {
            feedback("importError","Choose a UTF-8 changelog up to 8 MiB.");
        } finally {
            el("importApply").disabled=false;
        }
    };
    el("importApply").onclick=()=>{
        try {
            const result=g.fromChangelog(el("markdown").value,el("importTag").value,el("importLocale").value.trim());
            if (result.trimmed && !confirm("Skip the "+result.trimmed+" oldest releases to fit the API limits?")) return;
            if (!replace(result.project)) return;
            dirty=true;
            el("importDialog").close();
            const count=project.releases.length;
            notice("Imported "+count+(count===1 ? " release" : " releases")+". Check your addon profile before exporting.");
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
        const addon=el("workflowAddon").value.trim();
        const source=el("workflowSource").value;
        const locale=el("workflowLocale").value.trim();
        const changelog=el("workflowLog").value.trim();
        el("workflowCheckLabel").hidden=el("workflowPath").hidden=source!=="changelog";
        let yaml="";
        try {
            yaml=GazetteWorkflow.build({addon,source,locale,changelog,
                formatCheck:source==="changelog" ? el("workflowCheck").value : "off",projectId:el("workflowProject").value.trim(),
                tagSuffix:el("workflowSuffix").value.trim(),
                translations:mappings("workflowTranslations"),aliases:mappings("workflowAliases")});
            const trigger=source==="github" ? "Publish a GitHub release for vX.Y.Z."
                : source==="tag" ? "Push an annotated vX.Y.Z tag with your notes." : "Push a vX.Y.Z tag to prepare a verified ZIP and separate release notes.";
            el("workflowTip").textContent="List GazetteProvider.lua once in "+addon+"/"+addon+".toc. Set its version to @project-version@ or the final version. "+trigger;
            feedback("workflowStatus","");
        } catch (error) {
            el("workflowTip").textContent="";
            feedback("workflowStatus",error.message);
        }
        el("yaml").textContent=yaml;
        el("workflowSave").disabled=el("workflowCopy").disabled=!yaml;
    }
    el("workflowOpen").onclick=()=>{
        el("workflowLocale").value=project.profile.locale || "enUS";
        workflow();
        el("workflowDialog").showModal();
    };
    el("workflowDialog").oninput=workflow;
    el("workflowSave").onclick=()=>download("provider-generate.yml",el("yaml").textContent);
    el("workflowCopy").onclick=()=>copy(el("yaml"),msg=>feedback("workflowStatus",msg));
    edit(0);
})();
