// Only an explicit "Remember" choice persists across visits. Do not treat
// a theme from the old automatic-saving switch as permission to save again.
(() => {
    const key = "addongazette.rememberedTheme";
    const root = document.documentElement;
    const valid = value => value === "dark" || value === "light";
    function read() {
        try {
            return localStorage.getItem(key);
        } catch {
            return null; // Storage can be blocked even in standalone HTML.
        }
    }
    let saved = read();
    if (valid(saved)) root.dataset.theme = saved;

    document.addEventListener("DOMContentLoaded", () => {
        const toggle = document.getElementById("themeSwitch");
        const remember = document.getElementById("rememberTheme");
        const status = document.getElementById("themeStatus");
        function sync() {
            const dark = root.dataset.theme === "dark";
            toggle.setAttribute("aria-checked", String(dark));
            toggle.title = dark ? "Switch to light mode" : "Switch to dark mode";
            remember.checked = valid(saved);
        }
        function persist(enabled) {
            try {
                localStorage.removeItem("addongazette.studio.theme");
                if (enabled) localStorage.setItem(key, root.dataset.theme);
                else localStorage.removeItem(key);
                saved = enabled ? root.dataset.theme : null;
                status.textContent = enabled ? "Theme saved on this device." : "Saved theme cleared.";
            } catch {
                status.textContent = "Could not change saved preferences. Check your browser settings.";
            }
            sync();
        }
        toggle.addEventListener("click", () => {
            root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
            // Only the checkbox can opt in, including after a browser history restore.
            saved = read();
            if (valid(saved)) persist(true);
            else sync();
        });
        remember.addEventListener("change", () => persist(remember.checked));
        document.getElementById("forgetTheme").addEventListener("click", () => persist(false));
        // A withdrawal in another tab must also disable writes in this one.
        function refresh() {
            saved = read();
            status.textContent = "";
            sync();
        }
        window.addEventListener("storage", event => {
            if (event.key === key || event.key === null) refresh();
        });
        window.addEventListener("pageshow", event => {
            if (event.persisted) refresh();
        });
        sync();
    });
})();
