// The chat widget for Clio, the AI assistant (templates/lib/_clio.html). Questions go straight from the browser to
// Clio's API, which keeps the conversation and limits each visitor by their own IP; the page only remembers, in this
// tab's session storage, the conversation id Clio last gave it and the messages shown, so the chat carries on from
// page to page. Every text Clio sends is written with textContent, never as HTML: only a few marks of Markdown (bold,
// code, links) become elements, and only links to this site become links.
(function () {
    "use strict";

    const STORAGE_KEY = "clio";
    const MAX_LENGTH = 1000;
    const MAX_KEPT_MESSAGES = 40;
    // Clio answers in 1 to 2.5 seconds; past this it is down or stuck
    const TIMEOUT_MS = 30000;

    // Clio's rules for the page fields: a request that breaks them gets a 400 and no answer, so they are left out
    const PAGE_PATH = /^\/(?:es|en)(?:\/[a-z0-9-]+)*\/?$/;
    const MAX_PATH = 200;
    const MAX_TITLE = 120;
    // Control characters and invisible ones: zero width, text direction, BOM
    const INVISIBLE = /[\u0000-\u001f\u007f-\u009f\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/;

    // Marks of Markdown and addresses in Clio's text: `code`, **bold**, [text](address), https://… and /en/… or /es/…
    const INLINE = new RegExp([
        "`([^`\\n]+)`",
        "\\*\\*([^*\\n]+)\\*\\*",
        "\\[([^\\]\\n]+)\\]\\(([^)\\s]+)\\)",
        "(https:\\/\\/[^\\s<>()]*[^\\s<>().,;:!?'\"])",
        "(?<![\\w/.:])(\\/(?:en|es)\\/(?:[A-Za-z0-9_-]+\\/?)*)",
    ].join("|"), "g");
    const SITE_PATH = /^\/(?:en|es)\/(?:[A-Za-z0-9_-]+\/?)*$/;
    const SITE_HOSTS = ["nestorbracho.com", "www.nestorbracho.com"];

    // A link Clio may give: a page of this site, by path or by https address. Anything else stays text.
    function siteHref(address) {
        if (SITE_PATH.test(address)) {
            return address;
        }
        try {
            const url = new URL(address);
            const ownHost = url.hostname === window.location.hostname || SITE_HOSTS.includes(url.hostname);
            return url.protocol === "https:" && ownHost ? url.href : null;
        } catch (error) {
            return null;
        }
    }

    function link(href, label) {
        const element = document.createElement("a");
        element.href = href;
        element.textContent = label;
        return element;
    }

    // Clio's text with its few marks turned into elements; everything else stays text
    function appendInline(parent, text) {
        let last = 0;
        for (const match of text.matchAll(INLINE)) {
            parent.append(text.slice(last, match.index));
            last = match.index + match[0].length;
            const [whole, code, bold, label, address, url, path] = match;
            if (code !== undefined) {
                const element = document.createElement("code");
                element.textContent = code;
                parent.append(element);
            } else if (bold !== undefined) {
                const element = document.createElement("strong");
                element.textContent = bold;
                parent.append(element);
            } else if (label !== undefined) {
                const href = siteHref(address);
                parent.append(href ? link(href, label) : label);
            } else {
                const href = siteHref(url || path);
                parent.append(href ? link(href, whole) : whole);
            }
        }
        parent.append(text.slice(last));
    }

    // The page the visitor is on, so Clio understands "this case" or "this post"
    function pageContext() {
        const context = {};
        const path = window.location.pathname;
        if (path.length <= MAX_PATH && PAGE_PATH.test(path)) {
            context.page_path = path;
        }
        const heading = document.querySelector("main h1");
        if (heading) {
            let title = heading.textContent.replace(/\s+/g, " ").trim();
            if (title.length > MAX_TITLE) {
                title = title.slice(0, MAX_TITLE - 1).trimEnd() + "…";
            }
            if (title && !INVISIBLE.test(title)) {
                context.page_title = title;
            }
        }
        return context;
    }

    function languageOf(href) {
        const match = /^(?:https:\/\/[^/]+)?\/(en|es)\//.exec(href);
        return match ? match[1] : null;
    }

    // The sections Clio read, once each, with links only to this site. Their language is the section's, which can
    // differ from the page's (some only exist in Spanish): then it says so.
    function cleanSources(sources, pageLanguage) {
        const seen = new Set();
        const clean = [];
        (Array.isArray(sources) ? sources : []).forEach(function (source) {
            if (!source || typeof source.url !== "string" || typeof source.title !== "string") {
                return;
            }
            const href = siteHref(source.url);
            if (!href || seen.has(href)) {
                return;
            }
            seen.add(href);
            // Clio's titles can carry the section's language, "EN › …" or "… › EN"
            const title = source.title.replace(/^(?:EN|ES)\s*›\s*|\s*›\s*(?:EN|ES)$/g, "").trim() || href;
            const language = languageOf(href);
            clean.push({title: title, url: href, other: language && language !== pageLanguage ? language : null});
        });
        return clean;
    }

    function start() {
        const root = document.querySelector("[data-clio]");
        if (!root || !window.fetch || !window.AbortController) {
            return;
        }

        const launcher = root.querySelector(".clio__launcher");
        const panel = root.querySelector(".clio__panel");
        const log = root.querySelector(".clio__log");
        const form = root.querySelector(".clio__form");
        const input = root.querySelector(".clio__input");
        const send = root.querySelector(".clio__send");
        const status = root.querySelector(".clio__status");
        const welcome = log.querySelector(".clio__message--welcome");
        const suggestions = log.querySelector(".clio__suggestions");
        const text = root.dataset;

        let state = load();
        let sending = false;
        let off = false;
        let waitTimer = null;

        // The browser can refuse session storage (blocked site data); then the chat lasts as long as the page
        function load() {
            try {
                const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
                if (saved && Array.isArray(saved.messages)) {
                    return saved;
                }
            } catch (error) {
                // Nothing saved, or nothing readable
            }
            return {conversationId: null, messages: [], open: false, waitUntil: 0};
        }

        function save() {
            state.messages = state.messages.slice(-MAX_KEPT_MESSAGES);
            try {
                sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
            } catch (error) {
                // Not remembered on the next page, which is all
            }
        }

        function messageElement(message) {
            const element = document.createElement("p");
            element.className = "clio__message clio__message--" + message.from;
            if (message.from === "error") {
                element.append(text.textError + " ");
                const link = document.createElement("a");
                link.href = text.contactUrl;
                link.textContent = text.textContact;
                element.append(link, ".");
            } else if (message.from === "user") {
                element.textContent = message.text;
            } else {
                appendInline(element, message.text);
            }
            if (message.sources && message.sources.length) {
                const list = document.createElement("span");
                list.className = "clio__sources";
                list.append(text.textSources + " ");
                message.sources.forEach(function (source, index) {
                    if (index > 0) {
                        list.append(" · ");
                    }
                    const anchor = link(source.url, source.title);
                    if (source.other) {
                        anchor.hreflang = source.other;
                        anchor.append(" (" + source.other.toUpperCase() + ")");
                    }
                    list.append(anchor);
                });
                element.append(list);
            }
            return element;
        }

        function add(message) {
            state.messages.push(message);
            save();
            suggestions.hidden = true;
            log.append(messageElement(message));
            log.scrollTop = log.scrollHeight;
        }

        function render() {
            // The suggestions only start a conversation
            suggestions.hidden = state.messages.length > 0 || suggestions.childElementCount === 0;
            log.replaceChildren(welcome, suggestions);
            state.messages.forEach(function (message) {
                log.append(messageElement(message));
            });
            log.scrollTop = log.scrollHeight;
        }

        function setOpen(open, focus) {
            panel.hidden = !open;
            launcher.setAttribute("aria-expanded", String(open));
            state.open = open;
            save();
            if (open) {
                log.scrollTop = log.scrollHeight;
                if (focus) {
                    input.focus();
                }
            } else if (focus) {
                launcher.focus();
            }
        }

        function updateSend() {
            const waiting = state.waitUntil > Date.now();
            send.disabled = sending || off || waiting;
            input.disabled = off;
            if (off) {
                status.textContent = text.textOff;
            } else if (waiting) {
                status.textContent = text.textWait;
            } else if (!sending) {
                status.textContent = "";
            }
        }

        // After a 429, Clio says in Retry-After how many seconds to wait
        function waitFor(seconds) {
            state.waitUntil = Date.now() + seconds * 1000;
            save();
            scheduleEndOfWait();
        }

        function scheduleEndOfWait() {
            clearTimeout(waitTimer);
            const left = state.waitUntil - Date.now();
            if (left > 0) {
                waitTimer = setTimeout(updateSend, left + 100);
            }
            updateSend();
        }

        function thinking(on) {
            sending = on;
            log.setAttribute("aria-busy", String(on));
            let indicator = log.querySelector(".clio__message--thinking");
            if (on && !indicator) {
                indicator = document.createElement("p");
                indicator.className = "clio__message clio__message--thinking";
                indicator.textContent = text.textThinking;
                log.append(indicator);
                log.scrollTop = log.scrollHeight;
            } else if (!on && indicator) {
                indicator.remove();
            }
            status.textContent = on ? text.textThinking : "";
            updateSend();
        }

        async function ask(question) {
            const controller = new AbortController();
            const timeout = setTimeout(function () {
                controller.abort();
            }, TIMEOUT_MS);
            try {
                const response = await fetch(text.apiUrl, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify(Object.assign({
                        message: question,
                        page_language: text.language,
                        conversation_id: state.conversationId,
                    }, pageContext())),
                    credentials: "omit",
                    signal: controller.signal,
                });
                const data = await response.json().catch(function () {
                    return null;
                });
                return {status: response.status, data: data, retryAfter: response.headers.get("Retry-After")};
            } catch (error) {
                return {status: 0, data: null, retryAfter: null};
            } finally {
                clearTimeout(timeout);
            }
        }

        function hasAnswer(data) {
            return data && typeof data.answer === "string" && data.answer.trim() !== "";
        }

        async function submit(event) {
            event.preventDefault();
            await sendQuestion(input.value.trim());
        }

        async function sendQuestion(question) {
            if (!question || question.length > MAX_LENGTH || send.disabled) {
                return;
            }
            input.value = "";
            add({from: "user", text: question});
            thinking(true);

            const reply = await ask(question);
            thinking(false);

            const data = reply.data;
            // Always keep the id of the last answer: Clio opens a new conversation when it doesn't know the one sent
            if (data && typeof data.conversation_id === "string") {
                state.conversationId = data.conversation_id;
            }

            if (reply.status === 200 && hasAnswer(data)) {
                // "answered", and also "budget_reached", whose fixed text sends to the contact form
                add({from: "clio", text: data.answer, sources: cleanSources(data.sources, text.language)});
                if (data.reason === "disabled") {
                    off = true;
                }
            } else if (reply.status === 429 && hasAnswer(data)) {
                add({from: "notice", text: data.answer});
                const seconds = parseInt(reply.retryAfter, 10);
                waitFor(Number.isFinite(seconds) && seconds > 0 ? seconds : 60);
            } else {
                // 400, 413, 502, 503, 504, a timeout or no network: a quiet failure that leaves the contact form
                add({from: "error"});
            }
            updateSend();
            if (!input.disabled) {
                input.focus();
            }
        }

        launcher.addEventListener("click", function () {
            setOpen(panel.hidden, true);
        });

        root.querySelector("[data-clio-close]").addEventListener("click", function () {
            setOpen(false, true);
        });

        root.querySelector("[data-clio-reset]").addEventListener("click", function () {
            state.conversationId = null;
            state.messages = [];
            save();
            render();
            input.focus();
        });

        panel.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                setOpen(false, true);
            }
        });

        // Enter sends; Shift+Enter starts a new line
        input.addEventListener("keydown", function (event) {
            if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
                event.preventDefault();
                form.requestSubmit();
            }
        });

        form.addEventListener("submit", submit);

        suggestions.addEventListener("click", function (event) {
            const button = event.target.closest("button");
            if (button) {
                sendQuestion(button.textContent.trim());
            }
        });

        // Other buttons that open the chat, such as "Ask Clio" on the error pages: hidden until the chat works
        document.querySelectorAll("[data-clio-open]").forEach(function (button) {
            button.hidden = false;
            button.addEventListener("click", function () {
                setOpen(true, true);
            });
        });

        render();
        scheduleEndOfWait();
        launcher.hidden = false;
        setOpen(Boolean(state.open), false);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
