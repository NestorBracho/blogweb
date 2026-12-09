// The chat widget for Clio, the AI assistant (templates/lib/_clio.html). Questions go straight from the browser to
// Clio's API, which keeps the conversation and limits each visitor by their own IP; the page only remembers, in this
// tab's session storage, the conversation id Clio last gave it and the messages shown, so the chat carries on from
// page to page. Every text Clio sends is written with textContent, never as HTML: only a few marks of Markdown (bold,
// code, links) become elements, and only links to this site become links.
//
// Clio also speaks on the page itself (tab titles, the theme switch…). Her phrases come from her catalog, loaded once
// per page, and other scripts reach them through window.clio. It only exists once this script has run (it loads with
// defer), so callers must be deferred scripts loaded after it, or wait for DOMContentLoaded:
//
//     await clio.ready;            // resolves, never rejects, once the catalog loaded or failed
//     clio.phrase("some-id");      // the phrase in the page's language, or null; no side effect
//     clio.say("some-id");         // the same, and remembers that Clio said it on this page
//     clio.ids("tab-away-1-");     // the catalog's ids with that prefix
//     clio.balloon("some-id", el); // says it and shows it in a small balloon by Clio's sprite, if one is on screen,
//                                  // else by el; at most once per visit per id. The phrase, or null if not shown.
//     clio.balloon("id", el, {repeat: true}); // the same, every time it is asked (the owl's answers to a click)
//     clio.closeBalloon();         // closes the balloon on screen, if any (the owl flying away from it)
//     clio.open();                 // opens the chat, as the launcher does
//     clio.trigger("some-id");     // opens the chat and sends Clio a trigger turn instead of a question (the owl's
//                                  // first click): the catalog's phrase shows as a stage line, then her answer.
//                                  // Only opens it when it can't be sent (no valid page path, chat off or waiting,
//                                  // a request in flight). True if sent.
//
// What she said is kept as {id, path, at} with the chat, in session storage, until the next question carries it to
// Clio: never a request of its own, and never the phrase's text. Without the catalog every phrase is null and nothing
// is remembered, so the page's animations simply run without words.
//
// When the visitor leaves the tab, Clio keeps talking in its title (FR64), in three steps by time away: at once, her
// last answer's absence_line (the API's, event tab-absence-line) if there is a conversation, its answer was in the
// page's language and the catalog has tab-absence-line, else a tab-keeps-talking-* phrase; after 30 s a tab-notices-*
// one; after 2 min a tab-accepts-* one. Background tabs throttle timers, so these are minimums. A title longer than 28
// characters, or with invisible ones, is never cut: that step is skipped and the previous title stays. Back on the
// tab, or on pageshow, the page's own title returns. Only the last tab phrase shown waits for the next question: a
// newer one replaces it. Clio still gets the page's h1 as its title, never document.title.
(function () {
    "use strict";

    const STORAGE_KEY = "clio";
    const MAX_LENGTH = 1000;
    const MAX_KEPT_MESSAGES = 40;
    // Clio answers in 1 to 2.5 seconds; past this it is down or stuck
    const TIMEOUT_MS = 30000;
    const CATALOG_TIMEOUT_MS = 10000;
    // Clio's limit of events in one request (MAX_EVENTS): more is a 400, so only the latest are kept
    const MAX_EVENTS = 20;
    // Clio's rule for an event's id: lowercase words joined by hyphens, at most 64 characters
    const EVENT_ID = /^(?=.{1,64}$)[a-z0-9]+(?:-[a-z0-9]+)*$/;

    // Clio's rules for the page fields: a request that breaks them gets a 400 and no answer, so they are left out
    const PAGE_PATH = /^\/(?:es|en)(?:\/[a-z0-9-]+)*\/?$/;
    const MAX_PATH = 200;
    const MAX_TITLE = 120;
    // Control characters and invisible ones: zero width, text direction, BOM
    const INVISIBLE = /[\u0000-\u001f\u007f-\u009f\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/;

    // The tab title (FR64, NFR24): its catalog ids, its longest title in characters, and when each step comes
    const TAB_PREFIX = "tab-";
    const ABSENCE_ID = "tab-absence-line";
    const MAX_TAB_TITLE = 28;
    const TAB_STEPS_MS = [0, 30000, 120000];

    // A text that can be the tab's title as it is, or null: never cut, never with invisible characters
    function tabTitle(words) {
        if (typeof words !== "string" || words.trim() === "" || INVISIBLE.test(words)) {
            return null;
        }
        return Array.from(words).length <= MAX_TAB_TITLE ? words : null;
    }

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
        const path = pagePath();
        if (path) {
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

    // The page's path as Clio accepts it, or null
    function pagePath() {
        const path = window.location.pathname;
        return path.length <= MAX_PATH && PAGE_PATH.test(path) ? path : null;
    }

    // Clio's phrases in the page's language, by id; empty until the catalog loads, and if it never does
    const phrases = new Map();
    // Set by start() once the chat's storage is ready: keeps an event for the next question
    let remember = null;
    // Set by start() once the chat works: open it, and send it a trigger turn
    let openChat = null;
    let sendTrigger = null;
    let catalogDone;
    const ready = new Promise(function (resolve) {
        catalogDone = resolve;
    });

    function phrase(id) {
        return typeof id === "string" && phrases.has(id) ? phrases.get(id) : null;
    }

    // Keeps that Clio said this id on this page, if it is a page Clio would accept: a bad path would cost the question
    function note(id) {
        const path = pagePath();
        if (path && remember) {
            remember({id: id, path: path, at: new Date().toISOString()});
        }
    }

    function say(id) {
        const shown = phrase(id);
        // Only what was actually said
        if (shown !== null) {
            note(id);
        }
        return shown;
    }

    function ids(prefix) {
        const head = typeof prefix === "string" ? prefix : "";
        return Array.from(phrases.keys()).filter(function (id) {
            return id.startsWith(head);
        });
    }

    // The balloon: Clio's words on the page, by her sprite or by what she is talking about. One at a time; it closes
    // on its button, on Escape or by itself (not while the pointer or the focus is on it), and never takes the focus.
    // Its text is the catalog's, as text only, set just after the empty status element is attached so screen readers
    // announce it.
    const BALLOON_MS = 8000;
    const BALLOONS_KEY = "clio-balloons";
    let balloonElement = null;
    let balloonAnchor = null;
    let balloonTimer = null;
    let balloonFill = null;

    // The ids already shown in this visit, or null when session storage is refused: then no balloon at all, since
    // nothing could stop it from repeating
    function shownBalloons() {
        try {
            const shown = JSON.parse(sessionStorage.getItem(BALLOONS_KEY));
            return Array.isArray(shown) ? shown : [];
        } catch (error) {
            return null;
        }
    }

    function markShown(shown, id) {
        try {
            sessionStorage.setItem(BALLOONS_KEY, JSON.stringify(shown.concat(id)));
            return true;
        } catch (error) {
            return false;
        }
    }

    // A sprite of Clio that is drawn and at least partly in the viewport
    function visibleSprite() {
        const width = document.documentElement.clientWidth;
        const height = window.innerHeight;
        return Array.from(document.querySelectorAll("[data-clio-sprite]")).find(function (sprite) {
            if (sprite.hidden || sprite.getClientRects().length === 0) {
                return false;
            }
            const rect = sprite.getBoundingClientRect();
            return rect.width > 0 && rect.bottom > 0 && rect.right > 0 && rect.top < height && rect.left < width;
        }) || null;
    }

    function onBalloonKey(event) {
        if (event.key === "Escape") {
            closeBalloon();
        }
    }

    // Focus inside the balloon goes back to what it was shown for, so it never drops to the page
    function closeBalloon() {
        clearTimeout(balloonTimer);
        clearTimeout(balloonFill);
        document.removeEventListener("keydown", onBalloonKey);
        const element = balloonElement;
        const anchor = balloonAnchor;
        balloonElement = null;
        balloonAnchor = null;
        if (element) {
            if (element.contains(document.activeElement) && anchor) {
                anchor.focus();
            }
            element.remove();
        }
    }

    function startBalloonTimer() {
        clearTimeout(balloonTimer);
        balloonTimer = setTimeout(closeBalloon, BALLOON_MS);
    }

    // The timer waits while the visitor reads with the pointer on it or works its button
    function holdWhileUsed(element) {
        let hovered = false;
        function update() {
            if (balloonElement !== element) {
                return;
            }
            if (hovered || element.contains(document.activeElement)) {
                clearTimeout(balloonTimer);
            } else {
                startBalloonTimer();
            }
        }
        element.addEventListener("mouseenter", function () {
            hovered = true;
            update();
        });
        element.addEventListener("mouseleave", function () {
            hovered = false;
            update();
        });
        element.addEventListener("focusin", update);
        element.addEventListener("focusout", function () {
            setTimeout(update, 0);
        });
    }

    // Below its target, right-aligned with it and inside the viewport. Below the whole header when the target is in
    // it, so the header's controls stay uncovered; above the target when there is no room below (a sprite low on
    // the screen). Without a target, in the top corner.
    function placeBalloon(element, target) {
        if (!target) {
            element.classList.add("clio-balloon--corner");
            return;
        }
        const gap = 8;
        const rect = target.getBoundingClientRect();
        const header = target.closest("header");
        const below = header ? header.getBoundingClientRect().bottom : rect.bottom;
        const width = element.offsetWidth;
        const height = element.offsetHeight;
        const viewportWidth = document.documentElement.clientWidth;
        let top = below + gap;
        if (!header && top + height > window.innerHeight && rect.top - gap - height >= 0) {
            top = rect.top - gap - height;
        }
        const left = Math.max(gap, Math.min(rect.right - width, viewportWidth - width - gap));
        // By a fixed target (the owl), fixed too, so it doesn't scroll away from her
        const fixed = getComputedStyle(target).position === "fixed";
        element.style.position = fixed ? "fixed" : "";
        element.style.top = (top + (fixed ? 0 : window.scrollY)) + "px";
        element.style.left = (left + (fixed ? 0 : window.scrollX)) + "px";
    }

    function balloon(id, anchor, options) {
        const root = document.querySelector("[data-clio]");
        if (!root || phrase(id) === null) {
            return null;
        }
        // A repeatable balloon answers something the visitor just did, so it skips the once-per-visit list
        if (!(options && options.repeat)) {
            const shown = shownBalloons();
            if (shown === null || shown.includes(id) || !markShown(shown, id)) {
                return null;
            }
        }
        const words = say(id);
        closeBalloon();

        const element = document.createElement("div");
        element.className = "clio-balloon";
        element.setAttribute("role", "status");
        const text = document.createElement("p");
        text.className = "clio-balloon__text";
        const close = document.createElement("button");
        close.type = "button";
        close.className = "clio-balloon__close";
        close.setAttribute("aria-label", root.dataset.textCloseBalloon || "Close");
        close.textContent = "×";
        close.addEventListener("click", closeBalloon);
        element.append(text, close);
        // Inside the widget's root, so it has the widget's tokens and theme
        root.append(element);
        const target = visibleSprite() || (anchor instanceof Element ? anchor : null);
        placeBalloon(element, target);

        balloonElement = element;
        balloonAnchor = anchor instanceof Element ? anchor : null;
        holdWhileUsed(element);
        document.addEventListener("keydown", onBalloonKey);
        startBalloonTimer();
        // The words once the live region exists, then placed again for their size
        balloonFill = setTimeout(function () {
            if (balloonElement === element) {
                text.textContent = words;
                placeBalloon(element, target);
            }
        }, 0);
        return words;
    }

    function open() {
        if (openChat) {
            openChat();
        }
    }

    function trigger(id) {
        return sendTrigger ? sendTrigger(id) : false;
    }

    window.clio = Object.freeze({
        ready: ready,
        phrase: phrase,
        ids: ids,
        say: say,
        balloon: balloon,
        closeBalloon: closeBalloon,
        open: open,
        trigger: trigger,
    });

    // The catalog: {version, entries: [{id, phrases: {es, en}, …}]}. Anything unexpected leaves it empty or partial.
    async function loadCatalog(url, language) {
        if (!url) {
            return;
        }
        const controller = new AbortController();
        const timeout = setTimeout(function () {
            controller.abort();
        }, CATALOG_TIMEOUT_MS);
        try {
            // The browser's own cache keeps it for the hour Clio says
            const response = await fetch(url, {credentials: "omit", signal: controller.signal});
            if (response.status !== 200) {
                return;
            }
            const data = await response.json();
            (data && Array.isArray(data.entries) ? data.entries : []).forEach(function (entry) {
                if (!entry || typeof entry.id !== "string" || !EVENT_ID.test(entry.id) || !entry.phrases) {
                    return;
                }
                const text = entry.phrases[language];
                if (typeof text === "string" && text.trim() !== "") {
                    phrases.set(entry.id, text);
                }
            });
        } catch (error) {
            // No catalog: no phrases
        } finally {
            clearTimeout(timeout);
        }
    }

    function start() {
        const root = document.querySelector("[data-clio]");
        if (!root || !window.fetch || !window.AbortController) {
            catalogDone();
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
        // Before the chat's wiring, so clio.ready settles even if something below fails
        remember = function (event) {
            // One tab title at most: the last one shown replaces any earlier one
            if (event.id.startsWith(TAB_PREFIX)) {
                state.events = state.events.filter(function (kept) {
                    return !kept.id.startsWith(TAB_PREFIX);
                });
            }
            state.events.push(event);
            save();
        };
        loadCatalog(text.catalogUrl, text.language).then(catalogDone);
        let sending = false;
        let off = false;
        let waitTimer = null;

        // The browser can refuse session storage (blocked site data); then the chat lasts as long as the page
        function load() {
            try {
                const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
                if (saved && Array.isArray(saved.messages)) {
                    if (!Array.isArray(saved.events)) {
                        saved.events = [];
                    }
                    return saved;
                }
            } catch (error) {
                // Nothing saved, or nothing readable
            }
            return {conversationId: null, messages: [], open: false, waitUntil: 0, events: [], absence: null};
        }

        function save() {
            state.messages = state.messages.slice(-MAX_KEPT_MESSAGES);
            state.events = state.events.slice(-MAX_EVENTS);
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
            } else if (message.from === "user" || message.from === "stage") {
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

        // A turn is {message} (a question) or {trigger} (something the visitor did, such as poking the owl)
        async function ask(turn) {
            const controller = new AbortController();
            const timeout = setTimeout(function () {
                controller.abort();
            }, TIMEOUT_MS);
            const body = Object.assign({}, turn, {
                page_language: text.language,
                conversation_id: state.conversationId,
            }, pageContext());
            // What Clio said on the pages since the last question; left out when there is nothing
            const carried = state.events.slice();
            if (carried.length) {
                body.events = carried;
            }
            try {
                const response = await fetch(text.apiUrl, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify(body),
                    credentials: "omit",
                    signal: controller.signal,
                });
                // Any answer, even a refusal, ends them; only a request that never got one keeps them for the next
                if (carried.length) {
                    state.events = state.events.filter(function (event) {
                        return !carried.includes(event);
                    });
                    save();
                }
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
            await sendTurn({message: question});
        }

        // A trigger turn: it needs the page's path, and goes only when a question could
        function triggerTurn(id) {
            setOpen(true, true);
            if (typeof id !== "string" || !EVENT_ID.test(id) || !pagePath() || send.disabled) {
                return false;
            }
            // The catalog's line for what the visitor did stands where their message would; none without the catalog
            const stage = phrase(id);
            if (stage !== null) {
                add({from: "stage", text: stage});
            }
            sendTurn({trigger: id});
            return true;
        }

        async function sendTurn(turn) {
            thinking(true);

            const reply = await ask(turn);
            thinking(false);

            const data = reply.data;
            // Always keep the id of the last answer: Clio opens a new conversation when it doesn't know the one sent
            if (data && typeof data.conversation_id === "string") {
                state.conversationId = data.conversation_id;
            }
            // The tab title's first step continues the latest answer, in the language it was given in, or nothing
            if (reply.status === 200) {
                const line = data ? tabTitle(data.absence_line) : null;
                state.absence = line ? {line: line, language: text.language} : null;
                save();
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

        openChat = function () {
            setOpen(true, true);
        };
        sendTrigger = triggerTurn;

        launcher.addEventListener("click", function () {
            setOpen(panel.hidden, true);
        });

        root.querySelector("[data-clio-close]").addEventListener("click", function () {
            setOpen(false, true);
        });

        root.querySelector("[data-clio-reset]").addEventListener("click", function () {
            state.conversationId = null;
            state.messages = [];
            state.absence = null;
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

        // The tab title while the visitor is away (see the top of this file)
        const pageTitle = document.title;
        let tabTimers = [];
        let titled = false;
        let leaving = false;

        function showInTab(id, title) {
            document.title = title;
            titled = true;
            note(id);
        }

        // The absence line, when it may be shown: a conversation, an answer in this page's language, and the
        // catalog's event to tell Clio it was
        function absenceLine() {
            const absence = state.absence;
            if (!state.conversationId || !absence || absence.language !== text.language) {
                return null;
            }
            if (phrase(ABSENCE_ID) === null) {
                return null;
            }
            return tabTitle(absence.line);
        }

        // One of the catalog's phrases with that prefix that fits, at random; none leaves the title as it is
        function sayInTab(prefix) {
            const usable = ids(prefix).filter(function (id) {
                return tabTitle(phrase(id)) !== null;
            });
            if (usable.length) {
                const id = usable[Math.floor(Math.random() * usable.length)];
                showInTab(id, phrase(id));
            }
        }

        const tabSteps = [
            function () {
                const line = absenceLine();
                if (line) {
                    showInTab(ABSENCE_ID, line);
                } else {
                    sayInTab("tab-keeps-talking-");
                }
            },
            function () {
                sayInTab("tab-notices-");
            },
            function () {
                sayInTab("tab-accepts-");
            },
        ];

        function stopTab() {
            tabTimers.forEach(clearTimeout);
            tabTimers = [];
            if (titled) {
                document.title = pageTitle;
                titled = false;
            }
        }

        // Even step 1 waits for a timer: leaving the page also hides it, and pagehide (before or after) cancels it
        document.addEventListener("visibilitychange", function () {
            stopTab();
            if (document.visibilityState === "hidden" && !leaving) {
                tabTimers = tabSteps.map(function (step, index) {
                    return setTimeout(step, TAB_STEPS_MS[index]);
                });
            }
        });
        window.addEventListener("pagehide", function () {
            leaving = true;
            stopTab();
        });
        window.addEventListener("pageshow", function () {
            leaving = false;
            stopTab();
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
