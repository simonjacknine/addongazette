// Restore the theme before the first paint, even in the standalone HTML build.
(() => {
    const key = "addongazette.studio.theme";
    const root = document.documentElement;
    try {
        if (localStorage.getItem(key) === "light") root.dataset.theme = "light";
    } catch {
        // Storage can be blocked for local files or by browser privacy settings.
    }

    document.addEventListener("DOMContentLoaded", () => {
        const toggle = document.getElementById("themeSwitch");
        function sync() {
            const dark = root.dataset.theme === "dark";
            toggle.setAttribute("aria-checked", String(dark));
            toggle.title = dark ? "Switch to light mode" : "Switch to dark mode";
        }
        sync();
        toggle.addEventListener("click", () => {
            root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
            sync();
            try {
                localStorage.setItem(key, root.dataset.theme);
            } catch {
                // Keep the selection for the current page when storage is unavailable.
            }
        });
    });
})();
