"use strict";

const GazetteCheck = ({el,notice,copy,download,useFolder}) => {
    let source, result, generation = 0;
    let context = {};
    const folder = () => el("testFolder").value.trim();
    const tasks = [...el("tasks").querySelectorAll("input")];
    const reset = () => tasks.forEach(task => task.checked = false);
    function version() {
        const first = result?.tocs[0].version;
        return first && result.tocs.every(t => t.version === first) ? first : "";
    }

    // A numeric Markdown release may be packaged with the leading v of a BigWigs tag.
    // Normalize only for matching the suggested search phrase. WoW needs the exact TOC version.
    const normalized = value => value.replace(/^v(?=\d)/, "");
    function command() {
        const name = folder(), valid = GazetteInspect.validFolder(name);
        const mismatch = result && name !== result.folder;
        el("cmd").textContent = "/gazette check " + (valid ? name : "<folder>");
        el("copyCmd").disabled = !valid;
        el("otherFolder").textContent = !valid ? "Enter the installed folder name, e.g. QuestAtlas." :
            mismatch ? "This package check covers " + result.folder + " only." : "";
        el("otherFolder").hidden = !name || (valid && !mismatch);
        const same = name === context.folder || (!context.folder && valid);
        const packaged = mismatch ? "" : version();
        const expected = packaged || (same && !mismatch ? context.version : "");
        el("reported").textContent = expected && expected !== "@project-version@" ?
            "· " + expected : "· correct version";
        const matches = !packaged || !context.version || normalized(packaged) === normalized(context.version);
        const phrase = context.phrase?.trim();
        el("phrase").textContent = same && !mismatch && matches && phrase ?
            "“" + Array.from(phrase.split(/\s+/).slice(0,6).join(" ")).slice(0,42).join("") + "”" : "my release text";
    }
    function render() {
        command();
        const findings = el("findings");
        findings.replaceChildren();
        el("packageActions").hidden = true;
        if (!result) return;

        const line = (parent, tag, text, cls="") => {
            const item = document.createElement(tag);
            item.className = cls;
            item.textContent = text;
            parent.append(item);
        };
        const zip = result.kind === "zip";
        const warnings = [...result.warnings];
        const differs = context.folder && result.folder !== context.folder;
        const versionMismatch = !differs && context.version &&
            result.tocs.some(t => t.version && t.version !== "@project-version@" && t.version !== context.version);
        if (differs) warnings.push("Folder differs from " + context.folder + ".");
        const prefixOnly = versionMismatch && version() && normalized(version()) === normalized(context.version);
        if (versionMismatch && !prefixOnly) warnings.push("Version differs from " + context.version + ". Check the shipped TOC.");
        for (const t of result.tocs) {
            const block = document.createElement("article");
            line(block, "strong", t.name + " · " + (t.version || "Version missing"));
            const count = t.count === 1 ? "One entry" : t.count + " entries";
            const presence = !zip ? "File presence unknown" : t.found ? "Provider present" : "Provider missing";
            line(block, "p", count + " · " + presence, !t.warnings.length && t.found ? "okay" : "");
            for (const message of t.warnings) line(block, "p", message, "warn");
            findings.append(block);
        }
        if (prefixOnly) line(findings, "p", "BigWigs keeps the tag prefix. Confirm the exact TOC version in WoW.");
        for (const message of warnings) line(findings, "p", message, "warn");
        if (!prefixOnly && !warnings.length && result.tocs.every(t => !t.warnings.length)) {
            line(findings, "p", zip ? "Package layout matches. Confirm registration in WoW." :
                "Check the final ZIP for the Lua file.", "okay");
        }
        const complete = version() && version() !== "@project-version@";
        el("useMetaLabel").textContent = complete ? "Use folder & version" : "Use folder";
        el("useMeta").hidden = context.folder === result.folder && (!complete || context.version === version());
        el("tocSave").hidden = !result.tocs[0].append || versionMismatch;
        el("copyProviderLine").hidden = !result.tocs.some(t => t.missing);
        el("packageActions").hidden = !el("packageActions").querySelector("button:not([hidden])");
        findings.scrollTop = 0;
    }

    async function load(file, preferred = folder()) {
        if (!file) return;
        const token = ++generation;
        reset();
        result = null;
        source = file;
        el("inspectionStart").hidden = true;
        el("inspection").hidden = false;
        el("chooseFolder").hidden = el("checkProblem").hidden = true;
        el("packName").textContent = file.name;
        el("testFolder").value = context.folder || "";
        render();
        el("findings").textContent = "Reading package…";
        try {
            const data = await GazetteInspect.inspect(file, preferred);
            // A second drop may complete while the previous ZIP is inflating.
            if (token !== generation) return;
            if (data.choices) {
                const select = el("packageFolder");
                select.replaceChildren(new Option("Select an addon", ""),
                    ...data.choices.map(name => new Option(name,name)));
                select.firstChild.disabled = true;
                select.value = data.folder || "";
                el("chooseFolder").hidden = false;
            }
            if (data.folder) {
                result = data;
                el("testFolder").value = data.folder;
            } else {
                el("testFolder").value = "";
            }
        } catch (error) {
            if (token !== generation) return;
            el("checkProblem").textContent = error.message;
            el("checkProblem").hidden = false;
        }
        render();
    }

    el("inspectionStart").onclick = el("replacePackage").onclick = () => el("checkFile").click();
    el("checkFile").onchange = e => {
        load(e.target.files[0]);
        e.target.value = "";
    };
    el("packageFolder").onchange = e => load(source,e.target.value);
    el("testFolder").oninput = () => { reset(); command(); };
    el("copyCmd").onclick = () => copy(el("cmd"));
    el("copyProviderLine").onclick = () => copy(el("checkProviderLine"));
    el("useMeta").onclick = () => useFolder(result.folder, version() === "@project-version@" ? "" : version());
    el("tocSave").onclick = () => {
        const append = result?.tocs[0].append;
        if (!append || el("tocSave").hidden) return;
        // Reuse the original bytes, preserving any UTF-8 BOM and line endings.
        download(source.name, new Blob([source,append]));
        notice("Edited copy downloaded. Review the change before use.");
    };
    function enter(next = {}) {
        if (next.folder !== context.folder || next.version !== context.version || next.phrase !== context.phrase) {
            reset();
            if (!result) el("testFolder").value = next.folder || "";
        }
        context = {...next};
        render();
    }
    function clear() {
        // A newly opened project must not inherit the previous package or manual checks.
        generation++;
        source = result = null;
        context = {};
        reset();
        el("testFolder").value = "";
        el("inspectionStart").hidden = false;
        el("inspection").hidden = el("checkProblem").hidden = el("chooseFolder").hidden = true;
        el("packageFolder").replaceChildren();
        render();
    }
    return {enter,load,folder,clear};
};
