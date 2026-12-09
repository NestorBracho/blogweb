// The main site's script (templates/site.html): only the theme toggle. Everything else works without JavaScript,
// so without it the toggle stays hidden. setTheme, readSetting, saveSetting, themeFromSystem and systemPrefersLight
// come from theme.js, loaded first.
//
// Clio prefers the dark theme (FR65) and says so through window.clio (static/js/clio.js, which loads after this
// file: it is only looked up once the page is ready). The first time a visitor who never chose light asks for it,
// she protests and the theme stays dark; the next click gives in. Without her catalog, or without session storage
// to keep track of the visit, the toggle simply switches.
document.addEventListener("DOMContentLoaded", function () {
    "use strict";

    const toggle = document.querySelector(".site-theme");
    if (!toggle) {
        return;
    }

    // In local storage: the visitor chose light once, so Clio no longer protests
    const LIGHT_CHOSEN = "clio-light-chosen";
    // In session storage, for this visit: Clio protested, and how many times the theme actually changed
    const PROTESTED = "clio-theme-protested";
    const CHANGES = "clio-theme-changes";

    function readSession(key) {
        try {
            return sessionStorage.getItem(key);
        } catch (error) {
            return null;
        }
    }

    function saveSession(key, value) {
        try {
            sessionStorage.setItem(key, value);
            return true;
        } catch (error) {
            return false;
        }
    }

    // Clio, when she can speak here: her widget is on the page and the visit can be remembered. A refused storage
    // means no phrases, never a toggle stuck protesting.
    function clio() {
        const widget = window.clio;
        if (!widget || typeof widget.balloon !== "function") {
            return null;
        }
        return saveSession(CHANGES, readSession(CHANGES) || "0") ? widget : null;
    }

    function isDark() {
        return document.documentElement.hasAttribute("dark");
    }

    // The button says what it does: the theme it switches to
    function label() {
        toggle.textContent = isDark() ? toggle.dataset.labelLight : toggle.dataset.labelDark;
    }

    // Light counts as chosen only when Clio could have protested: a visitor who switched while she was silent (no
    // catalog yet, or none at all) still gets her one protest later
    function switchTo(theme, couldProtest) {
        setTheme(theme);
        saveSetting("theme", theme);
        if (theme === "light" && couldProtest) {
            saveSetting(LIGHT_CHOSEN, "1");
        }
        label();
    }

    function shouldProtest(widget) {
        return isDark()
            && !readSetting(LIGHT_CHOSEN)
            && !systemPrefersLight()
            && !readSession(PROTESTED)
            && widget.phrase("theme-protest") !== null;
    }

    toggle.addEventListener("click", function () {
        const widget = clio();
        const theme = isDark() ? "light" : "dark";
        if (!widget) {
            switchTo(theme, false);
            return;
        }

        // Only with her words: a silent refusal would read as a broken button. Protested only once she said it.
        if (shouldProtest(widget) && widget.balloon("theme-protest", toggle) !== null) {
            saveSession(PROTESTED, "1");
            return;
        }

        const protested = Boolean(readSession(PROTESTED));
        switchTo(theme, widget.phrase("theme-protest") !== null);
        const changes = (parseInt(readSession(CHANGES), 10) || 0) + 1;
        saveSession(CHANGES, String(changes));

        let id = null;
        if (changes >= 3) {
            id = "theme-keeps-changing";
        } else if (theme === "dark") {
            id = "theme-back-to-dark";
        } else if (protested) {
            id = "theme-give-in";
        }
        if (id) {
            widget.balloon(id, toggle);
        }
    });

    label();
    toggle.hidden = false;

    // Opened in light because the system asks for it: Clio remarks on it once the catalog is in, unless the visitor
    // has chosen a theme since
    if (themeFromSystem && window.clio) {
        window.clio.ready.then(function () {
            const widget = clio();
            if (widget && !readSetting("theme") && !isDark()) {
                widget.balloon("theme-system-light", toggle);
            }
        });
    }
});
