// Clio's owl (templates/lib/_clio_owl.html, FR67, FR85, FR86, FR90): the chat's only way in, and Clio herself on the
// page. docs/design/clio-owl-experience.md is the specification; the section numbers below are its own. She shows once
// the chat works (clio.js marks its root data-started), so without JavaScript or without Clio there is no owl. Loaded
// with defer after clio.js and clio-sprite.js, so window.clio is there.
//
// Where she sits (§4), decided at load and again on resize, from the page's content column, never from fixed widths:
//
//   - rail, beside the content when its left margin holds her: at scale 2 when content_left ≥ 16 + 96 + 16, at scale 1
//     when it is ≥ 16 + 48 + 16 (1392 and 1296 px wide today). She sits at the page's perch, "high" (under the
//     header) or "low" (bottom left), 16 px from the edge;
//   - fixed, when the margin is narrower: scale 1, bottom left, 16 px in;
//   - phone, 576 px wide or less, or a touch screen without hover: scale 1, bottom left, 8 px in.
//
// A change of mode moves her without a flight. She does not follow the page's sections yet (story 16.6).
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
// when the label, the tooltip and the welcome are placed, not while the page scrolls under them; the owl herself on
// the fixed and phone perches is not tested until story 16.6's ducking.
//
// With prefers-reduced-motion, read at each move, she never flies: she disappears and appears at the new place. A
// click never moves the focus, except one that opens the chat.
//
// When Clio takes the visitor to another page (the "clio:leaving" event of clio.js, FR74), she flies off with her
// lantern ("vuelo-farol") to the perch "away", off the screen at the top right; on the next page, clio.arriving() tells
// the owl to come in from there with it and land at her place on that page. With reduced motion she just disappears,
// and appears at the next page's place.
(function () {
    "use strict";

    // §14.5: the owl's timings, in one place. The welcome's 8 s is BALLOON_MS in clio.js, every balloon's; sleeping,
    // tilting, looking and the whisper belong to stories 16.6 and 16.8, which read them from here.
    const TIMINGS = Object.freeze({
        sleepMs: 60000,
        tiltMs: 10000,
        lookMs: 3000,
        whisperMs: 6000,
        welcomeDelayMs: 1500,
        welcomeTriesMs: 20000,
        tooltipDelayMs: 400,
        flightMs: 600,
        resizeMs: 150,
        scrollStopMs: 180,
    });

    // Her cell and where she sits, in px (§3.2, §8): the pose fills the top of the 48×64 cell, her feet at row 40
    const CELL_W = 48;
    const FEET = 40;
    const EDGE = 16;
    // §14.3: the gap between her and the content, the one constant the rail's thresholds come from
    const CONTENT_GAP = 16;
    const PHONE_MAX = 576;
    const PANEL_PHONE_MAX = 480;
    const PANEL_EDGE = 16;
    const PANEL_CORNER = 8;
    const HEADER_GAP = 12;
    const BALLOON_GAP = 8;
    const BALLOON_MAX = 320;
    // Narrower than this, the welcome may reach over the page where the collision rule lets it (§9.1)
    const BALLOON_COMFORT = 232;
    const BALLOON_MIN = 96;
    const TOOLTIP_EDGE = 8;
    const CYCLES = 4;
    const LABEL_KEY = "clio-asked";

    // The collision rule (§6): what she, her label, her tooltip and her balloons never cover
    const CLICKABLE = "a[href], button, input, select, textarea, summary, label, [role=button], [role=link], "
        + "[role=tab], [tabindex]:not([tabindex='-1']), [contenteditable]:not([contenteditable='false']), "
        + "[data-clio-avoid]";
    const TEXT = "p, li, h1, h2, h3, h4, h5, h6, dt, dd, blockquote, pre, figcaption, td, th";
    const GRID = 8;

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
    // central band of the view (25 % to 75 % of its height), a line of text; nor any of the rectangles to avoid (Clio's
    // open panel)
    function isFree(box, avoid) {
        const height = window.innerHeight;
        const top = height * 0.25;
        const bottom = height * 0.75;
        if ((avoid || []).some(function (rect) {
            return rect && intersects(box, rect);
        })) {
            return false;
        }
        const lines = new Map();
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
                const block = y >= top && y <= bottom ? first.closest(TEXT) : null;
                if (block && onTextLine(block, x, y, lines)) {
                    return false;
                }
            }
        }
        return true;
    }

    function start() {
        const owl = document.querySelector("[data-clio-owl]");
        const root = document.querySelector("[data-clio]");
        // The chat didn't start (no fetch, an error): no owl either
        if (!owl || !window.clio || !root || !root.hasAttribute("data-started")) {
            return;
        }
        const clio = window.clio;
        const panel = document.getElementById("clio-panel");
        const label = owl.querySelector("[data-clio-owl-label]");
        const tooltip = document.querySelector("[data-clio-owl-tooltip]");

        // The page's own perch, used on the rail
        const pagePerch = owl.dataset.perch === "high" ? "high" : "low";
        let layout = decideMode();
        // The clicks so far: whether the first one was sent, the cycle steps since, and cycle 5 done
        let firstDone = false;
        let step = 0;
        let offPanel = false;
        // The panel's corner she sits on
        let corner = "left";
        let flightTimer = null;
        let pendingLanding = null;
        let gone = false;
        // The label (§7.3), gone for the session at the first interaction or on a visit "Remember me" counts again
        let labelGone = labelSeen() || !clio.firstVisit();
        // The welcome waiting for a scroll stop with room for it, until the deadline (§9.1)
        let welcomeWaiting = false;
        let welcomeDeadline = 0;

        function sprite() {
            return owl.clioSprite || null;
        }

        // Before her sprite sheet is in, the sprite starts with the animation named on her
        function play(name) {
            if (sprite()) {
                sprite().play(name);
            } else {
                owl.dataset.animation = name;
            }
        }

        function still() {
            return reducedMotion.matches;
        }

        function scale() {
            return layout.scale;
        }

        function panelOpen() {
            return clio.panelRect() !== null;
        }

        // On a phone the open panel takes the screen, and she waits at her perch, hidden by the stylesheet
        function panelTakesScreen() {
            return viewportWidth() <= PANEL_PHONE_MAX;
        }

        // Her perch on the page: the page's on the rail, else the bottom left
        function homePerch() {
            return layout.mode === "rail" ? pagePerch : "low";
        }

        // §3.3: the rail's top, under the header while it is in view
        function railTop() {
            const header = document.querySelector(".site-header");
            const bottom = header ? header.getBoundingClientRect().bottom : 0;
            return Math.max(EDGE, bottom + HEADER_GAP);
        }

        // Where she belongs now: on the open panel's corner, or at her perch
        function target() {
            const rect = clio.panelRect();
            if (rect && !offPanel && !panelTakesScreen()) {
                const s = scale();
                const x = corner === "right" ? rect.right - PANEL_CORNER - CELL_W * s : rect.left + PANEL_CORNER;
                return {perch: "panel", x: Math.round(x), y: Math.round(rect.top - FEET * s)};
            }
            return {perch: homePerch()};
        }

        function at(place) {
            return owl.dataset.perch === place.perch && (place.perch !== "panel"
                || (owl.style.getPropertyValue("--owl-x") === place.x + "px"
                    && owl.style.getPropertyValue("--owl-y") === place.y + "px"));
        }

        // A click during a flight lands her first, so what it plays isn't undone by the landing
        function landNow() {
            if (pendingLanding) {
                pendingLanding();
            }
        }

        // To another place: flying (with the animation flight, "vuelo" by default), or, with reduced motion or when
        // asked (a change of mode), from one place to the other at once. landed runs once she is there.
        function moveTo(place, landed, options) {
            const settings = options || {};
            if (at(place) && !settings.flight) {
                // Already there, but an instant move still leaves her still, as one to a new place would
                if (settings.instant) {
                    owl.classList.add("clio-owl--still");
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
            function land() {
                window.clearTimeout(flightTimer);
                pendingLanding = null;
                play("posada");
                if (owl.matches(":focus-visible")) {
                    showTooltip();
                }
                if (landed) {
                    landed();
                }
            }
            if (place.perch === "panel") {
                owl.style.setProperty("--owl-x", place.x + "px");
                owl.style.setProperty("--owl-y", place.y + "px");
            }
            owl.dataset.perch = place.perch;
            if (instant) {
                land();
                return;
            }
            play(settings.flight || "vuelo");
            pendingLanding = land;
            flightTimer = window.setTimeout(land, TIMINGS.flightMs);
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
            if (!tooltip || owl.hidden || pendingLanding) {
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
            if (owl.matches(":focus-visible")) {
                showTooltip();
            }
        });
        owl.addEventListener("blur", hideTooltip);
        // Escape dismisses it, except the Escape in the panel that closes the chat and gives her the focus
        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape" && !(panel && panel.contains(event.target))) {
                hideTooltip();
            }
        });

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
                if (cycle === CYCLES && sprite()) {
                    sprite().stop();
                    sprite().show("espaldas");
                }
                clio.sayInLog("owl-cycle-" + cycle);
            } else if (part === 1) {
                play("ciclo" + cycle);
            } else {
                corner = corner === "left" ? "right" : "left";
                moveTo(target());
            }
        }

        owl.addEventListener("click", function () {
            if (gone) {
                return;
            }
            landNow();
            hideTooltip();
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
            interacted();
            hideTooltip();
            welcomeWaiting = false;
            // Each opening starts her at the panel's left corner, unless cycle 5 took her off it
            if (!offPanel) {
                corner = "left";
            }
            if (!gone) {
                resettle(false);
            }
        });
        document.addEventListener("clio:close", function () {
            if (!gone) {
                moveTo(target());
            }
        });

        // At each scroll stop the panel's place is tested again (the main call to action may have come under it),
        // and so are the label's and the waiting welcome's
        let scrollTimer = null;
        function scrollStopped() {
            window.clearTimeout(scrollTimer);
            if (gone) {
                return;
            }
            if (panelOpen()) {
                // The panel may move, and even in the same place its top may change with the header's: she follows
                placePanel();
                moveTo(target());
            }
            updateLabel();
            if (welcomeWaiting) {
                // Past its 20 s it is dropped, and does not count as the visit's message
                if (Date.now() < welcomeDeadline) {
                    tryWelcome();
                } else {
                    welcomeWaiting = false;
                }
            }
        }
        if ("onscrollend" in window) {
            window.addEventListener("scrollend", scrollStopped);
        } else {
            window.addEventListener("scroll", function () {
                window.clearTimeout(scrollTimer);
                scrollTimer = window.setTimeout(scrollStopped, TIMINGS.scrollStopMs);
            }, {passive: true});
        }

        // §4.1: on resize, the mode again; a new one moves her without a flight
        let resizeTimer = null;
        window.addEventListener("resize", function () {
            window.clearTimeout(resizeTimer);
            resizeTimer = window.setTimeout(function () {
                if (gone) {
                    return;
                }
                const next = decideMode();
                const changed = next.mode !== layout.mode || next.scale !== layout.scale;
                layout = next;
                applyLayout();
                resettle(changed);
                updateLabel();
            }, TIMINGS.resizeMs);
        });

        // The high perch is just under the header, which wraps onto more lines on narrow screens and changes height
        // when the fonts arrive
        const header = document.querySelector(".site-header");
        function measureHeader() {
            owl.style.setProperty("--owl-high", (header.offsetTop + header.offsetHeight + HEADER_GAP) + "px");
        }
        if (header) {
            measureHeader();
            if (window.ResizeObserver) {
                new ResizeObserver(measureHeader).observe(header);
            } else {
                window.addEventListener("resize", measureHeader);
            }
        }

        // §9.1: the return welcome, in the margin by her (above, else below), as wide as the margin allows; where it
        // is narrow, up to 320 px over the page where the rule lets it. On a fixed perch, above her. Never on a phone.
        function placeWelcome(element) {
            const box = owl.getBoundingClientRect();
            const feet = box.top + (FEET + 1) * scale();
            const rail = layout.mode === "rail";
            const margin = (contentLeft() || 0) - 2 * EDGE;
            const widths = rail && margin >= BALLOON_COMFORT ? [Math.min(margin, BALLOON_MAX)] : [BALLOON_MAX];
            if (rail && margin < BALLOON_COMFORT && margin >= BALLOON_MIN) {
                widths.push(margin);
            }
            const panelBox = clio.panelRect();
            element.style.position = "fixed";
            element.style.left = box.left + "px";
            element.style.top = "0px";
            for (const width of widths) {
                element.style.maxWidth = width + "px";
                const height = element.offsetHeight;
                const right = box.left + element.offsetWidth;
                const above = box.top - BALLOON_GAP - height;
                const tops = rail ? [above, feet + BALLOON_GAP] : [above];
                for (const top of tops) {
                    const rect = {left: box.left, top: top, right: right, bottom: top + height};
                    if (inViewport(rect) && isFree(rect, [panelBox])) {
                        element.style.top = top + "px";
                        return true;
                    }
                }
            }
            return false;
        }

        function tryWelcome() {
            welcomeWaiting = false;
            if (gone || owl.hidden || layout.mode === "phone" || panelOpen()) {
                return;
            }
            const shown = clio.welcome(placeWelcome, function () {
                if (!gone && owl.dataset.animation === "tu-ficha") {
                    play("posada");
                }
            });
            if (typeof shown === "string") {
                play("tu-ficha");
            } else if (shown === false && Date.now() < welcomeDeadline) {
                // No room here: the next scroll stop with some, for 20 s at most; then it is dropped
                welcomeWaiting = true;
            }
        }

        function welcomeLater() {
            clio.ready.then(function () {
                window.setTimeout(function () {
                    welcomeDeadline = Date.now() + TIMINGS.welcomeTriesMs;
                    tryWelcome();
                }, TIMINGS.welcomeDelayMs);
            });
        }

        // Off to the next page with Clio
        document.addEventListener("clio:leaving", function () {
            if (owl.hidden || gone) {
                return;
            }
            gone = true;
            welcomeWaiting = false;
            clio.closeBalloon();
            hideTooltip();
            window.clearTimeout(flightTimer);
            pendingLanding = null;
            if (label) {
                label.hidden = true;
            }
            if (still()) {
                owl.hidden = true;
                return;
            }
            owl.classList.remove("clio-owl--still");
            play("vuelo-farol");
            owl.dataset.perch = "away";
        });

        // Back to this page from the history's cache: she is at her place again, and her clicks start over
        window.addEventListener("pageshow", function (event) {
            if (event.persisted && gone) {
                gone = false;
                offPanel = false;
                firstDone = false;
                step = 0;
                corner = "left";
                owl.hidden = false;
                resettle(true);
                play("posada");
            }
        });

        applyLayout();
        placePanel();

        // Arriving with Clio from another page: from "away" to her place on this page, with her lantern
        if (clio.arriving() && !still()) {
            owl.classList.remove("clio-owl--still");
            owl.dataset.perch = "away";
            play("vuelo-farol");
            owl.hidden = false;
            // Laid out at "away" first, so the change of place is a flight
            owl.getBoundingClientRect();
            moveTo(target(), updateLabel, {flight: "vuelo-farol"});
            return;
        }

        moveTo(target(), null, {instant: true});
        owl.hidden = false;
        updateLabel();
        welcomeLater();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
