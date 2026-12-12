"use strict";
(() => {
    const g = GazetteGenerator;
    const el = id => document.getElementById(id);
    const input = key => document.querySelector('[name="' + key + '"]');
    let project = {
        profile:{title:"Quest Atlas",author:"Northwind",category:"quests",locale:"enUS"},
        releases:[{id:"1",version:"1.0.0",headline:"Find your way through the Barrens",
            new:"Track nearby quests on your map.", improved:"Filter quests by zone and level.",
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
            new Option("#" + (row.id || "?") + "  ·  " + (row.version || "Draft"), i)));
        el("history").value = active;
        el("add").disabled = releases.length >= 256;
        el("remove").disabled = releases.length === 1;
        el("previewTitle").textContent = profile.title || "Your addon";
        el("previewVersion").textContent = "Version " + (r.version || "—");
        el("previewDate").textContent = r.date || "";
        el("byline").textContent = [profile.author,profile.locale].filter(Boolean).join("  ·  ");
        el("previewHeadline").textContent = r.headline || "";
        el("changes").replaceChildren();
        for (const kind of g.kinds) {
            for (const text of g.lines(r[kind]).slice(0,192)) {
                const p = document.createElement("p");
                const b = document.createElement("b");
                p.className = kind;
                b.textContent = kind[0].toUpperCase()+kind.slice(1);
                p.append(b, text);
                el("changes").append(p);
            }
        }
        const {errors,lua} = g.build(project,GAZETTE_ADAPTER);
        const invalid = errors.length > 0;
        el("status").classList.toggle("invalid", invalid);
        el("status").textContent = invalid ? errors[0] :
            "✓  Ready to export  ·  " + releases.length + (releases.length===1 ? " release" : " releases") +
            "  ·  Installed ID " + Math.max(...releases.map(row => Number(row.id)));
        el("code").textContent = lua || errors.slice(0,12).join("\n");
        el("copy").disabled = el("download").disabled = invalid;
    }
    function edit(index) {
        active = index;
        for (const key of g.profileKeys) input(key).value = project.profile[key] || (key==="category" ? "other" : "");
        for (const key of g.releaseKeys) input(key).value = project.releases[active][key] || "";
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
            notice("");
            dirty = true;
            render();
        };
    }
    el("back").onclick = () => selectPanel("notes");
    el("showNotes").onclick = () => showLua(false);
    el("showLua").onclick = () => showLua(true);
    el("history").onchange = e => edit(Number(e.target.value));
    el("add").onclick = () => {
        const highest = Math.max(0,...project.releases.map(r => Number(r.id)||0));
        project.releases.push({id:String(highest+1)});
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
    }
    el("fresh").onclick = () => replace({profile:{},releases:[{id:"1"}]});
    el("open").onclick = () => el("upload").click();
    el("upload").onchange = async event => {
        const file = event.target.files[0];
        if (!file) return;
        event.target.value = "";
        try {
            if (file.size > 5*1024*1024) throw Error();
            replace(g.openProject(await file.text()));
        } catch {
            notice("Could not open this file. Choose a Gazette project JSON file up to 5 MiB.");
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
        if (new Blob([data]).size > 5*1024*1024) return notice("Reduce project size to 5 MiB before saving.");
        download("GazetteProject.json",data);
        dirty = false;
    };
    el("download").onclick = () => download("GazetteProvider.lua",el("code").textContent);
    async function copy(node) {
        try {
            await navigator.clipboard.writeText(node.textContent);
            notice("Copied to clipboard.");
        } catch {
            if (node === el("code")) showLua(true);
            window.getSelection().selectAllChildren(node);
            notice("Text selected. Use your device’s Copy command.");
        }
    }
    el("copy").onclick = () => copy(el("code"));
    el("toc").onclick = () => copy(document.querySelector(".line code"));
    edit(0);
})();
