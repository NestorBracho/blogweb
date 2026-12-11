// Clio's owl (templates/lib/_clio_owl.html, FR67, FR85, FR86, FR87, FR90, NFR27, NFR28): the chat's only way in, and
// Clio herself on the page. docs/design/clio-owl-experience.md is the specification; the section numbers below are its
// own. She shows once the chat works (clio.js marks its root data-started), so without JavaScript or without Clio there
// is no owl. Loaded with defer after clio.js and clio-sprite.js, so window.clio is there.
//
// Where she sits (§4), decided at load and again on resize, from the page's content column, never from fixed widths:
//
//   - rail, beside the content when its left margin holds her: at scale 2 when content_left ≥ 16 + 96 + 16, at scale 1
//     when it is ≥ 16 + 48 + 16 (1392 and 1296 px wide today), 16 px from the edge, at the height --owl-y;
//   - fixed, when the margin is narrower: scale 1, bottom left, 16 px in;
//   - phone, 576 px wide or less, or a touch screen without hover: scale 1, bottom left, 8 px in.
//
// A change of mode moves her without a flight.
//
// On the rail she follows the page's sections (§4.2). Its stops are the elements marked data-clio-stop (with a value,
// the element's descendants that match it are stops too: data-clio-stop="h2"), or, on a page with none marked, its
// main > section and main h2; stops less than 24 px apart are one (a row of cards). When the scrolling stops, the
// current stop is the last one whose top is above the reading line (35 % down the view, sliding down to the bottom
// over the page's last screen of scrolling, so the last sections get their turn); when it changes she flies
// beside its top, or to the rail's top when the section began above it, to the nearest place there that the collision
// rule leaves free (within one owl height), and only when that place is 24 px or more from her. No free place: she
// stays. A place that stops being free under her (the page moved) sends her to the nearest free one, else off the left
// edge until one appears. Not while the panel is open, and not with reduced motion: then she stays where she was put.
// A flight lasts 250 ms + 0.5 ms per px, at most 700 ms (--owl-flight), takeoff ("despegue", 90 ms) and landing
// ("aterrizaje", 120 ms) included.
//
// On the fixed and phone perches she never follows sections, and ducks (§4.3): while a clickable element is under her
// perch she slides down out of the view (150 ms, or at once with reduced motion), and back once it is clear. It is
// checked while scrolling (at most every 100 ms), at each scroll stop and on resize. Never while she has the focus.
//
// Her states (§5), one at a time, by priority: hidden (sent to sleep, ducked), flying, thinking or writing, a cycle (a
// click) or the welcome, looking or tilting, sleeping, "posada". A state asked for below the current one is ignored.
// Every reaction is silent and short and ends in her resting animation: "pensar" while Clio thinks (from clio:request
// to the answer or the error), "escribir" while the answer lands (clamp(80 ms × its words, 1.2 s, 4 s), cut short by
// typing, sending, closing the chat or a click on her), "dormida" asleep, else "posada".
//
//   - Looks: the pointer rests 150 ms on a case card, a link, a button or the main call to action, or the keyboard
//     focuses one: "mira-derecha" or "mira-izquierda" toward it, while hovered or focused and at most 3 s, then
//     "mira-vuelta" 300 ms after it is left. Phones: only the focus.
//   - Tilts: the same case block (a case page) or case card (elsewhere) holds the reading line for 10 s with less than
//     100 px of scrolling: "curiosa", once per block, at most once a minute. Also on an error from Clio.
//   - Sleeps: 60 s without input with the chat closed, or a tab hidden for 60 s: "dormirse" then "dormida"; any input
//     wakes her ("despertar"), and the next minute without input puts her to sleep again.
// A turn already on its way when she starts (clio.busy(): a restored panel's returning-visitor turn) has her thinking.
//
// Sprites still to be drawn (§11.3) are not waited for: an animation the sheet lacks plays its stand-in (FALLBACKS),
// while data-animation names the state, so a new export needs no change here. With reduced motion a loop shows its
// first frame and anything else its last ("curiosa" its tilted frame).
//
// The panel comes out of her (§8): it opens beside her, at the first of four places (her side at the bottom, her side
// at the top, the far side at the bottom, the far side at the top) that fits in the window and doesn't cover the
// page's main call to action ([data-main-cta]) while it is in view; when none does, the far side at the bottom. She
// hops onto its top edge, at its left corner, and back to her perch when it closes. At each scroll stop and on resize
// the place is tested again; the panel moves at once and she hops with it. On a phone (480 px or less) the panel takes
// the screen and she waits, hidden, at her perch.
//
// Clicks (§7.1). The first on a page opens the chat with the trigger turn "owl-first-click" (Clio busy, waiting or
// off: it only opens, and the next is still the first). After it, a click with the chat closed opens it; with it
// open, the clicks run cycles of three, n = 1 to 4: A says "owl-cycle-n" as a line of Clio's in the log (cycle 4 also
// turns her around), B plays her animation "ciclo{n}", C hops her to the panel's other corner. Cycle 5's click says
// "owl-cycle-5" and flies her off the panel to her perch, where she stays for the page view: from then on a click
// opens the chat or, open, focuses its field. The count lives in the page only: a reload starts over.
//
// Until the first interaction of a first visit (§7.3), "> ask" sits under her feet: gone for the session once the chat
// opens in any way. A tooltip (§7.4), after 400 ms of hover or at once on keyboard focus, says "ask Clio / press /";
// a flight hides it, and she shows it again where she lands while she has the keyboard's focus (as after Escape closes
// the chat and gives her the focus).
// On the first page of a returning visit (§9.1), 1.5 s after she lands, she shows Clio's welcome in a balloon by her
// (clio.welcome) and plays "tu-ficha" while it is up; with no free place for it she waits for a scroll stop with one,
// for 20 s at most. The collision rule (§6: nothing of hers covers a clickable element or text being read) is checked
// when the label, the tooltip and the welcome are placed, and for her own box as above.
//
// The whisper (§9.2, FR90, FR91): once the visitor reached the end of a case, 1.2 s after that scroll stop, a line of
// Clio's in a one-line balloon by her (clio.whisper), placed as the welcome is; she looks toward the case
// ("mira-derecha") while it is up and rests when it goes, after 6 s (held while hovered or focused), on its ×, on
// Escape, or with a flight. The end of a case: on a case page, the last case block's bottom above the reading line; on
// a page of case cards (the home), a card's bottom inside the view and above the reading line. Only with the panel
// closed, her awake, landed and in view, never on a phone, and on a first visit only once the visitor scrolled the page
// themselves (a scroll after their wheel, touch, key or pointer on this page, not the browser restoring it). With no
// room for it, it is not shown and the next scroll stop at the end of a case tries again; so too while another balloon
// is up (one the visitor caused, as the theme protest). Below her, it goes under "> ask", never over it. clio.js keeps
// it to one unasked message per visit, and offers it only while a question could be sent.
//
// "Send Clio to sleep" (§10.3, the chat's ⋯ menu, clio.js's clio:sleep): she plays "dormirse" where she is and is
// hidden until the tab closes (on the panel's edge she goes at once, as the panel does); clio.asleep() keeps her
// hidden on the next pages of the session.
//
// With prefers-reduced-motion, read at each move, she never flies: what answers the visitor (the chat opening and
// closing, the cycles, the lantern) makes her disappear and appear at the new place, and on the rail she does not
// follow the reading at all (above). A click never moves the focus, except one that opens the chat.
//
// When Clio takes the visitor to another page (the "clio:leaving" event of clio.js, FR74), she flies off with her
// lantern ("vuelo-farol") to the perch "away", off the screen at the top right; on the next page, clio.arriving() tells
// the owl to come in from there with it and land at her place on that page. With reduced motion she just disappears,
// and appears at the next page's place.
(function () {
    "use strict";

    // §14.5: the owl's timings, in one place. The welcome's 8 s is BALLOON_MS in clio.js, every balloon's; the
    // whisper's 6 s goes from here to clio.whisper.
    const TIMINGS = Object.freeze({
        sleepMs: 60000,
        tiltMs: 10000,
        tiltAgainMs: 60000,
        lookMs: 3000,
        lookDelayMs: 150,
        lookBackMs: 300,
        whisperMs: 6000,
        whisperDelayMs: 1200,
        welcomeDelayMs: 1500,
        welcomeTriesMs: 20000,
        tooltipDelayMs: 400,
        flightBaseMs: 250,
        flightPerPxMs: 0.5,
        flightMaxMs: 700,
        takeoffMs: 90,
        landingMs: 120,
        writeWordMs: 80,
        writeMinMs: 1200,
        writeMaxMs: 4000,
        duckCheckMs: 100,
        resizeMs: 150,
        scrollStopMs: 180,
    });

    // How long a reaction lasts when the sheet doesn't have its animation yet (§5.1, §11.2)
    const REACTION_MS = Object.freeze({
        despegue: 90,
        aterrizaje: 120,
        "mira-derecha": 80,
        "mira-izquierda": 80,
        "mira-vuelta": 80,
        curiosa: 1600,
        dormirse: 600,
        despertar: 450,
    });

    // §11.3: what plays until Nestor's new sprites are in the sheet, an animation or a frame of the existing ones
    const FALLBACKS = Object.freeze({
        despegue: {animation: "vuelo"},
        aterrizaje: {animation: "vuelo"},
        "mira-derecha": {animation: "posada"},
        "mira-izquierda": {animation: "posada"},
        "mira-vuelta": {animation: "posada"},
        curiosa: {animation: "ciclo3"},
        dormirse: {frame: "ahuecada"},
        dormida: {frame: "ahuecada"},
        despertar: {animation: "posada"},
        pensar: {frame: "ladeada"},
        escribir: {frame: "ala"},
    });

    // §11.2: with reduced motion, the frame a state shows when its animation's last one isn't it
    const STILL_FRAMES = Object.freeze({curiosa: "ladeada"});

    // Her cell and where she sits, in px (§3.2, §8): the pose fills the top of the 48×64 cell, her feet at row 40
    const CELL_W = 48;
    const CELL_H = 64;
    const FEET = 40;
    // §6: her box is the pose down to her feet, 41 rows, and 8 px all round
    const POSE_ROWS = 41;
    const BOX_PAD = 8;
    const EDGE = 16;
    const PHONE_EDGE = 8;
    // §14.3: the gap between her and the content, the one constant the rail's thresholds come from
    const CONTENT_GAP = 16;
    const PHONE_MAX = 576;
    const PANEL_PHONE_MAX = 480;
    const PANEL_EDGE = 16;
    const PANEL_CORNER = 8;
    const HEADER_GAP = 12;
    // §4.2: the reading line, stops that count as one, and the shortest flight along the rail
    const READING_LINE = 0.35;
    const STOP_MERGE = 24;
    const MIN_FLIGHT = 24;
    const SEARCH_STEP = 8;
    // §5.1: a tilt needs the visitor to stay within this much scrolling
    const TILT_SCROLL = 100;
    const BALLOON_GAP = 8;
    const BALLOON_MAX = 320;
    // Narrower than this, the welcome may reach over the page where the collision rule lets it (§9.1)
    const BALLOON_COMFORT = 232;
    const BALLOON_MIN = 96;
    const TOOLTIP_EDGE = 8;
    const CYCLES = 4;
    const CYCLE_MS = 1600;
    const LABEL_KEY = "clio-asked";

    // The collision rule (§6): what she, her label, her tooltip and her balloons never cover
    const CLICKABLE = "a[href], button, input, select, textarea, summary, label, [role=button], [role=link], "
        + "[role=tab], [tabindex]:not([tabindex='-1']), [contenteditable]:not([contenteditable='false']), "
        + "[data-clio-avoid]";
    const TEXT = "p, li, h1, h2, h3, h4, h5, h6, dt, dd, blockquote, pre, figcaption, td, th";
    const GRID = 8;
    // §5.1, state 2: what she looks toward
    const LOOKABLE = "a[href], button, .case-card, [data-main-cta]";

    // §5.2: the priorities, 1 the highest
    const HIDDEN = 1;
    const FLYING = 2;
    const TALKING = 3;
    const ANSWERING = 4;
    const REACTING = 5;
    const SLEEPING = 6;
    const RESTING = 7;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const coarse = window.matchMedia("(hover: none) and (pointer: coarse)");

    function viewportWidth() {
        return document.documentElement.clientWidth;
    }

    // The content column's left edge (§3.1): the first .container's, inside its padding; null without one
    function contentLeft() {
        const container = document.querySelector("main .container") || document.querySelector(".container");
        if (!container) {
            return null;
        }
        const padding = parseFloat(window.getComputedStyle(container).paddingLeft) || 0;
        return container.getBoundingClientRect().left + padding;
    }

    // §4.1: the mode and the scale for the page as it is now
    function decideMode() {
        if (viewportWidth() <= PHONE_MAX || coarse.matches) {
            return {mode: "phone", scale: 1};
        }
        const left = contentLeft();
        if (left !== null && left >= EDGE + CELL_W * 2 + CONTENT_GAP) {
            return {mode: "rail", scale: 2};
        }
        if (left !== null && left >= EDGE + CELL_W + CONTENT_GAP) {
            return {mode: "rail", scale: 1};
        }
        return {mode: "fixed", scale: 1};
    }

    function intersects(a, b) {
        return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
    }

    function inViewport(rect) {
        return rect.left >= 0 && rect.top >= 0 && rect.right <= viewportWidth() && rect.bottom <= window.innerHeight;
    }

    // Clio's own elements are never obstacles to her
    function ours(element) {
        return Boolean(element.closest("[data-clio], [data-clio-owl], [data-clio-owl-tooltip]"));
    }

    // Whether the point falls in one of the text block's line boxes, measured once per block per check
    function onTextLine(block, x, y, lines) {
        if (!lines.has(block)) {
            const range = document.createRange();
            range.selectNodeContents(block);
            lines.set(block, Array.from(range.getClientRects()));
        }
        return lines.get(block).some(function (line) {
            return x >= line.left && x <= line.right && y >= line.top && y <= line.bottom;
        });
    }

    // §6: a box is free when no point of an 8 px grid over it has a clickable element first under it, nor, in the
    // central band of the view (25 % to 75 % of its height), a line of text (unless options.text is false: the fixed
    // perches, where nobody reads); nor any of the rectangles to avoid (Clio's open panel)
    // options.lines shares the line boxes measured across one search (freeRailY), where nothing moves in between
    function isFree(box, avoid, options) {
        const text = !options || options.text !== false;
        const height = window.innerHeight;
        const top = height * 0.25;
        const bottom = height * 0.75;
        if ((avoid || []).some(function (rect) {
            return rect && intersects(box, rect);
        })) {
            return false;
        }
        const lines = (options && options.lines) || new Map();
        for (let y = box.top + GRID / 2; y < box.bottom; y += GRID) {
            for (let x = box.left + GRID / 2; x < box.right; x += GRID) {
                const first = document.elementsFromPoint(x, y).find(function (element) {
                    return !ours(element);
                });
                if (!first) {
                    continue;
                }
                if (first.closest(CLICKABLE)) {
                    return false;
                }
                const block = text && y >= top && y <= bottom ? first.closest(TEXT) : null;
                if (block && onTextLine(block, x, y, lines)) {
                    return false;
                }
            }
        }
        return true;
    }

    // §4.2: the page's stops, top to bottom, as they are in the view now; stops closer than 24 px are one
    function stops() {
        const marked = Array.from(document.querySelectorAll("[data-clio-stop]"));
        let elements = [];
        if (marked.length) {
            marked.forEach(function (element) {
                elements.push(element);
                const inside = element.getAttribute("data-clio-stop");
                if (inside) {
                    try {
                        elements = elements.concat(Array.from(element.querySelectorAll(inside)));
                    } catch (error) {
                        // Not a selector: the element alone
                    }
                }
            });
        } else {
            elements = Array.from(document.querySelectorAll("main > section, main h2"));
        }
        const placed = elements.filter(function (element) {
            return element.getClientRects().length > 0;
        }).map(function (element) {
            return {element: element, top: element.getBoundingClientRect().top};
        }).sort(function (a, b) {
            return a.top - b.top;
        });
        const merged = [];
        placed.forEach(function (stop) {
            const last = merged[merged.length - 1];
            if (!last || stop.top - last.top >= STOP_MERGE) {
                merged.push(stop);
            }
        });
        return merged;
    }

    // §4.2: the reading line, 35 % down the view; over the page's last screen of scrolling it slides down to the
    // view's bottom, so the last sections, which never reach 35 %, have their turn too
    function readingLine() {
        const height = window.innerHeight;
        const base = height * READING_LINE;
        const slide = height - base;
        const left = document.documentElement.scrollHeight - height - window.scrollY;
        return left >= slide ? base : base + slide - Math.max(0, left);
    }

    // The last stop whose top is above the reading line, or null
    function currentStop() {
        const line = readingLine();
        let current = null;
        stops().forEach(function (stop) {
            if (stop.top <= line) {
                current = stop;
            }
        });
        return current;
    }

    function start() {
        const owl = document.querySelector("[data-clio-owl]");
        const root = document.querySelector("[data-clio]");
        // The chat didn't start (no fetch, an error): no owl either
        if (!owl || !window.clio || !root || !root.hasAttribute("data-started")) {
            return;
        }
        const clio = window.clio;
        // Sent to sleep earlier in this session (§10.3): no owl until the tab closes
        if (clio.asleep()) {
            return;
        }
        const panel = document.getElementById("clio-panel");
        const label = owl.querySelector("[data-clio-owl-label]");
        const tooltip = document.querySelector("[data-clio-owl-tooltip]");
        const input = document.getElementById("clio-input");

        let layout = decideMode();
        // The clicks so far: whether the first one was sent, the cycle steps since, and cycle 5 done
        let firstDone = false;
        let step = 0;
        let offPanel = false;
        // The panel's corner she sits on
        let corner = "left";
        let flightTimers = [];
        let pendingLanding = null;
        // Off to another page with Clio, or sent to sleep for the session
        let gone = false;
        let asleep = false;
        // The label (§7.3), gone for the session at the first interaction or on a visit "Remember me" counts again
        let labelGone = labelSeen() || !clio.firstVisit();
        // The welcome waiting for a scroll stop with room for it, until the deadline (§9.1)
        let welcomeWaiting = false;
        let welcomeDeadline = 0;
        // §5: the reaction under way (null: none), and the two states the chat sets
        let mood = null;
        let moodTimer = null;
        // A turn already on its way when she starts (a restored panel's returning-visitor turn): she thinks
        let thinking = typeof clio.busy === "function" && clio.busy();
        let writing = false;
        let writeTimer = null;
        // Out of the view, as the collision rule asks (§4.3, §6)
        let ducked = false;
        // The rail's current stop, by its element (§4.2)
        let railStop = null;
        // The state she shows, as data-animation names it
        let shown = owl.dataset.animation || "posada";
        // §9.2: the whisper waiting for its 1.2 s, and whether the visitor scrolled this page themselves
        let whisperTimer = null;
        let visitorInput = false;
        let visitorScrolled = false;

        function sprite() {
            return owl.clioSprite || null;
        }

        function active() {
            return !gone && !asleep;
        }

        function still() {
            return reducedMotion.matches;
        }

        function scale() {
            return layout.scale;
        }

        // §11.3: the state's animation, or its stand-in while the sheet lacks it; data-animation names the state.
        // Before her sprite sheet is in, the sprite starts with what is named on her.
        function perform(name) {
            shown = name;
            const sheet = sprite();
            if (!sheet) {
                owl.dataset.animation = name;
                return;
            }
            const stillFrame = still() ? STILL_FRAMES[name] : null;
            if (stillFrame && sheet.frames[stillFrame]) {
                sheet.stop();
                sheet.show(stillFrame);
            } else if (sheet.animations[name]) {
                sheet.play(name);
                return;
            } else {
                const fallback = FALLBACKS[name] || {animation: "posada"};
                if (fallback.frame && sheet.frames[fallback.frame]) {
                    sheet.stop();
                    sheet.show(fallback.frame);
                } else {
                    sheet.play(fallback.animation || "posada");
                }
            }
            owl.dataset.animation = name;
        }

        // How long a reaction plays: the sheet's frames but the last, which stays; or the design's time without it
        function animationMs(name) {
            const sheet = sprite();
            const animation = sheet ? sheet.animations[name] : null;
            if (animation && !animation.loop) {
                const total = animation.frames.slice(0, -1).reduce(function (sum, frame, index) {
                    return sum + ((Array.isArray(animation.ms) ? animation.ms[index] : animation.ms) || 0);
                }, 0);
                if (total > 0) {
                    return total;
                }
            }
            return REACTION_MS[name] || 0;
        }

        owl.addEventListener("clio-sprite:ready", function () {
            perform(shown);
        });

        // §5.2: the priority of what she is doing now
        function level() {
            if (asleep || ducked) {
                return HIDDEN;
            }
            if (pendingLanding) {
                return FLYING;
            }
            if (thinking || writing) {
                return TALKING;
            }
            if (mood === "cycle" || mood === "welcome" || mood === "whisper") {
                return ANSWERING;
            }
            if (mood === "looking" || mood === "tilting") {
                return REACTING;
            }
            if (mood) {
                return SLEEPING;
            }
            return RESTING;
        }

        // A state of this priority may start now (the same priority replaces the one under way)
        function mayReact(priority) {
            return active() && !owl.hidden && priority <= level();
        }

        // Where every reaction ends: thinking, writing, asleep or "posada"
        function resting() {
            if (thinking) {
                return "pensar";
            }
            if (writing) {
                return "escribir";
            }
            return mood === "sleeping" ? "dormida" : "posada";
        }

        function settle() {
            if (!pendingLanding && active()) {
                perform(resting());
            }
        }

        // A reaction for ms, then after() (by default: back to resting); 0 lasts until something ends it
        function setMood(name, ms, after) {
            window.clearTimeout(moodTimer);
            mood = name;
            if (ms > 0) {
                moodTimer = window.setTimeout(function () {
                    mood = null;
                    if (after) {
                        after();
                    } else {
                        settle();
                    }
                }, ms);
            }
        }

        function endMood() {
            window.clearTimeout(moodTimer);
            mood = null;
        }

        function panelOpen() {
            return clio.panelRect() !== null;
        }

        // On a phone the open panel takes the screen, and she waits at her perch, hidden by the stylesheet
        function panelTakesScreen() {
            return viewportWidth() <= PANEL_PHONE_MAX;
        }

        // §3.3: the rail's top, under the header while it is in view, and its bottom
        function railTop() {
            const header = document.querySelector(".site-header");
            const bottom = header ? header.getBoundingClientRect().bottom : 0;
            return Math.max(EDGE, Math.round(bottom + HEADER_GAP));
        }

        function railBottom() {
            return Math.max(railTop(), window.innerHeight - EDGE - CELL_H * scale());
        }

        // §6: her box at (x, y), the top of her cell
        function boxAt(x, y) {
            const s = scale();
            return {
                left: x - BOX_PAD,
                top: y - BOX_PAD,
                right: x + CELL_W * s + BOX_PAD,
                bottom: y + POSE_ROWS * s + BOX_PAD,
            };
        }

        // The top left of her cell at a place, in the viewport
        function coordinates(place) {
            const s = scale();
            const gap = layout.mode === "phone" ? PHONE_EDGE : EDGE;
            if (place.perch === "panel") {
                return {x: place.x, y: place.y};
            }
            if (place.perch === "rail") {
                return {x: EDGE, y: place.y};
            }
            if (place.perch === "away") {
                return {x: viewportWidth() + gap, y: -gap - CELL_H * s};
            }
            return {x: gap, y: window.innerHeight - gap - CELL_H * s};
        }

        // §4.2, §6: from y, the nearest free place on the rail within one owl height, or null
        function freeRailY(y) {
            const top = railTop();
            const bottom = railBottom();
            const reach = CELL_H * scale();
            const avoid = [clio.panelRect()];
            // The text's line boxes, measured once for the whole search
            const options = {lines: new Map()};
            for (let distance = 0; distance <= reach; distance += SEARCH_STEP) {
                const candidates = distance === 0 ? [y] : [y + distance, y - distance];
                for (const candidate of candidates) {
                    if (candidate >= top && candidate <= bottom && isFree(boxAt(EDGE, candidate), avoid, options)) {
                        return candidate;
                    }
                }
            }
            return null;
        }

        // §4.2: beside the stop's top, or at the rail's top when the section began above it
        function railTargetY(stop) {
            const y = stop ? Math.round(stop.top) : railTop();
            return Math.min(Math.max(y, railTop()), railBottom());
        }

        // Her place on the rail now: the current stop's, re-evaluated
        function railPlace() {
            const stop = currentStop();
            railStop = stop ? stop.element : null;
            const wanted = railTargetY(stop);
            const free = freeRailY(wanted);
            return {perch: "rail", y: free === null ? wanted : free};
        }

        // Where she belongs now: on the open panel's corner, or at her perch
        function target() {
            const rect = clio.panelRect();
            if (rect && !offPanel && !panelTakesScreen()) {
                const s = scale();
                const x = corner === "right" ? rect.right - PANEL_CORNER - CELL_W * s : rect.left + PANEL_CORNER;
                return {perch: "panel", x: Math.round(x), y: Math.round(rect.top - FEET * s)};
            }
            return layout.mode === "rail" ? railPlace() : {perch: "low"};
        }

        function railY() {
            return parseFloat(owl.style.getPropertyValue("--owl-y"));
        }

        function at(place) {
            if (owl.dataset.perch !== place.perch) {
                return false;
            }
            if (place.perch === "panel") {
                return owl.style.getPropertyValue("--owl-x") === place.x + "px" && railY() === place.y;
            }
            return place.perch !== "rail" || railY() === place.y;
        }

        // A click during a flight lands her first, so what it plays isn't undone by the landing
        // A flight cut short by a new move or a click: she is there at once, and the caller goes on from there
        function landNow() {
            if (pendingLanding) {
                pendingLanding(true);
            }
        }

        function clearFlight() {
            flightTimers.forEach(window.clearTimeout);
            flightTimers = [];
        }

        // §4.3: out of the view while her place is taken, below it on the fixed perches, off the left on the rail
        function setDucked(on) {
            if (ducked === on) {
                return;
            }
            ducked = on;
            owl.toggleAttribute("data-ducked", on);
            if (on) {
                // Nothing of hers stays behind, and a reaction ends there
                clio.closeBalloon();
                hideTooltip();
                if (mood && mood !== "sleeping") {
                    endMood();
                    perform(resting());
                }
            }
        }

        // To another place: flying (with the animation flight, "vuelo" between takeoff and landing by default), or,
        // with reduced motion or when asked (a change of mode), from one place to the other at once. landed runs once
        // she is there.
        function moveTo(place, landed, options) {
            const settings = options || {};
            if (at(place) && !settings.flight) {
                // Already there, but an instant move still leaves her still, as one to a new place would
                if (settings.instant) {
                    owl.classList.add("clio-owl--still");
                }
                if (place.perch !== "low") {
                    setDucked(false);
                }
                if (landed) {
                    landed();
                }
                return;
            }
            landNow();
            // A balloon by her would stay behind
            clio.closeBalloon();
            hideTooltip();
            const instant = still() || Boolean(settings.instant);
            owl.classList.toggle("clio-owl--still", instant);
            // From her place, not from where ducking slid her
            const from = owl.getBoundingClientRect();
            const shift = ducked ? new DOMMatrixReadOnly(getComputedStyle(owl).transform) : new DOMMatrixReadOnly();
            const to = coordinates(place);
            const ms = Math.round(Math.min(TIMINGS.flightMaxMs, TIMINGS.flightBaseMs
                + TIMINGS.flightPerPxMs * Math.hypot(to.x - (from.left - shift.e), to.y - (from.top - shift.f))));
            function land(forced) {
                clearFlight();
                pendingLanding = null;
                settle();
                if (owl.matches(":focus-visible")) {
                    showTooltip();
                }
                if (landed) {
                    landed();
                }
                if (!forced) {
                    afterLanding();
                }
            }
            owl.style.setProperty("--owl-flight", ms + "ms");
            if (place.perch === "panel") {
                owl.style.setProperty("--owl-x", place.x + "px");
            }
            if (place.perch === "panel" || place.perch === "rail") {
                owl.style.setProperty("--owl-y", place.y + "px");
            }
            owl.dataset.perch = place.perch;
            setDucked(false);
            if (instant) {
                land();
                return;
            }
            // A flight is above every reaction but the visitor's own and the chat's
            if (mood && mood !== "sleeping") {
                endMood();
            }
            pendingLanding = land;
            if (settings.flight) {
                perform(settings.flight);
            } else {
                perform("despegue");
                flightTimers.push(window.setTimeout(function () {
                    perform("vuelo");
                }, TIMINGS.takeoffMs));
                flightTimers.push(window.setTimeout(function () {
                    perform("aterrizaje");
                }, ms - TIMINGS.landingMs));
            }
            flightTimers.push(window.setTimeout(land, ms));
        }

        // Where she landed must be free too (§6); a welcome that waited for her goes on
        function afterLanding() {
            if (!active()) {
                return;
            }
            if (owl.dataset.perch === "rail") {
                // A scroll stop during the flight was not followed (§5.2): the rail again, which falls back to
                // keeping her place free
                updateRail();
            } else {
                checkDuck();
            }
            updateLabel();
            if (welcomeWaiting && Date.now() < welcomeDeadline) {
                tryWelcome();
            }
        }

        // §4.2: at a scroll stop, the current stop; a new one with a free place 24 px or more away is a flight
        function updateRail() {
            if (!active() || layout.mode !== "rail" || panelOpen() || pendingLanding) {
                return;
            }
            const stop = currentStop();
            const element = stop ? stop.element : null;
            if (element === railStop || still()) {
                // Within a section she stays, as she does with reduced motion, unless the page moved under her
                keepRailFree();
                return;
            }
            const y = freeRailY(railTargetY(stop));
            if (y === null) {
                // No room: she stays, and the next scroll stop tries again
                keepRailFree();
                return;
            }
            railStop = element;
            if (owl.dataset.perch !== "rail" || ducked || Math.abs(y - railY()) >= MIN_FLIGHT) {
                moveTo({perch: "rail", y: y});
            }
        }

        // §6: where she sits on the rail stopped being free: the nearest free place, else off the left edge
        function keepRailFree() {
            if (!active() || owl.dataset.perch !== "rail" || pendingLanding) {
                return;
            }
            const y = railY();
            // Never while she has the focus, which must stay in view
            if (document.activeElement === owl || isFree(boxAt(EDGE, y), [clio.panelRect()])) {
                setDucked(false);
                return;
            }
            const near = freeRailY(y);
            if (near === null) {
                setDucked(true);
            } else {
                moveTo({perch: "rail", y: near});
            }
        }

        // §4.3: on the fixed and phone perches, out of the way of a clickable element under her; never while she has
        // the focus, which must stay in view
        function checkDuck() {
            if (!active() || owl.hidden || pendingLanding || owl.dataset.perch !== "low") {
                return;
            }
            if (document.activeElement === owl) {
                setDucked(false);
                return;
            }
            const place = coordinates({perch: "low"});
            setDucked(!isFree(boxAt(place.x, place.y), [], {text: false}));
        }

        // §4.1: her mode and scale on the page, and the room the panel leaves above itself for her
        function applyLayout() {
            owl.dataset.mode = layout.mode;
            owl.dataset.scale = String(layout.scale);
            if (panel) {
                panel.style.setProperty("--clio-owl-room", (FEET * layout.scale) + "px");
            }
        }

        // §8: the page's main call to action, while it is in view
        function mainCta() {
            const cta = document.querySelector("[data-main-cta]");
            if (!cta || cta.getClientRects().length === 0) {
                return null;
            }
            const rect = cta.getBoundingClientRect();
            const view = {left: 0, top: 0, right: viewportWidth(), bottom: window.innerHeight};
            return rect.width > 0 && intersects(rect, view) ? rect : null;
        }

        // §8: the first place that fits and leaves the main call to action uncovered, her room above the panel
        // included; else the far side at the bottom
        function placePanel() {
            if (!panel || panel.hidden) {
                return;
            }
            if (panelTakesScreen()) {
                delete panel.dataset.place;
                return;
            }
            const width = panel.offsetWidth;
            const height = panel.offsetHeight;
            const room = FEET * scale();
            const bottomTop = window.innerHeight - PANEL_EDGE - height;
            const topTop = railTop() + room;
            const far = viewportWidth() - PANEL_EDGE - width;
            const cta = mainCta();
            const candidates = [
                {place: "1", left: PANEL_EDGE, top: bottomTop},
                {place: "2", left: PANEL_EDGE, top: topTop},
                {place: "3", left: far, top: bottomTop},
                {place: "4", left: far, top: topTop},
            ];
            const chosen = candidates.find(function (candidate) {
                const box = {
                    left: candidate.left,
                    top: candidate.top - room,
                    right: candidate.left + width,
                    bottom: candidate.top + height,
                };
                const fits = box.left >= 0 && box.top >= 0 && box.bottom <= window.innerHeight - PANEL_EDGE
                    && box.right <= viewportWidth();
                return fits && !(cta && intersects(box, cta));
            }) || candidates[2];
            panel.style.setProperty("--clio-panel-top", topTop + "px");
            panel.dataset.place = chosen.place;
        }

        // Her place again after something moved: the panel, the mode, the window
        function resettle(instant) {
            placePanel();
            moveTo(target(), null, {instant: instant});
        }

        // §7.3: "> ask" under her feet, from her first appearance in a first visit's session until its first
        // interaction. Without session storage it shows on each page until then.
        function labelSeen() {
            try {
                return sessionStorage.getItem(LABEL_KEY) !== null;
            } catch (error) {
                return false;
            }
        }

        function interacted() {
            labelGone = true;
            try {
                sessionStorage.setItem(LABEL_KEY, "1");
            } catch (error) {
                // Shown again on the next page, which is all
            }
            if (label) {
                label.hidden = true;
            }
        }

        function updateLabel() {
            if (!label) {
                return;
            }
            if (labelGone || owl.hidden || panelOpen() || owl.dataset.perch === "away") {
                label.hidden = true;
                return;
            }
            // Tested like everything of hers: shown only where it covers nothing
            label.hidden = false;
            label.hidden = !isFree(label.getBoundingClientRect());
        }

        // §7.4: the tooltip, above her and left-aligned with her, or below her; only where the rule lets it
        let tooltipTimer = null;

        function hideTooltip() {
            window.clearTimeout(tooltipTimer);
            if (tooltip) {
                tooltip.hidden = true;
            }
        }

        function showTooltip() {
            window.clearTimeout(tooltipTimer);
            if (!tooltip || owl.hidden || pendingLanding || ducked || !active()) {
                return;
            }
            tooltip.style.visibility = "hidden";
            tooltip.hidden = false;
            const box = owl.getBoundingClientRect();
            const width = tooltip.offsetWidth;
            const height = tooltip.offsetHeight;
            const left = Math.max(TOOLTIP_EDGE, Math.min(box.left, viewportWidth() - width - TOOLTIP_EDGE));
            const panelBox = clio.panelRect();
            const top = [box.top - BALLOON_GAP - height, box.bottom + BALLOON_GAP].find(function (y) {
                const rect = {left: left, top: y, right: left + width, bottom: y + height};
                return inViewport(rect) && isFree(rect, [panelBox]);
            });
            if (top === undefined) {
                tooltip.hidden = true;
            } else {
                tooltip.style.left = left + "px";
                tooltip.style.top = top + "px";
            }
            tooltip.style.visibility = "";
        }

        owl.addEventListener("mouseenter", function () {
            window.clearTimeout(tooltipTimer);
            tooltipTimer = window.setTimeout(showTooltip, TIMINGS.tooltipDelayMs);
        });
        owl.addEventListener("mouseleave", hideTooltip);
        owl.addEventListener("focus", function () {
            // The focus is never out of view: back from her duck
            setDucked(false);
            if (owl.matches(":focus-visible")) {
                showTooltip();
            }
        });
        owl.addEventListener("blur", function () {
            hideTooltip();
            // Her place may have been taken while the focus kept her in view, on any perch
            checkDuck();
            keepRailFree();
        });
        // Escape dismisses it, except the Escape in the panel that closes the chat and gives her the focus
        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape" && !(panel && panel.contains(event.target))) {
                hideTooltip();
            }
        });

        // §5.1, state 2: she looks toward what the pointer rests on, or the keyboard focuses
        let pointedAt = null;
        let focusedOn = null;
        let lookingAt = null;
        let lookSide = "derecha";
        let lookTimer = null;

        function lookable(element) {
            if (!(element instanceof Element)) {
                return null;
            }
            const found = element.closest(LOOKABLE);
            return found && !ours(found) ? found : null;
        }

        function lookAt(element) {
            if (!element.isConnected || !mayReact(REACTING)) {
                return;
            }
            const rect = element.getBoundingClientRect();
            const box = owl.getBoundingClientRect();
            lookSide = rect.left + rect.width / 2 > box.left + box.width / 2 ? "derecha" : "izquierda";
            lookingAt = element;
            // At most 3 s, even while it is still pointed at
            setMood("looking", TIMINGS.lookMs, lookBack);
            perform("mira-" + lookSide);
        }

        // Back from the side she looked to ("mira-vuelta" starts on that side's frame), then resting
        function lookBack() {
            lookingAt = null;
            if (!active()) {
                return;
            }
            setMood("looking", animationMs("mira-vuelta"));
            perform("mira-vuelta");
            const sheet = sprite();
            const frame = "mira-" + lookSide + "-a";
            if (sheet && lookSide === "izquierda" && sheet.animations["mira-vuelta"] && sheet.frames[frame]
                && !still()) {
                sheet.stop();
                sheet.show(frame);
            }
        }

        function lookAway(element) {
            if (mood !== "looking" || lookingAt !== element) {
                return;
            }
            window.clearTimeout(moodTimer);
            moodTimer = window.setTimeout(function () {
                mood = null;
                if (lookingAt === element) {
                    lookBack();
                } else {
                    settle();
                }
            }, TIMINGS.lookBackMs);
        }

        document.addEventListener("pointerover", function (event) {
            // Phones have no hover to look toward (§10.1)
            if (event.pointerType === "touch" || layout.mode === "phone") {
                return;
            }
            const element = lookable(event.target);
            if (!element || element === pointedAt) {
                return;
            }
            pointedAt = element;
            window.clearTimeout(lookTimer);
            lookTimer = window.setTimeout(function () {
                if (pointedAt === element) {
                    lookAt(element);
                }
            }, TIMINGS.lookDelayMs);
        });
        document.addEventListener("pointerout", function (event) {
            const element = lookable(event.target);
            if (!element || element !== pointedAt || element.contains(event.relatedTarget)) {
                return;
            }
            pointedAt = null;
            window.clearTimeout(lookTimer);
            if (focusedOn !== element) {
                lookAway(element);
            }
        });
        document.addEventListener("focusin", function (event) {
            const element = lookable(event.target);
            if (element && event.target.matches(":focus-visible")) {
                focusedOn = element;
                lookAt(element);
            }
        });
        document.addEventListener("focusout", function (event) {
            const element = lookable(event.target);
            if (element && element === focusedOn) {
                focusedOn = null;
                if (pointedAt !== element) {
                    lookAway(element);
                }
            }
        });

        // §5.1, state 3: the same case block (a case page) or case card holds the reading line for 10 s
        const tilted = new WeakSet();
        let lastTilt = -Infinity;
        let tiltWatch = null;

        function readBlock() {
            const selector = document.querySelector(".case-block") ? ".case-block" : ".case-card";
            const line = readingLine();
            return Array.from(document.querySelectorAll(selector)).find(function (element) {
                const rect = element.getBoundingClientRect();
                return rect.height > 0 && rect.top <= line && rect.bottom >= line;
            }) || null;
        }

        function watchTilt() {
            if (!active()) {
                return;
            }
            const block = readBlock();
            if (tiltWatch && tiltWatch.element === block && Math.abs(window.scrollY - tiltWatch.y) <= TILT_SCROLL) {
                return;
            }
            if (tiltWatch) {
                window.clearTimeout(tiltWatch.timer);
            }
            tiltWatch = null;
            if (!block || tilted.has(block)) {
                return;
            }
            tiltWatch = {
                element: block,
                y: window.scrollY,
                timer: window.setTimeout(function () {
                    tiltWatch = null;
                    tilt(block);
                }, TIMINGS.tiltMs),
            };
        }

        function tilt(block) {
            if (Date.now() - lastTilt < TIMINGS.tiltAgainMs || !mayReact(REACTING)) {
                return;
            }
            tilted.add(block);
            lastTilt = Date.now();
            curious();
        }

        function curious() {
            setMood("tilting", animationMs("curiosa"));
            perform("curiosa");
        }

        // §5.1, state 4: asleep after 60 s without input with the chat closed; any input wakes her
        let lastInput = Date.now();
        let idleTimer = null;
        let hiddenAt = null;

        function armIdle(ms) {
            window.clearTimeout(idleTimer);
            idleTimer = window.setTimeout(idle, ms);
        }

        function idle() {
            idleTimer = null;
            const left = TIMINGS.sleepMs - (Date.now() - lastInput);
            if (left > 0) {
                armIdle(left);
                return;
            }
            // In a hidden tab nobody sees her fall asleep: coming back decides (below)
            if (!active() || document.visibilityState === "hidden") {
                return;
            }
            if (!fallAsleep(true)) {
                // Busy now (the chat open, a reaction, a flight): a full minute more
                lastInput = Date.now();
                armIdle(TIMINGS.sleepMs);
            }
        }

        // Asleep, through "dormirse" (or at once, for a tab that comes back after a minute away); false if she can't
        function fallAsleep(slowly) {
            if (mood === "sleeping" || mood === "falling") {
                return true;
            }
            if (panelOpen() || thinking || writing || !mayReact(SLEEPING) || level() !== RESTING) {
                return false;
            }
            if (!slowly) {
                setMood("sleeping", 0);
                perform("dormida");
                return true;
            }
            setMood("falling", animationMs("dormirse"), function () {
                setMood("sleeping", 0);
                perform("dormida");
            });
            perform("dormirse");
            return true;
        }

        function wake() {
            setMood("waking", animationMs("despertar"));
            perform("despertar");
        }

        function noticeInput() {
            lastInput = Date.now();
            if (active() && (mood === "sleeping" || mood === "falling")) {
                wake();
            }
            // Asleep once, she can fall asleep again: the next minute without input
            if (active() && idleTimer === null) {
                armIdle(TIMINGS.sleepMs);
            }
        }

        ["pointermove", "pointerdown", "wheel", "scroll", "keydown", "touchstart"].forEach(function (name) {
            window.addEventListener(name, noticeInput, {capture: true, passive: true});
        });
        document.addEventListener("visibilitychange", function () {
            if (document.visibilityState === "hidden") {
                hiddenAt = Date.now();
                return;
            }
            // A tab hidden for a minute or more comes back with her asleep
            if (hiddenAt !== null && Date.now() - hiddenAt >= TIMINGS.sleepMs && active()) {
                fallAsleep(false);
            }
            hiddenAt = null;
            armIdle(0);
        });

        // §5.1, states 5 and 6: thinking while Clio is asked, writing while her answer lands
        function stopWriting() {
            window.clearTimeout(writeTimer);
            if (writing) {
                writing = false;
                settle();
            }
        }

        document.addEventListener("clio:request", function () {
            if (!active()) {
                return;
            }
            window.clearTimeout(writeTimer);
            writing = false;
            thinking = true;
            // Above every reaction and sleep: they end
            endMood();
            settle();
        });
        document.addEventListener("clio:answer", function (event) {
            if (!active()) {
                return;
            }
            const words = event.detail && Number.isFinite(event.detail.words) ? event.detail.words : 0;
            thinking = false;
            writing = true;
            window.clearTimeout(writeTimer);
            writeTimer = window.setTimeout(stopWriting, Math.min(TIMINGS.writeMaxMs,
                Math.max(TIMINGS.writeMinMs, TIMINGS.writeWordMs * words)));
            settle();
        });
        document.addEventListener("clio:error", function () {
            if (!active()) {
                return;
            }
            thinking = false;
            stopWriting();
            if (mayReact(REACTING)) {
                curious();
            } else {
                settle();
            }
        });
        if (input) {
            // The visitor types: her writing is done
            input.addEventListener("input", stopWriting);
        }

        function cycleClick() {
            // Steps 0, 1, 2 are cycle 1's A, B, C, and so on
            const cycle = Math.floor(step / 3) + 1;
            const part = step % 3;
            step += 1;
            if (cycle > CYCLES) {
                offPanel = true;
                clio.sayInLog("owl-cycle-5");
                moveTo(target());
                return;
            }
            if (part === 0) {
                if (cycle === CYCLES && sprite() && mayReact(ANSWERING)) {
                    endMood();
                    sprite().stop();
                    sprite().show("espaldas");
                }
                clio.sayInLog("owl-cycle-" + cycle);
            } else if (part === 1) {
                if (mayReact(ANSWERING)) {
                    const name = "ciclo" + cycle;
                    // She stays as the animation ends (turned around after cycle 4), unless the chat needs her
                    // Before the sheet is in, its animation's length isn't known
                    setMood("cycle", animationMs(name) || CYCLE_MS, function () {
                        if (thinking || writing) {
                            settle();
                        }
                    });
                    perform(name);
                }
            } else {
                corner = corner === "left" ? "right" : "left";
                moveTo(target());
            }
        }

        owl.addEventListener("click", function () {
            if (!active()) {
                return;
            }
            landNow();
            hideTooltip();
            // A click on her ends her writing
            stopWriting();
            if (!firstDone) {
                // Only opened (Clio busy, waiting or off): the first click is still to come
                firstDone = clio.trigger("owl-first-click");
                return;
            }
            if (offPanel || !panelOpen()) {
                clio.open();
                return;
            }
            cycleClick();
        });

        // The panel opens and closes: she hops onto it, and back to her perch
        document.addEventListener("clio:open", function () {
            if (!active()) {
                return;
            }
            interacted();
            hideTooltip();
            welcomeWaiting = false;
            window.clearTimeout(whisperTimer);
            // In the conversation she doesn't sleep
            if (mood === "sleeping" || mood === "falling") {
                wake();
            }
            // Each opening starts her at the panel's left corner, unless cycle 5 took her off it
            if (!offPanel) {
                corner = "left";
            }
            resettle(false);
        });
        document.addEventListener("clio:close", function () {
            if (!active()) {
                return;
            }
            // Closing ends her writing
            stopWriting();
            moveTo(target());
        });

        // Asleep from now on, with nothing of hers left running or shown but herself
        function quiet() {
            asleep = true;
            clearFlight();
            pendingLanding = null;
            endMood();
            thinking = false;
            writing = false;
            window.clearTimeout(writeTimer);
            window.clearTimeout(idleTimer);
            window.clearTimeout(lookTimer);
            if (tiltWatch) {
                window.clearTimeout(tiltWatch.timer);
            }
            welcomeWaiting = false;
            window.clearTimeout(whisperTimer);
            clio.closeBalloon();
            hideTooltip();
            if (label) {
                label.hidden = true;
            }
        }

        // §10.3: sent to sleep for the session. "dormirse" where she is, then hidden; nothing of hers is left.
        document.addEventListener("clio:sleep", function () {
            if (!active()) {
                return;
            }
            quiet();
            function hide() {
                owl.hidden = true;
            }
            // On the panel's edge she would stay over the page as the panel closes: gone at once
            if (still() || owl.hidden || owl.dataset.perch === "panel") {
                hide();
                return;
            }
            // Where she is: no flight
            owl.classList.add("clio-owl--still");
            const sheet = sprite();
            if (sheet && sheet.animations.dormirse) {
                sheet.play("dormirse");
            } else if (sheet && sheet.frames.ahuecada) {
                sheet.stop();
                sheet.show("ahuecada");
            }
            owl.dataset.animation = "dormirse";
            window.setTimeout(hide, animationMs("dormirse"));
        });

        // At each scroll stop: the rail's stop, the panel's place (the main call to action may have come under it),
        // her duck, the label and the waiting welcome
        let scrollTimer = null;
        function scrollStopped() {
            window.clearTimeout(scrollTimer);
            if (!active()) {
                return;
            }
            if (panelOpen()) {
                // The panel may move, and even in the same place its top may change with the header's: she follows,
                // unless cycle 5 took her off it
                placePanel();
                if (!offPanel) {
                    moveTo(target());
                }
            } else {
                updateRail();
            }
            checkDuck();
            watchTilt();
            updateLabel();
            considerWhisper();
            if (welcomeWaiting && !pendingLanding) {
                // Past its 20 s it is dropped, and does not count as the visit's message
                if (Date.now() < welcomeDeadline) {
                    tryWelcome();
                } else {
                    welcomeWaiting = false;
                }
            }
        }

        // While scrolling, at most every 100 ms: the fixed perches' duck and the case being read
        let lastCheck = 0;
        let checkTimer = null;
        function scrollChecks() {
            checkTimer = null;
            lastCheck = Date.now();
            checkDuck();
            watchTilt();
        }
        window.addEventListener("scroll", function () {
            // Moving again: the whisper waits for the next stop
            window.clearTimeout(whisperTimer);
            if (visitorInput) {
                visitorScrolled = true;
            }
            const wait = TIMINGS.duckCheckMs - (Date.now() - lastCheck);
            if (wait <= 0) {
                window.clearTimeout(checkTimer);
                scrollChecks();
            } else if (!checkTimer) {
                checkTimer = window.setTimeout(scrollChecks, wait);
            }
            if (!("onscrollend" in window)) {
                window.clearTimeout(scrollTimer);
                scrollTimer = window.setTimeout(scrollStopped, TIMINGS.scrollStopMs);
            }
        }, {passive: true});
        if ("onscrollend" in window) {
            window.addEventListener("scrollend", scrollStopped);
        }

        // §4.1: on resize, the mode again; a new one moves her without a flight
        let resizeTimer = null;
        window.addEventListener("resize", function () {
            window.clearTimeout(resizeTimer);
            resizeTimer = window.setTimeout(function () {
                if (!active()) {
                    return;
                }
                const next = decideMode();
                const changed = next.mode !== layout.mode || next.scale !== layout.scale;
                layout = next;
                applyLayout();
                resettle(changed);
                // A height alone moves the fixed and phone perches, and what is under them
                checkDuck();
                updateLabel();
            }, TIMINGS.resizeMs);
        });

        // §6: the main column changing size can move the page under her
        const main = document.querySelector("main");
        let mainTimer = null;
        if (main && window.ResizeObserver) {
            new ResizeObserver(function () {
                window.clearTimeout(mainTimer);
                mainTimer = window.setTimeout(function () {
                    keepRailFree();
                    checkDuck();
                }, TIMINGS.resizeMs);
            }).observe(main);
        }

        // §9.1, §9.2: the return welcome and the whisper, in the margin by her (above, else below), as wide as the
        // margin allows; where it is narrow, up to 320 px over the page where the rule lets it. On a fixed perch, above
        // her. Never on a phone.
        function placeByHer(element) {
            // Where she sits, not where she is drawn: just back from a duck she is still sliding in from off the
            // view, and her drawn box would say there is no room
            const seat = coordinates({perch: owl.dataset.perch, y: railY()});
            const feet = seat.y + (FEET + 1) * scale();
            const rail = layout.mode === "rail";
            const margin = (contentLeft() || 0) - 2 * EDGE;
            const widths = rail && margin >= BALLOON_COMFORT ? [Math.min(margin, BALLOON_MAX)] : [BALLOON_MAX];
            if (rail && margin < BALLOON_COMFORT && margin >= BALLOON_MIN) {
                widths.push(margin);
            }
            const panelBox = clio.panelRect();
            // Never over her "> ask" label: below her, it goes under the label (where it is with her seated)
            let labelBox = null;
            if (label && !label.hidden) {
                const drawn = owl.getBoundingClientRect();
                const rect = label.getBoundingClientRect();
                const dx = seat.x - drawn.left;
                const dy = seat.y - drawn.top;
                labelBox = {left: rect.left + dx, top: rect.top + dy, right: rect.right + dx, bottom: rect.bottom + dy};
            }
            const below = labelBox ? Math.max(feet, labelBox.bottom) : feet;
            element.style.position = "fixed";
            element.style.left = seat.x + "px";
            element.style.top = "0px";
            for (const width of widths) {
                element.style.maxWidth = width + "px";
                const height = element.offsetHeight;
                const right = seat.x + element.offsetWidth;
                const above = seat.y - BALLOON_GAP - height;
                const tops = rail ? [above, below + BALLOON_GAP] : [above];
                for (const top of tops) {
                    const rect = {left: seat.x, top: top, right: right, bottom: top + height};
                    if (inViewport(rect) && isFree(rect, [panelBox, labelBox])) {
                        element.style.top = top + "px";
                        return true;
                    }
                }
            }
            return false;
        }

        function tryWelcome() {
            welcomeWaiting = false;
            if (!active() || owl.hidden || layout.mode === "phone" || panelOpen()) {
                return;
            }
            if (ducked) {
                // Out of the view for now: like no room, the next scroll stop where she is back
                welcomeWaiting = Date.now() < welcomeDeadline;
                return;
            }
            const shown = clio.welcome(placeByHer, function () {
                if (mood === "welcome") {
                    mood = null;
                    settle();
                }
            });
            if (typeof shown === "string") {
                setMood("welcome", 0);
                perform("tu-ficha");
            } else if (shown === false && Date.now() < welcomeDeadline) {
                // No room here: the next scroll stop with some, for 20 s at most; then it is dropped
                welcomeWaiting = true;
            }
        }

        function welcomeLater() {
            clio.ready.then(function () {
                window.setTimeout(function () {
                    welcomeDeadline = Date.now() + TIMINGS.welcomeTriesMs;
                    if (pendingLanding) {
                        welcomeWaiting = true;
                    } else {
                        tryWelcome();
                    }
                }, TIMINGS.welcomeDelayMs);
            });
        }

        // §9.2: the end of a case, as the page is now
        function caseEnded() {
            const line = readingLine();
            const blocks = document.querySelectorAll(".case-block");
            if (blocks.length) {
                const last = blocks[blocks.length - 1].getBoundingClientRect();
                return last.height > 0 && last.bottom <= line;
            }
            return Array.from(document.querySelectorAll(".case-card")).some(function (card) {
                const rect = card.getBoundingClientRect();
                return rect.height > 0 && rect.bottom >= 0 && rect.bottom <= line;
            });
        }

        // Everything the whisper needs but clio.js's own checks (the catalog, the panel, the visit's one message). At
        // the scroll stop she may be taking off for the section she reached (flying), since she lands well within the
        // 1.2 s; then she must have landed.
        function mayWhisper(flying) {
            return active() && !owl.hidden && layout.mode !== "phone" && !ducked && (flying || !pendingLanding)
                && !panelOpen()
                && !thinking && !writing && (flying || mayReact(ANSWERING))
                && !["sleeping", "falling", "waking", "cycle", "welcome", "whisper"].includes(mood)
                && (visitorScrolled || !clio.firstVisit()) && caseEnded();
        }

        // At a scroll stop at the end of a case, 1.2 s later, if all still holds
        function considerWhisper() {
            window.clearTimeout(whisperTimer);
            if (mayWhisper(true)) {
                whisperTimer = window.setTimeout(whisperNow, TIMINGS.whisperDelayMs);
            }
        }

        function whisperNow() {
            if (!mayWhisper(false)) {
                return;
            }
            const words = clio.whisper(placeByHer, function () {
                if (mood === "whisper") {
                    mood = null;
                    settle();
                }
            }, TIMINGS.whisperMs);
            if (typeof words === "string") {
                // Toward the case, on her right
                setMood("whisper", 0);
                perform("mira-derecha");
            }
        }

        // §9.2: whether a scroll is the visitor's own, not the browser restoring the page or following a link to it
        ["wheel", "touchmove", "keydown", "pointerdown"].forEach(function (name) {
            window.addEventListener(name, function () {
                visitorInput = true;
            }, {capture: true, passive: true});
        });

        // Off to the next page with Clio
        document.addEventListener("clio:leaving", function () {
            if (owl.hidden || !active()) {
                return;
            }
            gone = true;
            welcomeWaiting = false;
            window.clearTimeout(whisperTimer);
            clio.closeBalloon();
            hideTooltip();
            clearFlight();
            pendingLanding = null;
            endMood();
            setDucked(false);
            if (label) {
                label.hidden = true;
            }
            if (still()) {
                owl.hidden = true;
                return;
            }
            owl.classList.remove("clio-owl--still");
            owl.style.setProperty("--owl-flight", TIMINGS.flightMaxMs + "ms");
            perform("vuelo-farol");
            owl.dataset.perch = "away";
        });

        // Back to this page from the history's cache: she is at her place again, and her clicks start over
        window.addEventListener("pageshow", function (event) {
            // Sent to sleep on another page of this tab meanwhile: she stays hidden here too
            if (event.persisted && !asleep && clio.asleep()) {
                quiet();
                owl.hidden = true;
                return;
            }
            if (event.persisted && gone && !asleep) {
                gone = false;
                offPanel = false;
                firstDone = false;
                step = 0;
                corner = "left";
                thinking = false;
                writing = false;
                endMood();
                owl.hidden = false;
                resettle(true);
                perform("posada");
            }
        });

        applyLayout();
        placePanel();
        armIdle(TIMINGS.sleepMs);
        watchTilt();

        // Arriving with Clio from another page: from "away" to her place on this page, with her lantern
        if (clio.arriving() && !still()) {
            owl.classList.remove("clio-owl--still");
            owl.dataset.perch = "away";
            perform("vuelo-farol");
            owl.hidden = false;
            // Laid out at "away" first, so the change of place is a flight
            owl.getBoundingClientRect();
            moveTo(target(), updateLabel, {flight: "vuelo-farol"});
            return;
        }

        moveTo(target(), null, {instant: true});
        owl.hidden = false;
        // Shown, she can be tested where she is
        checkDuck();
        keepRailFree();
        updateLabel();
        welcomeLater();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
