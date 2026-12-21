"use strict";
(() => {
    // Display only the project's own artwork. Collapse missing images.
    for (const image of document.querySelectorAll(".identity img")) {
        image.addEventListener("error", () => { image.hidden = true; });
        if (image.complete && !image.naturalWidth) image.hidden = true;
    }
    const byId = id => document.getElementById(id);
    const query = byId("query"), client = byId("client"), category = byId("category"), state = byId("state");
    const dialog = byId("integration"), results = document.querySelector(".results");
    const normalize = value => value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
    const cards = Array.from(document.querySelectorAll(".cards article"), node => {
        const status = node.querySelector(".status span");
        const versions = JSON.parse(node.dataset.clients);
        const keywords = normalize([node.id, node.dataset.folder, node.dataset.slug, node.dataset.category,
            node.querySelector("h2").title, node.querySelector(".description").title,
            node.querySelector(".meta").textContent, ...Object.values(versions)].join(" "));
        return {node, versions, status, originalStatus: status.textContent, keywords};
    });
    // The static document is already ranked by downloads. Reorder the same elements so
    // keyboard navigation follows the visible order and filters and badge links stay intact.
    const listing = document.querySelector(".cards");
    const sortButtons = document.querySelectorAll("[data-sort]");
    const downloads = cards.map(card => card.node);
    const names = new Intl.Collator("en", {sensitivity: "base", numeric: true});
    const alphabetical = [...downloads].sort((a, b) =>
        names.compare(a.querySelector("h2").title, b.querySelector("h2").title));
    for (const button of sortButtons) {
        button.onclick = () => {
            if (button.getAttribute("aria-pressed") === "true") return;
            listing.append(...(button.dataset.sort === "name" ? alphabetical : downloads));
            for (const option of sortButtons) option.setAttribute("aria-pressed", option === button);
        };
    }

    function filter() {
        const words = normalize(query.value.trim()).split(/\s+/);
        let count = 0;
        for (const {node, versions, status, originalStatus, keywords} of cards) {
            const version = versions[client.value];
            node.hidden = Boolean((client.value && !version) ||
                (category.value && node.dataset.category !== category.value) ||
                (state.value && node.dataset.status !== state.value) ||
                !words.every(word => keywords.includes(word)));
            if (node.hidden) continue;
            count++;
            const label = version && node.dataset.status === "verified" ? "Verified since " + version : originalStatus;
            if (status.textContent !== label) status.textContent = label;
        }
        const filtered = query.value.trim() || client.value || category.value || state.value !== "verified";
        results.hidden = !filtered;
        byId("count").textContent = filtered ? count + (count === 1 ? " result" : " results") : "";
        byId("empty").hidden = count !== 0;
        if (!count) byId("empty").querySelector("h2").textContent = state.value === "verified"
            ? "No verified integrations match these filters yet" : "No matching addons";
    }
    function reset(status = "verified") {
        query.value = client.value = category.value = "";
        state.value = status;
        changeFilters();
    }
    function followAnchor() {
        const match = cards.find(({node}) => "#" + node.id === location.hash);
        if (!match) return;
        if (dialog.open) dialog.close();
        if (match.node.hidden) reset(match.node.dataset.status);
        match.node.focus({preventScroll: true});
        match.node.scrollIntoView({block: "center"});
    }
    function changeFilters() {
        filter();
        // Following the same badge again must trigger hashchange, even after filtering its card out.
        if (document.querySelector("article:target[hidden]")) {
            history.replaceState(history.state, "", location.pathname + location.search);
        }
    }
    for (const control of [query, client, category, state]) control.addEventListener("input", changeFilters);
    byId("reset").onclick = () => { reset(); query.focus(); };
    document.querySelector(".filters").hidden = false;
    filter();
    window.addEventListener("hashchange", followAnchor);
    followAnchor();

    // A single native dialog keeps the grid still. Without JS, details open inside the card.
    if (dialog.showModal) {
        for (const summary of document.querySelectorAll(".cards summary")) {
            summary.setAttribute("aria-haspopup", "dialog");
            summary.onclick = event => {
                event.preventDefault();
                const details = summary.parentElement;
                const body = details.querySelector(".detail-body");
                const title = body.querySelector("h3");
                title.id = "detail-title";
                dialog.append(body);
                dialog.onclose = () => {
                    title.removeAttribute("id");
                    body.querySelector('[role="status"]').replaceChildren();
                    details.append(body);
                    dialog.onclose = null;
                };
                dialog.showModal();
            };
        }
    }

    for (const button of document.querySelectorAll("[data-copy]")) {
        button.hidden = false;
        button.onclick = async () => {
            const status = button.closest(".detail-body").querySelector('[role="status"]');
            try {
                await navigator.clipboard.writeText(button.dataset.copy);
                status.textContent = "Copied.";
            } catch {
                const text = document.createElement("code");
                text.textContent = button.dataset.copy;
                status.replaceChildren("Select and copy ", text);
                window.getSelection().selectAllChildren(text);
            }
        };
    }
})();
