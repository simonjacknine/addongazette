"use strict";

const GazettePublish = ({el}) => {
    const projects = GAZETTE_PROJECTS.filter(item => item.status === "verified");
    const directory = el("directoryLink").href;
    const reader = el("readerLink").href;
    const picture = el("picture");
    const badge = picture.src;
    // Keep previews embedded offline. Share the public PNGs even in a local copy of Studio.
    const pngBase = "https://raw.githubusercontent.com/simonjacknine/addongazette/main/site/badges/";
    const verifiedPng = pngBase + "provider-verified.png";
    const display = el("display");
    const project = el("project");
    let channel = "cf", art = "short";
    let lastFolder, lastTitle, lastId;
    const imageUrl = () => pngBase + (art === "long" ? "feature.png" : "read-in-wow.png");

    // Build clipboard HTML in an inert document so copying never fetches a remote image.
    function description() {
        const doc = document.implementation.createHTMLDocument();
        const paragraph = doc.createElement("p");
        const link = doc.createElement("a");
        link.href = reader;
        link.textContent = "Addon Gazette";
        paragraph.append(el("publishLead").textContent, link, ".");
        doc.body.append(paragraph);
        if (art !== "none") {
            const imageLink = link.cloneNode(false);
            const image = doc.createElement("img");
            image.src = imageUrl();
            image.alt = picture.alt;
            image.width = Number(picture.getAttribute("width"));
            imageLink.append(image);
            doc.body.append(imageLink);
        }
        return doc.body.innerHTML;
    }

    async function put(text, linked = false, status = "publishStatus") {
        el(status).textContent = "";
        try {
            if (linked && window.ClipboardItem && navigator.clipboard?.write) {
                await navigator.clipboard.write([new ClipboardItem({
                    "text/plain": new Blob([text], {type:"text/plain"}),
                    "text/html": new Blob([description()], {type:"text/html"})
                })]);
            } else {
                await navigator.clipboard.writeText(text);
            }
            el(status).textContent = "Copied to clipboard.";
        } catch {
            // Local files and private browsing can lack clipboard permissions.
            el("publishClipboard").value = text;
            el("publishCopy").showModal();
            el("publishClipboard").select();
        }
    }

    // Names come from a profile or the public name field. Keep Markdown
    // punctuation literal, just as textContent does for the HTML preview.
    const markdown = text => text.replaceAll("&", "&amp;").replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;").replace(/[\\*_[\]`~|]/g, "\\$&");

    function render() {
        const name = display.value.trim();
        const github = channel === "gh";
        const banner = art === "long";
        el("publishStatus").textContent = "";
        el("projectTitle").textContent = name || "Your addon";
        el("publishLead").textContent = "Read " + (name || "our") + " patch notes in WoW with ";
        el("platform").textContent = github ? "GitHub README" : "CurseForge";
        el("copyMessage").textContent = github ? "Copy Markdown" : "Copy for CurseForge";
        el("previewLink").hidden = el("copyImageUrl").hidden = art === "none";
        picture.width = banner ? 540 : 268;
        picture.src = banner ? picture.dataset.banner : badge;
        el("imageHint").textContent = art === "none"
            ? "The link opens Addon Gazette on CurseForge."
            : github ? "The Markdown links the PNG to CurseForge."
            : "Insert the PNG by URL and link it to CurseForge.";
    }

    for (const key of ["channel","art"]) {
        const buttons = document.querySelectorAll("#publish [data-" + key + "]");
        for (const button of buttons) {
            button.onclick = () => {
                if (key === "channel") channel = button.dataset.channel;
                else art = button.dataset.art;
                for (const sibling of buttons) sibling.setAttribute("aria-pressed", sibling === button);
                render();
            };
        }
    }
    el("copyReaderLink").onclick = () => put(reader);
    el("copyImageUrl").onclick = () => put(imageUrl());
    el("copyMessage").onclick = () => {
        if (channel === "cf") {
            const image = art === "none" ? "" : "\n" + imageUrl();
            return put(el("message").textContent + "\n" + reader + image, true);
        }
        let text = markdown(el("publishLead").textContent) + "[Addon Gazette](" + reader + ").";
        if (art !== "none") {
            text += "\n\n[![" + picture.alt + "](" + imageUrl() + ")](" + reader + ")";
        }
        return put(text);
    };

    for (const item of projects) project.add(new Option(item.name + " · " + item.projectId, item.projectId));
    function select(item) {
        project.value = item ? String(item.projectId) : "";
        el("verifiedStatus").textContent = "";
        el("record").hidden = !item;
        const listed = Boolean(item && display.value.trim() === item.name);
        el("openListing").hidden = listed;
        const verified = el("openVerified");
        verified.classList.toggle("textAction", listed);
        const row = listed ? el("publishActions") : el("publishOptions");
        if (verified.parentNode !== row) row.append(verified);
        el("proofLink").href = item ? directory + "#addon-" + item.projectId : directory;
        el("scope").textContent = "";
        if (!item) return;
        const checks = [{flavors:[item.flavor], version:item.version, checkedOn:item.checkedOn},
            ...(item.additionalChecks || [])];
        const rows = checks.map(check =>
            check.flavors.join(", ") + " · " + check.version + " · checked " + check.checkedOn);
        el("scope").textContent = item.name + "\n" + rows.join("\n");
    }
    const byId = id => projects.find(item => String(item.projectId) === id);
    project.onchange = () => select(byId(project.value));
    display.oninput = () => {
        select(null);
        render();
    };
    el("copyRecord").onclick = () => put(el("proofLink").href, false, "verifiedStatus");
    el("copyVerifiedImage").onclick = () => put(verifiedPng, false, "verifiedStatus");
    el("copyScope").onclick = () => put(el("scope").textContent, false, "verifiedStatus");
    el("copyVerified").onclick = () => {
        const image = "[![Addon Gazette · Provider verified](" + verifiedPng + ")]";
        const scope = markdown(el("scope").textContent).replace(/\n/g, "  \n");
        put(image + "(" + el("proofLink").href + ")\n\n" + scope, false, "verifiedStatus");
    };

    function enter(folder = "", title = "") {
        // Accept an inbound Directory link once. A later change of project
        // must never reuse the previous project's verification or public name.
        const id = new URLSearchParams(location.search).get("project");
        if (lastId !== id || lastFolder !== folder || lastTitle !== title) {
            const inbound = lastId !== id ? byId(id) : null;
            const match = inbound || projects.find(item => item.folder === folder &&
                (!title || title === item.name));
            display.value = inbound ? inbound.name : title || match?.name || folder;
            select(match);
            lastId = id;
            lastFolder = folder;
            lastTitle = title;
        }
        render();
    }
    // Distinct drafts can have identical titles or no title. A manual selection
    // must not cross that boundary, even when the Directory URL stays unchanged.
    function reset() {
        lastFolder = undefined;
        lastId = new URLSearchParams(location.search).get("project");
        select(null);
    }
    return {enter,reset};
};
