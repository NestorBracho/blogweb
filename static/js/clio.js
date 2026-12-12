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
//     clio.balloon("id", el, {byAnchor: true}); // by el even when a sprite is on screen
//     clio.balloon("id", el, {place: fn, onClose: fn, opens: true}); // place(element) puts the balloon, its words
//                                  // already in it, and returns false when there is no room (then it isn't shown,
//                                  // said nor counted); onClose runs when it goes, whatever closes it; opens makes a
//                                  // click on its words open the chat (a function: run it instead)
//     clio.balloon("id", el, {ms: 6000, line: true}); // it lasts ms instead of 8 s; line: one line in terminal
//                                  // style, its words a button after a "> " prompt (the whisper)
//     clio.closeBalloon();         // closes the balloon on screen, if any (the owl flying away from it)
//     clio.open();                 // opens the chat as the visitor does (with the returning-visitor hint below), or,
//                                  // open already, focuses its field
//     clio.trigger("some-id");     // opens the chat and sends Clio a trigger turn instead of a question (the owl's
//                                  // first click): the catalog's phrase shows as a stage line, then her answer.
//                                  // Only opens it when it can't be sent (no valid page path, chat off or waiting,
//                                  // a request in flight). True if sent.
//     clio.arriving();             // true if Clio brought the visitor to this page (FR74), else false; true at most
//                                  // once per page load (the owl, to arrive with her lantern)
//     clio.panelRect();            // the open panel's rectangle in the viewport, or null while it is closed
//     clio.sayInLog("some-id");    // the catalog's phrase as a line of Clio's in the conversation, remembered like
//                                  // say() (the owl's cycles, no model call); null, and nothing shown, without it
//     clio.welcome(place, onClose); // the return welcome (below) in a balloon placed by place, as balloon() does:
//                                  // its words; false when place found no room (it stays pending); null when there
//                                  // is none to show on this page
//     clio.whisper(place, onClose, ms); // the whisper (below) in a balloon placed by place, for ms: its words, or
//                                  // null when it is not shown (no room, nothing to say, or not now)
//     clio.firstVisit();           // false once "Remember me" counts more than one visit: the owl's "> ask" label
//     clio.asleep();               // true once the visitor sent Clio to sleep in this tab (below): no owl
//     clio.busy();                 // true while a question or a trigger turn is on its way to Clio
//     clio.askAbout({section, fragment, question}); // opens the chat about what the visitor is reading (below):
//                                  // the question in the field, selected, never sent. True if the chat took it.
//
// What the visitor is reading (FR88, FR89, story 16.7): static/js/clio-ask.js's entry points (a case card's
// "> ask clio", the selected text of a case or a post, a post's code block) call clio.askAbout. It opens the chat as
// the panel always opens (clio:open; never the returning-visitor turn), puts a suggested question in the field (only
// when it is empty or still holds the last suggestion: a draft stays) and keeps the reading context pending, shown
// above the field ("about: …") with a × that drops it. The next question, and only a question, carries it as section
// (one line, at most 120 characters, cut with "…" like page_title) and
// fragment (at most 500, and with the message, page_title and section at most 1500, Clio's VISITOR_TEXT_MAX_CHARS),
// without control or invisible characters, U+2028, U+2029 and \r\n as \n and tabs as spaces; then it goes, unless
// the question got no answer (an error, a 429): then it waits again for the next try. A trigger turn never carries
// it and leaves it pending. A 400 on a turn that carried it is sent once more without it. "New conversation", the ×
// and leaving the page drop it too. Only its label stays, on the visitor's own line in the log (session storage with
// the chat, never local storage).
//
// The panel and its turns are also events on document, for the owl (docs/design/clio-owl-experience.md §12):
// clio:open and clio:close when the panel opens or closes, clio:request when a question or a trigger turn is sent,
// clio:answer (detail.words: the answer's words) when Clio's answer or notice is in the log, clio:error when the turn
// failed. There is no launcher (FR85): the owl, the error pages' "Ask Clio" buttons ([data-clio-open]) and the / or ?
// key, outside a field and without Ctrl, Alt or Meta, open the chat and its field (a key held down opens it once and
// types nothing more); Escape, in the panel or anywhere but a field of the page, closes it and gives the focus to the
// owl, or else to what opened it. The owl and those buttons say in aria-expanded whether it is open.
//
// "Send Clio to sleep", in the ⋯ menu (§10.3, WCAG 2.1.4), closes the chat and announces clio:sleep: the owl goes for
// the rest of the tab's session (session storage, clio-asleep; without it, for this page), and so do the / and ?
// shortcuts and the balloons. Nothing wakes her in that tab; the error pages' "Ask Clio" still opens the chat.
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
//
// The panel opens onto the conversation only. Its head says "> Clio · AI", with a tooltip that says she is an AI
// (FR78-FR79), and a ⋯ menu (FR80): "New conversation", "Remember me in this browser" and a link to the privacy policy.
//
// Clio remembers a visitor between visits only if they check "Remember me in this browser" (FR68-FR73, FR80), or click
// the same words under one of her answers; it is off by default. Every request tells Clio the state as memory: "on"
// while the record below exists, "declined" once the visitor dismissed her offer (×) in this tab (session storage,
// clio-memory-declined, never local storage), else "off"; without local or session storage it is left out. Clio may
// then offer to remember them: an answered turn (status 200, reason "answered") with memory_offer: true, while the
// state is off, carries under the answer the server's memory_offer_line (a catalog phrase in Clio's voice, never taken
// from the answer; an older Clio that leaves it out gets the buttons alone), then a "Remember me in this browser"
// button, which does exactly what checking the box does, and a × ("No, thanks"). Either one, clicked, removes the
// offer and gives the focus to the field; the button also leaves a short confirmation in the log, and nothing is sent
// until the next question, which says "on". The offer stays with its answer from page to page until then, and goes as
// soon as the state is no longer off. Checking the box is "on", unchecking it
// is "off", and both forget a "declined". Only a click writes anything to local storage. Unchecked, nothing of Clio's
// is written to local storage: the conversation lives in session storage and is gone with the tab. Checked, local
// storage keeps, under clio-memory, exactly {conversationId, visits, last} (last: ISO time, refreshed on each page load
// and each answered turn); the current visit is visit 1 and the current conversation id moves into it, unless another
// tab made the record first, which then stays as it is. Once the visit's one unasked message was said (below), the
// record also keeps spoke, the visit's number, so the visit's other tabs stay silent; a new visit drops it. The box
// shows whether a record exists, read again each time the menu opens, since other tabs may change it; unchecking
// removes the record and the chat goes on in session storage. A
// page load less than 30 minutes after last is the same visit (Clio's VISIT_GAP_MINUTES), in any tab; each tab marks
// the visit in session storage (clio-visit). A new visit with an id: over 90 days since last drops the id
// (memory-expired, visits back to 1); else visits + 1 and a welcome (welcome-same-day, welcome-long-absence or
// welcome-visit-N), and the first time the visitor opens the chat, if nothing was sent yet in the visit, a
// returning-visitor trigger turn. The welcome is the visit's one unasked message (FR90, §9.1): the owl shows it in a
// balloon by her on the visit's first page (clio.welcome); opened first, or on a phone or a page without the owl, the
// chat carries it instead: the returning-visitor turn, or memory-expired as a line in the log (once the catalog is in,
// if it is not yet). A panel left open in the tab opens with the page: on a new visit it carries the welcome too,
// without taking the focus, once the catalog is in. Shown or carried, session storage marks it (clio-spoke), and it
// never comes twice. The phrases are the catalog's: without them, no balloon.
//
// The whisper (FR91, §9.2) is the other way a visit's one unasked message can come: the owl asks for it once the
// visitor read a case to its end (clio.whisper). One of the catalog's case-read-whisper-N lines, picked at random among
// those in the page's language, in a one-line balloon for 6 s, never with the panel open, once anything unasked was
// said in the visit (clio-spoke, or the record's spoke), while Clio sleeps, while a question could not be sent (a
// 429's wait, Clio off, a turn on its way) or over another balloon. Shown, it marks clio-spoke, settles the welcome and
// drops the returning-visitor turn, and its id travels with the next request like every phrase said; a click on its
// words opens the chat with the trigger turn case-read-whisper. It
// needs both the lines and that trigger in the catalog (catalog v8): without them there is no whisper. "New conversation" drops the id; an
// answer with forgotten: true turns memory off (FR83): the record goes, counter and date with it, and so does a
// "declined". Without local or session storage, none of this, and the menu has no box: the chat works as it always did.
//
// Clio can also take the visitor to another page (FR74): an answer (status 200) with navigation: {path} is shown as
// usual, then, if it was "answered" and the path is a page of this site and not this one, the chat stays open, its
// field is disabled, the page hears it through an event on document, and after a short pause the browser goes there,
// in the same tab, on this origin, so the chat and its conversation carry on:
//
//     document.addEventListener("clio:leaving", function (event) {
//         event.detail.path;       // the page she is going to: a path on this origin (with the query and fragment
//     });                          // of an https address, if it had them)
//
// The answer's text never moves the page, nor does any other reason, a refusal, a 429 or an error. The page she goes
// to is kept with the chat (arriving) until that next page loads, which reads it once: clio.arriving().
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

    // Clio's memory between visits (see the top of this file)
    const MEMORY_KEY = "clio-memory";
    const VISIT_KEY = "clio-visit";
    const DAY_MS = 24 * 60 * 60 * 1000;
    // Clio's VISIT_GAP_MINUTES
    const VISIT_GAP_MS = 30 * 60 * 1000;
    const LONG_ABSENCE_MS = 30 * DAY_MS;
    // Clio empties a conversation after 90 days, so a record older than that points at nothing
    const MEMORY_EXPIRES_MS = 90 * DAY_MS;
    const WELCOME_VISITS = [2, 3, 5, 7, 10, 15, 20];
    const RETURNING_ID = "returning-visitor";
    const EXPIRED_ID = "memory-expired";
    // The visit's one unasked message was shown or carried (FR90): nothing more unasked until the tab closes
    const SPOKE_KEY = "clio-spoke";
    // The visitor dismissed Clio's offer to remember them (×): session storage only, for the tab's life
    const DECLINED_KEY = "clio-memory-declined";
    // The whisper's lines and the trigger turn a click on it sends (§9.2)
    const WHISPER_LINE = /^case-read-whisper-\d+$/;
    const WHISPER_TRIGGER = "case-read-whisper";
    // Sent to sleep (§10.3): no owl, no shortcuts and no balloons until the tab closes
    const ASLEEP_KEY = "clio-asleep";
    let asleepHere = false;

    function asleep() {
        if (asleepHere) {
            return true;
        }
        try {
            return sessionStorage.getItem(ASLEEP_KEY) !== null;
        } catch (error) {
            return false;
        }
    }

    // Clio's rules for the page fields: a request that breaks them gets a 400 and no answer, so they are left out
    const PAGE_PATH = /^\/(?:es|en)(?:\/[a-z0-9-]+)*\/?$/;
    const MAX_PATH = 200;
    const MAX_TITLE = 120;
    // Control characters and invisible ones: zero width, text direction, BOM
    const INVISIBLE = /[\u0000-\u001f\u007f-\u009f\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/;
    const INVISIBLES = new RegExp(INVISIBLE.source, "g");
    // The same, but a new line, which a fragment keeps
    const INVISIBLES_BUT_NEWLINE = new RegExp(INVISIBLE.source.replace("\\u0000-\\u001f",
        "\\u0000-\\u0009\\u000b-\\u001f"), "g");

    // What the visitor is reading (story 16.7): Clio's caps, FRAGMENT_MAX_CHARS and VISITOR_TEXT_MAX_CHARS (the
    // message, page_title, section and fragment together); the chip's quote is shorter
    const MAX_FRAGMENT = 500;
    const MAX_VISITOR_TEXT = 1500;
    const MAX_QUOTE = 80;

    // Characters as Clio counts them (code points, not UTF-16 units)
    function charCount(words) {
        return Array.from(words).length;
    }

    // At most max characters, cut with "\u2026" (never inside a character)
    function cut(words, max) {
        const chars = Array.from(words);
        return chars.length <= max ? words : chars.slice(0, max - 1).join("").trimEnd() + "\u2026";
    }

    // A section: one line, without invisible characters, at most MAX_TITLE; null when nothing is left
    function cleanSection(value) {
        if (typeof value !== "string") {
            return null;
        }
        const line = value.replace(/\s+/g, " ").replace(INVISIBLES, "").replace(/ {2,}/g, " ").trim();
        return line ? cut(line, MAX_TITLE) : null;
    }

    // A fragment: U+2028, U+2029 and \r\n as \n, tabs as spaces, without control or invisible characters, at most
    // MAX_FRAGMENT
    function cleanFragment(value) {
        if (typeof value !== "string") {
            return null;
        }
        // Line and paragraph separators, which Clio refuses, are new lines
        const words = value.replace(/[\u2028\u2029]/g, "\n").replace(/\r\n?/g, "\n").replace(/\t/g, " ")
            .replace(INVISIBLES_BUT_NEWLINE, "").trim();
        return words ? cut(words, MAX_FRAGMENT) : null;
    }

    // The tab title (FR64, NFR24): its catalog ids, its longest title in characters, and when each step comes
    const TAB_PREFIX = "tab-";
    const ABSENCE_ID = "tab-absence-line";
    const MAX_TAB_TITLE = 28;
    const TAB_STEPS_MS = [0, 30000, 120000];

    // The pause between Clio's answer and the next page (FR74): the owl's flight, or less with reduced motion
    const LEAVING_MS = 900;
    const LEAVING_STILL_MS = 300;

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

    // Without a trailing slash, to compare paths
    function bare(path) {
        return path.replace(/\/+$/, "");
    }

    // Where Clio's navigation takes the visitor: a path on this origin (with an https address's query and fragment),
    // so the session storage, and with it the chat, carries over; or null for anything that isn't another page of
    // this site
    function navigationTarget(navigation) {
        if (!navigation || typeof navigation !== "object" || typeof navigation.path !== "string") {
            return null;
        }
        const href = siteHref(navigation.path);
        if (!href) {
            return null;
        }
        let url;
        try {
            url = new URL(href, window.location.origin);
        } catch (error) {
            return null;
        }
        if (!SITE_PATH.test(url.pathname) || bare(url.pathname) === bare(window.location.pathname)) {
            return null;
        }
        return url.pathname + url.search + url.hash;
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
    let balloonOnClose = null;
    let balloonMs = BALLOON_MS;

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
        const onClose = balloonOnClose;
        balloonElement = null;
        balloonAnchor = null;
        balloonOnClose = null;
        if (element) {
            if (element.contains(document.activeElement) && anchor) {
                anchor.focus();
            }
            element.remove();
        }
        if (onClose) {
            onClose();
        }
    }

    function startBalloonTimer() {
        clearTimeout(balloonTimer);
        balloonTimer = setTimeout(closeBalloon, balloonMs);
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
        const settings = options || {};
        if (!root || phrase(id) === null || asleep()) {
            return null;
        }
        // A repeatable balloon answers something the visitor just did, so it skips the once-per-visit list
        const shown = settings.repeat ? [] : shownBalloons();
        if (shown === null || shown.includes(id)) {
            return null;
        }
        closeBalloon();

        const element = document.createElement("div");
        element.className = settings.line ? "clio-balloon clio-balloon--line" : "clio-balloon";
        element.setAttribute("role", "status");
        // A line's words are a button, so the keyboard can open the chat with them too
        const text = document.createElement(settings.line ? "button" : "p");
        text.className = "clio-balloon__text";
        let description = null;
        if (settings.line) {
            text.type = "button";
            // aria-describedby, not aria-description (ARIA 1.3), which screen readers announce unevenly
            if (root.dataset.textOpensChat) {
                description = document.createElement("span");
                description.id = "clio-balloon-opens";
                description.className = "screen-reader-text";
                description.textContent = root.dataset.textOpensChat;
                text.setAttribute("aria-describedby", description.id);
            }
        }
        const close = document.createElement("button");
        close.type = "button";
        close.className = "clio-balloon__close";
        close.setAttribute("aria-label", root.dataset.textCloseBalloon || "Close");
        close.textContent = "×";
        close.addEventListener("click", closeBalloon);
        element.append(text, close);
        if (description) {
            element.append(description);
        }
        // Inside the widget's root, so it has the widget's tokens and theme
        root.append(element);
        const anchorElement = anchor instanceof Element ? anchor : null;
        // Some balloons belong by what they talk about, not by the sprite
        const target = (settings.byAnchor && anchorElement) || visibleSprite() || anchorElement;
        let place = function () {
            placeBalloon(element, target);
        };
        if (typeof settings.place === "function") {
            // Placed with its words in it, so its size is the real one, and unseen until it has a place
            element.style.visibility = "hidden";
            text.textContent = phrase(id);
            if (!settings.place(element)) {
                element.remove();
                return null;
            }
            element.style.visibility = "";
            text.textContent = "";
            // Where it was put stays: its words come back the same size
            place = function () {};
        } else {
            place();
        }
        if (!settings.repeat && !markShown(shown, id)) {
            element.remove();
            return null;
        }
        const words = say(id);
        if (settings.opens) {
            text.classList.add("clio-balloon__text--opens");
            text.addEventListener("click", function () {
                closeBalloon();
                if (typeof settings.opens === "function") {
                    settings.opens();
                } else {
                    open();
                }
            });
        }

        balloonElement = element;
        balloonMs = settings.ms > 0 ? settings.ms : BALLOON_MS;
        balloonAnchor = anchorElement;
        balloonOnClose = typeof settings.onClose === "function" ? settings.onClose : null;
        holdWhileUsed(element);
        document.addEventListener("keydown", onBalloonKey);
        startBalloonTimer();
        // The words once the live region exists, then placed again for their size
        balloonFill = setTimeout(function () {
            if (balloonElement === element) {
                text.textContent = words;
                place();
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

    // Set by start(): the panel, a line in the log, the welcome, and what the memory says of the visit
    let panelElement = null;
    let lineInLog = null;
    let showWelcome = null;
    let showWhisper = null;
    let countsVisits = null;
    let busyNow = null;
    let askAboutNow = null;

    function panelRect() {
        if (!panelElement || panelElement.hidden) {
            return null;
        }
        const rect = panelElement.getBoundingClientRect();
        return {left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom, width: rect.width,
            height: rect.height};
    }

    function sayInLog(id) {
        return lineInLog ? lineInLog(id) : null;
    }

    function welcome(place, onClose) {
        return showWelcome ? showWelcome(place, onClose) : null;
    }

    function whisper(place, onClose, ms) {
        return showWhisper ? showWhisper(place, onClose, ms) : null;
    }

    function firstVisit() {
        return countsVisits ? countsVisits() <= 1 : true;
    }

    // Whether a question or a trigger turn is on its way to Clio now (a restored panel's may be, before the owl starts)
    function busy() {
        return busyNow ? busyNow() : false;
    }

    // Opens the chat about what the visitor is reading (story 16.7, see the top of this file)
    function askAbout(about) {
        return askAboutNow ? askAboutNow(about) : false;
    }

    // Set by start() from the chat's state: the page Clio was taking the visitor to when the last page left, if any
    let arrivingTo = null;

    function arriving() {
        const target = arrivingTo;
        arrivingTo = null;
        if (typeof target !== "string") {
            return false;
        }
        try {
            return bare(new URL(target, window.location.origin).pathname) === bare(window.location.pathname);
        } catch (error) {
            return false;
        }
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
        arriving: arriving,
        panelRect: panelRect,
        sayInLog: sayInLog,
        welcome: welcome,
        whisper: whisper,
        firstVisit: firstVisit,
        asleep: asleep,
        busy: busy,
        askAbout: askAbout,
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

        const panel = root.querySelector(".clio__panel");
        const log = root.querySelector(".clio__log");
        const form = root.querySelector(".clio__form");
        const input = root.querySelector(".clio__input");
        const send = root.querySelector(".clio__send");
        const status = root.querySelector(".clio__status");
        const welcome = log.querySelector(".clio__message--welcome");
        const suggestions = log.querySelector(".clio__suggestions");
        const contextBox = root.querySelector("[data-clio-context]");
        const contextLabel = root.querySelector("[data-clio-context-label]");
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
        // Set once Clio is taking the visitor to another page: nothing more is sent from this one
        let departing = false;
        let leaveTimer = null;
        // Read once, and never kept past this load
        if (state.arriving !== undefined) {
            arrivingTo = state.arriving;
            delete state.arriving;
            save();
        }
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

        // Clio's memory between visits (see the top of this file). memory is the record in local storage, null while
        // "Remember me" is unchecked; visit is this tab's mark of the visit: whether the returning-visitor hint is
        // still to be sent.
        const menu = root.querySelector("[data-clio-menu]");
        const menuButton = root.querySelector("[data-clio-menu-button]");
        const memoryBox = root.querySelector("[data-clio-memory]");
        const memoryWorks = Boolean(memoryBox) && storageWorks();
        let memory = null;
        // The record's id as this tab last read or wrote it: another tab may change it in the meantime
        let memoryId = null;
        // visit.welcome: the welcome still to be shown or carried in this visit, if any
        let visit = {hint: false, welcome: null};
        // Only the visit's first page shows it in a balloon
        let welcomeHere = false;
        // Whether this page load started a new visit
        let visitStartsHere = false;

        function storageWorks() {
            try {
                localStorage.getItem(MEMORY_KEY);
                sessionStorage.getItem(VISIT_KEY);
                return true;
            } catch (error) {
                return false;
            }
        }

        // The record as it was saved, or null if there is none or it is not one of ours
        function readMemory() {
            try {
                const saved = JSON.parse(localStorage.getItem(MEMORY_KEY));
                const id = saved ? saved.conversationId : undefined;
                if (
                    (id === null || typeof id === "string")
                    && Number.isInteger(saved.visits) && saved.visits >= 1
                    && typeof saved.last === "string" && Number.isFinite(Date.parse(saved.last))
                ) {
                    const record = {conversationId: id, visits: saved.visits, last: saved.last};
                    // The visit (by its number) whose one unasked message was said, if it was (FR90)
                    if (Number.isInteger(saved.spoke)) {
                        record.spoke = saved.spoke;
                    }
                    return record;
                }
            } catch (error) {
                // Nothing readable: as if there were no record
            }
            return null;
        }

        // Exactly these keys, nothing else: never the messages or the events. spoke only once the visit spoke.
        function saveMemory() {
            writeMemory(memory);
        }

        function writeMemory(record) {
            if (!record) {
                return;
            }
            const kept = {conversationId: record.conversationId, visits: record.visits, last: record.last};
            if (Number.isInteger(record.spoke)) {
                kept.spoke = record.spoke;
            }
            try {
                localStorage.setItem(MEMORY_KEY, JSON.stringify(kept));
            } catch (error) {
                // Not remembered on the next visit, which is all
            }
        }

        function readVisit() {
            try {
                const saved = JSON.parse(sessionStorage.getItem(VISIT_KEY));
                if (saved && typeof saved === "object") {
                    const welcome = typeof saved.welcome === "string" ? saved.welcome : null;
                    return {hint: saved.hint === true, welcome: welcome};
                }
            } catch (error) {
                // Not marked
            }
            return null;
        }

        function saveVisit() {
            try {
                sessionStorage.setItem(VISIT_KEY, JSON.stringify(visit));
            } catch (error) {
                // The next page will count as the same visit anyway, by the time since last
            }
        }

        // The balloon for a returning visit with a remembered conversation, by the time away and the visit's number
        function welcomeFor(last, now, visits) {
            if (new Date(last).toDateString() === new Date(now).toDateString()) {
                return "welcome-same-day";
            }
            if (now - last > LONG_ABSENCE_MS) {
                return "welcome-long-absence";
            }
            return WELCOME_VISITS.includes(visits) ? "welcome-visit-" + visits : null;
        }

        // On each page load: a new visit counts, and last moves to now. The same visit is a load less than 30
        // minutes after last; a tab already marked only keeps its mark, so a tab left open for
        // hours counts a new visit too. A last in the future (a clock put back) is a new visit.
        function startVisit() {
            const now = Date.now();
            const marked = readVisit();
            memory = readMemory();
            if (marked) {
                visit = marked;
            }
            if (memory) {
                const last = Date.parse(memory.last);
                const away = now - last;
                const newVisit = !(away >= 0 && away < VISIT_GAP_MS);
                if (newVisit) {
                    visit.hint = false;
                    visit.welcome = null;
                    if (memory.conversationId && away > MEMORY_EXPIRES_MS) {
                        visit.welcome = EXPIRED_ID;
                        memory.conversationId = null;
                        memory.visits = 1;
                    } else {
                        memory.visits += 1;
                        if (memory.conversationId) {
                            visit.welcome = welcomeFor(last, now, memory.visits);
                            visit.hint = true;
                        }
                    }
                    // A new visit may speak unasked again, once
                    spoke(false);
                    delete memory.spoke;
                    welcomeHere = Boolean(visit.welcome);
                    visitStartsHere = true;
                }
                // A new tab or a new visit carries on the remembered conversation
                if (!marked || newVisit) {
                    state.conversationId = memory.conversationId;
                    save();
                }
                memory.last = new Date(now).toISOString();
                memoryId = memory.conversationId;
                saveMemory();
            }
            saveVisit();
        }

        // The box says whether there is a record, as it is now: another tab may have checked or unchecked it
        function showMemory() {
            memory = readMemory();
            memoryId = memory ? memory.conversationId : null;
            memoryBox.checked = Boolean(memory);
        }

        // Checked: a record from another tab stays as it is; else this visit is the first, and the conversation so far
        // moves into it. A browser that refuses to keep it leaves the box unchecked.
        function rememberMe() {
            const stored = readMemory();
            if (stored) {
                memory = stored;
            } else {
                memory = {conversationId: state.conversationId, visits: 1, last: new Date().toISOString()};
                // The visit's message, if it was said in this tab, now counts for its other tabs too
                if (spokeHere()) {
                    memory.spoke = 1;
                }
                saveMemory();
                memory = readMemory();
            }
            memoryId = memory ? memory.conversationId : null;
            memoryBox.checked = Boolean(memory);
        }

        // Unchecked: the record goes, and with it the returning-visitor hint; the chat goes on in session storage
        function forgetMe() {
            try {
                localStorage.removeItem(MEMORY_KEY);
            } catch (error) {
                // Nothing to remove from storage the browser refuses
            }
            memory = null;
            memoryId = null;
            visit.hint = false;
            visit.welcome = null;
            saveVisit();
            memoryBox.checked = Boolean(readMemory());
        }

        // Whether the visit's unasked message was shown or carried (FR90: per visit, not per tab). This tab marks it in
        // session storage; with "Remember me", the record marks it too (spoke: the visit's number), so the visit's
        // other tabs know. Without memory a tab is the visit. spoke(false) clears this tab's mark for a new visit
        // (startVisit drops the record's).
        function hasSpoken() {
            return spokeHere() || spokeElsewhere();
        }

        function spokeHere() {
            try {
                return sessionStorage.getItem(SPOKE_KEY) !== null;
            } catch (error) {
                return true;
            }
        }

        // Said in another tab of this visit: the record's mark, and not this tab's
        function spokeElsewhere() {
            const stored = memoryWorks ? readMemory() : null;
            return Boolean(stored) && stored.spoke === stored.visits && !spokeHere();
        }

        function spoke(done) {
            try {
                if (done === false) {
                    sessionStorage.removeItem(SPOKE_KEY);
                } else {
                    sessionStorage.setItem(SPOKE_KEY, "1");
                }
            } catch (error) {
                // Without session storage there is no welcome at all
            }
            // Only into a record that is there: without "Remember me", nothing goes to local storage (only a click may
            // write there, story 15.7)
            const stored = done !== false && memoryWorks ? readMemory() : null;
            if (stored) {
                stored.spoke = stored.visits;
                writeMemory(stored);
                if (memory) {
                    memory.spoke = stored.spoke;
                }
            }
        }

        // The welcome is no longer pending: shown or carried (said is true), or let go
        function settleWelcome(said) {
            visit.welcome = null;
            welcomeHere = false;
            saveVisit();
            if (said) {
                spoke(true);
            }
        }

        // The return welcome in a balloon by the owl (clio.welcome): only on the visit's first page, with the panel
        // closed, its phrase in the catalog and nothing said unasked yet
        function welcomeBalloon(place, onClose) {
            const id = visit.welcome;
            if (!id || !welcomeHere || !panel.hidden || hasSpoken() || phrase(id) === null) {
                return null;
            }
            const words = balloon(id, null, {place: place, onClose: onClose, opens: true});
            if (words === null) {
                return false;
            }
            settleWelcome(true);
            return words;
        }

        // §9.2: the whisper, by the owl (clio.whisper): one of the catalog's lines, with the panel closed and nothing
        // said unasked yet in the visit; shown, it is the visit's message. Its words open the chat with a trigger turn.
        function whisperBalloon(place, onClose, ms) {
            const lines = ids("").filter(function (id) {
                return WHISPER_LINE.test(id);
            });
            // Not while a question could not be sent (a 429's wait, Clio off, a turn on its way): its click would open
            // the chat without the trigger turn, and spend the visit's message
            if (!lines.length || phrase(WHISPER_TRIGGER) === null || !panel.hidden || hasSpoken() || asleep()
                || send.disabled) {
                return null;
            }
            // Never over a balloon the visitor just caused (the theme protest): the next scroll stop tries again
            if (balloonElement) {
                return false;
            }
            const id = lines[Math.floor(Math.random() * lines.length)];
            // By the owl: a focus inside it goes back to her when it closes
            const words = balloon(id, document.querySelector("[data-clio-owl]"), {
                place: place,
                onClose: onClose,
                ms: ms,
                line: true,
                opens: function () {
                    trigger(WHISPER_TRIGGER);
                },
            });
            if (words !== null) {
                // The visit's one message (FR90): no welcome after it, nor the returning-visitor turn when the chat
                // opens
                visit.hint = false;
                settleWelcome(true);
            }
            return words;
        }

        // The visits "Remember me" counts, 0 without it
        function visits() {
            const stored = memoryWorks ? readMemory() : null;
            return stored ? stored.visits : 0;
        }

        // What each request tells Clio about memory: "on" with a record, "declined" once the visitor said no to her
        // offer in this tab, else "off"; null (left out of the request) when the browser keeps nothing
        function memoryState() {
            if (!memoryWorks) {
                return null;
            }
            if (readMemory()) {
                return "on";
            }
            try {
                return sessionStorage.getItem(DECLINED_KEY) !== null ? "declined" : "off";
            } catch (error) {
                return null;
            }
        }

        function setDeclined(declined) {
            try {
                if (declined) {
                    sessionStorage.setItem(DECLINED_KEY, "1");
                } else {
                    sessionStorage.removeItem(DECLINED_KEY);
                }
            } catch (error) {
                // Not kept: the next request says "off" again, and Clio may offer once more
            }
        }

        // Clio's offer goes from every answer that carried it, in the log and in session storage
        function dropOffers() {
            let dropped = false;
            state.messages.forEach(function (message) {
                if (message.offer) {
                    delete message.offer;
                    dropped = true;
                }
            });
            if (dropped) {
                save();
            }
            log.querySelectorAll(".clio__offer").forEach(function (offer) {
                offer.remove();
            });
        }

        // The offer only stands while memory is off: checked, declined or impossible, it goes
        function settleOffers() {
            if (memoryState() !== "off") {
                dropOffers();
            }
        }

        // The server's offer line, as plain text: a string of reasonable length, or null (also when left out)
        function offerLine(line) {
            if (typeof line !== "string") {
                return null;
            }
            const trimmed = line.trim();
            return trimmed && trimmed.length <= 400 ? trimmed : null;
        }

        // The offer's two buttons: "Remember me" does what checking the box does; × says no for this tab. Either way
        // the offer goes and the focus goes to the field
        function acceptOffer() {
            rememberMe();
            setDeclined(false);
            dropOffers();
            // Only when the browser kept it: a refused write leaves memory off, and the box unchecked
            if (memoryState() === "on") {
                add({from: "memory", text: text.textRemembered});
            }
            input.focus();
        }

        function declineOffer() {
            setDeclined(true);
            dropOffers();
            input.focus();
        }

        // The offer under an answer: Clio's line, when the server sent one, then the two buttons
        function offerElement(line) {
            const offer = document.createElement("span");
            offer.className = "clio__offer";
            if (line) {
                const words = document.createElement("span");
                words.className = "clio__offer-line";
                words.textContent = line;
                offer.append(words);
            }
            const buttons = document.createElement("span");
            buttons.className = "clio__offer-buttons";
            const accept = document.createElement("button");
            accept.type = "button";
            accept.className = "clio__offer-accept";
            accept.textContent = text.textRemember;
            accept.addEventListener("click", acceptOffer);
            const decline = document.createElement("button");
            decline.type = "button";
            decline.className = "clio__offer-decline";
            decline.textContent = "×";
            decline.setAttribute("aria-label", text.textNoThanks);
            decline.title = text.textNoThanks;
            decline.addEventListener("click", declineOffer);
            buttons.append(accept, decline);
            offer.append(buttons);
            return offer;
        }

        // Drops the remembered conversation; the counter and the date stay, as the record now stands
        function forgetConversation() {
            const stored = readMemory();
            memory = stored;
            if (stored) {
                stored.conversationId = null;
                memoryId = null;
                saveMemory();
            }
        }

        if (memoryWorks) {
            startVisit();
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
            } else if (message.from === "user" || message.from === "stage" || message.from === "memory") {
                element.textContent = message.text;
                // What the question was about (story 16.7): only its label is kept
                if (message.from === "user" && typeof message.about === "string" && message.about) {
                    const about = document.createElement("span");
                    about.className = "clio__about";
                    about.textContent = message.about;
                    element.prepend(about);
                }
            } else {
                // Clio's answers, and her lines from the catalog ("line": the owl's cycles, no question behind them)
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
            if (message.offer) {
                // The line, or true for an offer that came without one
                element.append(offerElement(typeof message.offer === "string" ? message.offer : null));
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

        // What opens the chat and says whether it is open: the owl and the error pages' "Ask Clio"
        function openers() {
            return Array.from(document.querySelectorAll("[data-clio-owl], [data-clio-open]"));
        }

        // The owl, when she is on the page to take the focus back
        function owlInView() {
            const owl = document.querySelector("[data-clio-owl]");
            return owl && !owl.hidden && !asleep() ? owl : null;
        }

        // What had the focus when the visitor opened the chat, to give it back when there is no owl
        let opener = null;

        // Set while start() restores a panel left open in the tab
        let restoring = false;

        function announce(name, detail) {
            document.dispatchEvent(new CustomEvent("clio:" + name, {detail: detail || {}}));
        }

        function setOpen(open, focus) {
            closeMenu(false);
            const was = !panel.hidden;
            if (open && !was && document.activeElement && document.activeElement !== document.body
                && !panel.contains(document.activeElement)) {
                opener = document.activeElement;
            }
            panel.hidden = !open;
            openers().forEach(function (button) {
                button.setAttribute("aria-expanded", String(open));
            });
            state.open = open;
            save();
            if (open) {
                log.scrollTop = log.scrollHeight;
                if (focus) {
                    input.focus();
                }
            } else if (focus) {
                // Never an owl sent to sleep
                const usable = opener && opener.isConnected && !opener.hidden && !opener.matches("[data-clio-owl]");
                const back = owlInView() || (usable ? opener : null) || document.querySelector("[data-clio-open]");
                if (back) {
                    back.focus();
                }
            }
            if (open !== was) {
                if (open && restoring && visitStartsHere) {
                    // Restored with the page on a new visit: the conversation carries the welcome once the catalog
                    // is in
                    if (visit.hint || visit.welcome) {
                        ready.then(function () {
                            carryWelcome(true);
                        });
                    }
                } else if (open && visit.welcome && !hasSpoken() && visit.welcome === EXPIRED_ID) {
                    // Without the catalog's line yet, the expired notice waits for it
                    if (phrase(EXPIRED_ID) === null) {
                        ready.then(function () {
                            carryWelcome(false);
                        });
                    } else {
                        carryWelcome(false);
                    }
                } else if (open && visit.welcome) {
                    // The welcome never stays out once the chat is open: the conversation carries it or it goes
                    settleWelcome(false);
                }
                announce(open ? "open" : "close");
            }
        }

        // §9.1: with the panel open, the conversation carries the welcome. On a restored panel (restored), the
        // returning-visitor turn, as openByVisitor sends it but leaving the focus where it is; else memory-expired as
        // a line in the log, which stays pending without the catalog's line; any other welcome goes unsaid. Closed
        // meanwhile, it stays pending for the owl or the next opening.
        function carryWelcome(restored) {
            if (panel.hidden || departing) {
                return;
            }
            if (restored && visit.hint) {
                memory = memoryWorks ? readMemory() : null;
                if (memory && state.conversationId && triggerTurn(RETURNING_ID, false)) {
                    // The turn used up the hint and marked the visit spoken: the welcome was said with it
                    if (visit.welcome) {
                        settleWelcome(true);
                    }
                    return;
                }
            }
            if (visit.welcome === EXPIRED_ID && !hasSpoken()) {
                if (sayInLog(EXPIRED_ID) !== null) {
                    settleWelcome(true);
                }
            } else if (visit.welcome) {
                settleWelcome(false);
            }
        }

        function updateSend() {
            const waiting = state.waitUntil > Date.now();
            send.disabled = sending || off || waiting || departing;
            input.disabled = off || departing;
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

        // A turn is {message} (a question) or {trigger} (something the visitor did, such as poking the owl). about is
        // what the visitor is reading ({section, fragment}): only a question carries it. withContext in the result
        // says whether this request did.
        async function ask(turn, about) {
            const controller = new AbortController();
            const timeout = setTimeout(function () {
                controller.abort();
            }, TIMEOUT_MS);
            const body = Object.assign({}, turn, {
                page_language: text.language,
                conversation_id: state.conversationId,
            }, pageContext());
            const withContext = typeof turn.message === "string" && addContext(body, about);
            // Whether the visitor is remembered, said no, or neither; left out when the browser keeps nothing
            const memoryNow = memoryState();
            if (memoryNow) {
                body.memory = memoryNow;
            }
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
                // Any answer, even a refusal, ends them; only a request that never got one keeps them for the next,
                // and so does a 400 to a context, which is sent again at once without it
                if (carried.length && !(response.status === 400 && withContext)) {
                    state.events = state.events.filter(function (event) {
                        return !carried.includes(event);
                    });
                    save();
                }
                const data = await response.json().catch(function () {
                    return null;
                });
                return {status: response.status, data: data, retryAfter: response.headers.get("Retry-After"),
                    withContext: withContext};
            } catch (error) {
                return {status: 0, data: null, retryAfter: null, withContext: withContext};
            } finally {
                clearTimeout(timeout);
            }
        }

        function wordsIn(words) {
            return words.trim().split(/\s+/).length;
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
            // The reading context goes with this question only
            const about = context;
            setContext(null);
            add(about ? {from: "user", text: question, about: about.label} : {from: "user", text: question});
            await sendTurn({message: question}, undefined, about);
        }

        // A trigger turn: it needs the page's path, and goes only when a question could. It focuses the field, unless
        // focus is false
        function triggerTurn(id, focus) {
            setOpen(true, focus !== false);
            if (typeof id !== "string" || !EVENT_ID.test(id) || !pagePath() || send.disabled) {
                return false;
            }
            // The catalog's line for what the visitor did stands where their message would; none without the catalog
            const stage = phrase(id);
            if (stage !== null) {
                add({from: "stage", text: stage});
            }
            sendTurn({trigger: id}, focus);
            return true;
        }

        // The field has the focus after the answer, unless focus is false (a turn the visitor did not start here).
        // about: what a question is about, if anything (story 16.7)
        async function sendTurn(turn, focus, about) {
            // Any turn sent first uses up the returning-visitor hint: Clio adds it after the answer, so it is the
            // visit's message and no welcome follows
            if (visit.hint) {
                visit.hint = false;
                saveVisit();
                spoke(true);
            }
            thinking(true);
            announce("request");

            const sentId = state.conversationId;
            let reply = await ask(turn, about);
            // Clio refused what the visitor was reading (a 400): the question once more, without it
            if (reply.status === 400 && reply.withContext) {
                reply = await ask(turn, null);
            }
            thinking(false);
            // Unanswered, the question's context waits again for the visitor's next try, unless a new one came
            if (reply.status !== 200 && about && !context) {
                setContext(about);
            }

            const data = reply.data;
            // Always keep the id of the last answer: Clio opens a new conversation when it doesn't know the one sent
            if (data && typeof data.conversation_id === "string") {
                state.conversationId = data.conversation_id;
            }
            // The visitor asked Clio to forget them, and she did: the id goes, and the next visit is the first again
            const forgotten = Boolean(data && data.forgotten === true);
            if (forgotten) {
                state.conversationId = null;
                save();
            }
            // Forgetting turns memory off (FR83): the record goes, counter and date with it, and so does a "no"
            if (forgotten && memoryWorks) {
                forgetMe();
                setDeclined(false);
            }
            // The record as it is now, which another tab may have changed since this one read it
            memory = memoryWorks ? readMemory() : null;
            if (memory) {
                if (memory.conversationId === memoryId || state.conversationId !== sentId) {
                    // Only over the id this tab knew, unless this turn started a new conversation: an id another
                    // tab dropped stays dropped
                    memory.conversationId = state.conversationId;
                }
                if (reply.status === 200) {
                    memory.last = new Date().toISOString();
                }
                memoryId = memory.conversationId;
                saveMemory();
            }
            // The tab title's first step continues the latest answer, in the language it was given in, or nothing
            if (reply.status === 200) {
                const line = data ? tabTitle(data.absence_line) : null;
                state.absence = line ? {line: line, language: text.language} : null;
                save();
            }

            if (reply.status === 200 && hasAnswer(data)) {
                // "answered", and also "budget_reached", whose fixed text sends to the contact form
                const answer = {from: "clio", text: data.answer, sources: cleanSources(data.sources, text.language)};
                // Clio offers to remember the visitor, in her words; the buttons under them, only while memory is off
                settleOffers();
                if (data.memory_offer === true && data.reason === "answered" && !forgotten && memoryState() === "off") {
                    // Only the latest answer carries it. The line is the server's, a short string or nothing
                    dropOffers();
                    answer.offer = offerLine(data.memory_offer_line) || true;
                }
                add(answer);
                announce("answer", {words: wordsIn(data.answer)});
                if (data.reason === "disabled") {
                    off = true;
                }
                const target = data.reason === "answered" ? navigationTarget(data.navigation) : null;
                if (target) {
                    leaveFor(target);
                }
            } else if (reply.status === 429 && hasAnswer(data)) {
                add({from: "notice", text: data.answer});
                announce("answer", {words: wordsIn(data.answer)});
                const seconds = parseInt(reply.retryAfter, 10);
                waitFor(Number.isFinite(seconds) && seconds > 0 ? seconds : 60);
            } else {
                // 400, 413, 502, 503, 504, a timeout or no network: a quiet failure that leaves the contact form
                add({from: "error"});
                announce("error");
            }
            updateSend();
            if (!input.disabled && focus !== false) {
                input.focus();
            }
        }

        // Opening the chat, as the visitor does it: on a returning visit, the first time, with a remembered
        // conversation and nothing sent yet, it also tells Clio they are back. Only opens when that can't be sent. The
        // record is read again first: another tab may have unchecked "Remember me" since this page loaded.
        function openByVisitor() {
            if (visit.hint && panel.hidden) {
                memory = memoryWorks ? readMemory() : null;
                // Another tab of the visit already said its one message (a whisper there): no turn here either. This
                // tab's own welcome balloon leaves the hint: the turn continues it in the conversation (§9.1).
                if (spokeElsewhere()) {
                    visit.hint = false;
                    saveVisit();
                }
            }
            if (visit.hint && memory && state.conversationId && panel.hidden) {
                // The returning-visitor turn says the welcome inside the conversation: it counts as said
                if (visit.welcome && !hasSpoken()) {
                    settleWelcome(true);
                }
                triggerTurn(RETURNING_ID);
            } else {
                setOpen(true, true);
            }
        }

        // The answer is already in the log and saved; the chat stays open for the next page
        function leaveFor(target) {
            departing = true;
            state.arriving = target;
            setOpen(true, false);
            updateSend();
            document.dispatchEvent(new CustomEvent("clio:leaving", {detail: {path: target}}));
            const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
            leaveTimer = setTimeout(function () {
                // Closed during the pause: still open on the next page
                setOpen(true, false);
                window.location.assign(target);
            }, still ? LEAVING_STILL_MS : LEAVING_MS);
        }

        // What the visitor is reading (story 16.7, see the top of this file): pending until the next question, the ×,
        // "New conversation" or leaving the page; shown above the field, which it describes while it is there
        let context = null;
        // The last question askAbout suggested in the field
        let suggested = null;

        function setContext(next) {
            context = next;
            if (!contextBox || !contextLabel) {
                return;
            }
            contextBox.hidden = !next;
            contextLabel.textContent = next ? next.label : "";
            if (next) {
                input.setAttribute("aria-describedby", contextLabel.id);
            } else {
                input.removeAttribute("aria-describedby");
            }
        }

        // "about: the case's title", or "about: “the start of the quote…”"
        function contextLabelFor(section, fragment) {
            const shown = fragment ? "“" + cut(fragment.replace(/\s+/g, " "), MAX_QUOTE) + "”" : section;
            return (text.textAbout || "about:") + " " + shown;
        }

        // The request's section and fragment, within Clio's caps: the fragment gets what the message, the page's
        // title and the section leave of VISITOR_TEXT_MAX_CHARS. True if any went in.
        function addContext(body, about) {
            if (!about) {
                return false;
            }
            let used = charCount(body.message) + charCount(body.page_title || "");
            let added = false;
            if (about.section) {
                body.section = about.section;
                used += charCount(about.section);
                added = true;
            }
            const room = Math.min(MAX_FRAGMENT, MAX_VISITOR_TEXT - used);
            if (about.fragment && room > 1) {
                body.fragment = cut(about.fragment, room);
                added = true;
            }
            return added;
        }

        askAboutNow = function (about) {
            if (departing || !about || typeof about !== "object" || !contextBox) {
                return false;
            }
            const section = cleanSection(about.section);
            const fragment = cleanFragment(about.fragment);
            if (!section && !fragment) {
                return false;
            }
            setContext({section: section, fragment: fragment, label: contextLabelFor(section, fragment)});
            // The panel's own opening (clio:open), never the returning-visitor turn
            setOpen(true, true);
            const question = typeof about.question === "string" ? about.question.trim().slice(0, MAX_LENGTH) : "";
            // Never over what the visitor typed: only an empty field, or one still holding the last suggestion
            if (question && !input.disabled && (input.value.trim() === "" || input.value === suggested)) {
                input.value = question;
                suggested = question;
                input.focus();
                input.select();
            }
            return true;
        };

        const contextDrop = root.querySelector("[data-clio-context-drop]");
        if (contextDrop) {
            contextDrop.addEventListener("click", function () {
                setContext(null);
                input.focus();
            });
        }

        openChat = openByVisitor;
        sendTrigger = triggerTurn;
        panelElement = panel;
        lineInLog = function (id) {
            const line = phrase(id);
            if (line === null) {
                return null;
            }
            add({from: "line", text: line});
            note(id);
            return line;
        };
        showWelcome = welcomeBalloon;
        showWhisper = whisperBalloon;
        countsVisits = visits;
        busyNow = function () {
            return sending;
        };

        root.querySelector("[data-clio-close]").addEventListener("click", function () {
            setOpen(false, true);
        });

        // The ⋯ menu: Escape or a click outside closes it before anything else, and the focus goes back to ⋯ if it
        // was in the menu
        function menuOpen() {
            return !menu.hidden;
        }

        function closeMenu(focus) {
            if (!menuOpen()) {
                return;
            }
            const inside = menu.contains(document.activeElement);
            menu.hidden = true;
            menuButton.setAttribute("aria-expanded", "false");
            if (focus || inside) {
                menuButton.focus();
            }
        }

        function openMenu() {
            if (memoryWorks) {
                showMemory();
                settleOffers();
            }
            menu.hidden = false;
            menuButton.setAttribute("aria-expanded", "true");
        }

        menuButton.addEventListener("click", function () {
            if (menuOpen()) {
                closeMenu(true);
            } else {
                openMenu();
            }
        });

        // Tabbing out of the menu closes it, and the focus goes on where the visitor sent it
        menu.addEventListener("focusout", function (event) {
            const next = event.relatedTarget;
            if (next && !menu.contains(next) && !menuButton.contains(next)) {
                closeMenu(false);
            }
        });

        document.addEventListener("pointerdown", function (event) {
            if (menuOpen() && !menu.contains(event.target) && !menuButton.contains(event.target)) {
                closeMenu(false);
            }
        });

        if (memoryWorks) {
            memoryBox.addEventListener("change", function () {
                if (memoryBox.checked) {
                    rememberMe();
                } else {
                    forgetMe();
                }
                // The box is the visitor's answer either way: on or off, never "declined"
                setDeclined(false);
                settleOffers();
            });
        } else {
            // Nothing could be remembered: no box to promise it
            const memoryRow = root.querySelector("[data-clio-memory-row]");
            if (memoryRow) {
                memoryRow.remove();
            }
        }

        // §10.3: no shortcuts to announce while she sleeps
        function quietShortcuts() {
            openers().forEach(function (button) {
                button.removeAttribute("aria-keyshortcuts");
            });
        }

        const sleepItem = root.querySelector("[data-clio-sleep]");
        if (sleepItem) {
            sleepItem.addEventListener("click", function () {
                asleepHere = true;
                try {
                    sessionStorage.setItem(ASLEEP_KEY, "1");
                } catch (error) {
                    // Asleep on this page only
                }
                quietShortcuts();
                closeBalloon();
                announce("sleep");
                setOpen(false, true);
                // No owl to take the focus back, nor anything else: the page's content, where it is
                if (panel.contains(document.activeElement) || document.activeElement === document.body) {
                    const main = document.querySelector("main[tabindex]");
                    if (main) {
                        main.focus({preventScroll: true});
                    }
                }
            });
        }
        if (asleep()) {
            quietShortcuts();
        }

        root.querySelector("[data-clio-reset]").addEventListener("click", function () {
            closeMenu(false);
            // Not while leaving: the next page continues this conversation
            if (departing) {
                return;
            }
            state.conversationId = null;
            state.messages = [];
            state.absence = null;
            save();
            forgetConversation();
            setContext(null);
            render();
            input.focus();
        });

        panel.addEventListener("keydown", function (event) {
            if (event.key !== "Escape") {
                return;
            }
            event.preventDefault();
            if (menuOpen()) {
                closeMenu(true);
            } else {
                setOpen(false, true);
            }
        });

        // A field, where / and ? are typed, not shortcuts
        function typing(element) {
            return Boolean(element) && (element.isContentEditable
                || /^(?:INPUT|TEXTAREA|SELECT)$/.test(element.tagName));
        }

        // The key, by its code, that opened the chat and is still down: its repeats type nothing in the field
        let heldKey = null;

        // The keyboard's way in: / or ? opens the chat and its field (a first interaction, like the owl's click, but
        // without her trigger), once however long the key is held; Escape outside the panel, with no balloon to close
        // first, closes it, unless the visitor is typing in a field of the page
        document.addEventListener("keydown", function (event) {
            // A modal dialog has the keyboard: the chat stays as it is behind it
            if (event.defaultPrevented || event.isComposing || document.querySelector("dialog:modal")) {
                return;
            }
            // Asleep, the keys are the page's again
            const shortcut = (event.key === "/" || event.key === "?") && !event.ctrlKey && !event.altKey
                && !event.metaKey && !asleep();
            const inField = typing(event.target) || typing(document.activeElement);
            if (!event.repeat) {
                heldKey = null;
            }
            if (shortcut && event.repeat) {
                if (event.code === heldKey) {
                    event.preventDefault();
                }
            } else if (shortcut && !inField) {
                event.preventDefault();
                heldKey = event.code;
                openByVisitor();
            } else if (event.key === "Escape" && !panel.hidden && !balloonElement && !departing && !inField) {
                setOpen(false, true);
            }
        });
        document.addEventListener("keyup", function (event) {
            if (event.code === heldKey) {
                heldKey = null;
            }
        });
        // Its keyup may never come here (the window lost the focus meanwhile)
        window.addEventListener("blur", function () {
            heldKey = null;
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
            button.addEventListener("click", openByVisitor);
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
            clearTimeout(leaveTimer);
            // What the visitor was reading stays with the page they read it on
            setContext(null);
            leaving = true;
            stopTab();
        });
        window.addEventListener("pageshow", function (event) {
            leaving = false;
            stopTab();
            // Sent to sleep on another page of this tab meanwhile: the shortcuts are off here too
            if (asleep()) {
                quietShortcuts();
            }
            // Back to this page from the history's cache, after Clio took the visitor away: the field works again
            if (event.persisted && departing) {
                departing = false;
                delete state.arriving;
                save();
                updateSend();
            }
        });

        // An offer left from another page goes if memory is no longer off (another tab may have checked the box)
        settleOffers();
        render();
        scheduleEndOfWait();
        restoring = true;
        setOpen(Boolean(state.open), false);
        restoring = false;
        // Wired: the owl may show herself (static/js/clio-owl.js)
        root.setAttribute("data-started", "");
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
