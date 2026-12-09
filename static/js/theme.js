// Loaded in <head>, before the page is drawn, so it never flashes the wrong theme. It lives in a file rather than
// inline because the Content-Security-Policy only allows scripts from the site itself. The visitor's stored choice wins;
// without one, a system that asks for light opens light, and any other the default, dark.
const defaultTheme = "dark";

// The browser can refuse local storage (blocked site data, some private windows) and throw: then nothing is
// remembered, and the page still works. site.js saves the visitor's choice with saveSetting.
function readSetting(key) {
    try {
        return localStorage.getItem(key);
    } catch (error) {
        return null;
    }
}

function saveSetting(key, value) {
    try {
        if (value === null) {
            localStorage.removeItem(key);
        } else {
            localStorage.setItem(key, value);
        }
    } catch (error) {
        // Not remembered for the next page, which is all
    }
}

function setTheme(mode) {
    if (mode === "dark") {
        document.documentElement.setAttribute("dark", "");
        document.documentElement.classList.add("dark-mode");
    } else if (mode === "light") {
        document.documentElement.removeAttribute("dark");
        document.documentElement.classList.remove("dark-mode");
    }
}

// A stored choice always wins. Without one, a system that asks for light gets light; any other gets the default.
// site.js reads themeFromSystem to let Clio remark on it.
const storedTheme = readSetting("theme");
const themeFromSystem = !storedTheme && systemPrefersLight();

function systemPrefersLight() {
    return Boolean(window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches);
}

setTheme(storedTheme || (themeFromSystem ? "light" : defaultTheme));
