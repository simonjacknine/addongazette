"use strict";
(() => {
    // Reveal the category icon if the project's artwork fails to load.
    for (const image of document.querySelectorAll(".identity img")) {
        image.addEventListener("error", () => { image.hidden = true; });
        if (image.complete && !image.naturalWidth) image.hidden = true;
    }
    const byId = id => document.getElementById(id);
    const query = byId("query"), category = byId("category"), state = byId("state");
    const normalize = value => value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
    const cards = Array.from(document.querySelectorAll(".cards article"), node => ({
        node,
        keywords: normalize([node.id, node.dataset.folder, node.dataset.slug, node.dataset.category,
            node.querySelector("h2").title, node.querySelector(".description").title,
            node.querySelector(".meta").textContent].join(" "))
    }));
    function filter() {
        const words = normalize(query.value.trim()).split(/\s+/);
        let count = 0;
        for (const {node, keywords} of cards) {
            node.hidden = Boolean((category.value && node.dataset.category !== category.value) ||
                (state.value && node.dataset.status !== state.value) ||
                !words.every(word => keywords.includes(word)));
            if (!node.hidden) count++;
        }
        const filtered = query.value.trim() || category.value || state.value !== "verified";
        byId("count").textContent = filtered ? count + (count === 1 ? " result" : " results") : "";
        byId("empty").hidden = count !== 0;
    }
    function reset(status = "verified") {
        query.value = category.value = "";
        state.value = status;
        filter();
    }
    function followAnchor() {
        const match = cards.find(({node}) => "#" + node.id === location.hash);
        if (!match) return;
        reset(match.node.dataset.status);
        match.node.scrollIntoView({block: "center"});
    }
    for (const control of [query, category, state]) control.addEventListener("input", filter);
    byId("reset").onclick = () => { reset(); query.focus(); };
    document.querySelector(".filters").hidden = false;
    filter();
    window.addEventListener("hashchange", followAnchor);
    followAnchor();

    // A single native dialog keeps the grid still. Without JS, details open inside the card.
    const dialog = byId("integration");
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
