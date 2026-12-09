// Clio's owl (templates/lib/_clio_owl.html, FR67): her sprite at the page's perch, which the visitor can poke. It shows
// once the chat works, so without JavaScript or without Clio there is no owl. Loaded with defer after clio.js and
// clio-sprite.js, so window.clio is there.
//
//   - The first click on a page opens the chat with a trigger turn, "owl-first-click": Clio answers it.
//   - The next clicks run cycles of three, n = 1 to 4, with no model: A says "owl-cycle-n" in a balloon by the owl
//     (cycle 4 also turns her around), B plays her animation "ciclo{n}", C flies her to the other perch.
//   - Cycle 5's first click says "owl-cycle-5" and moves her into the chat widget, above the launcher; from then on a
//     click only opens the chat.
//
// The count lives in the page only: a reload starts over. With prefers-reduced-motion, read at each click, she does
// not fly: she disappears and appears at the new place. A click never moves the focus, except one that opens the chat.
(function () {
    "use strict";

    const CYCLES = 4;
    const FLIGHT_MS = 600;
    const HEADER_GAP = 12;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    function start() {
        const owl = document.querySelector("[data-clio-owl]");
        const launcher = document.querySelector("[data-clio] .clio__launcher");
        // The chat didn't start (no fetch, an error): no owl either
        if (!owl || !window.clio || !launcher || launcher.hidden) {
            return;
        }

        // The clicks on this page so far, the first one included
        let clicks = 0;
        let flightTimer = null;
        let pendingLanding = null;
        let inWidget = false;

        function sprite() {
            return owl.clioSprite || null;
        }

        function play(name) {
            if (sprite()) {
                sprite().play(name);
            }
        }

        function still() {
            return reducedMotion.matches;
        }

        // To another place: flying, or, with reduced motion, from one place to the other at once. landed runs once
        // she is there.
        function moveTo(perch, landed) {
            // A balloon by her would stay behind
            window.clio.closeBalloon();
            owl.classList.toggle("clio-owl--still", still());
            function land() {
                window.clearTimeout(flightTimer);
                pendingLanding = null;
                play("posada");
                if (landed) {
                    landed();
                }
            }
            owl.dataset.perch = perch;
            if (still()) {
                land();
                return;
            }
            play("vuelo");
            pendingLanding = land;
            flightTimer = window.setTimeout(land, FLIGHT_MS);
        }

        // A click during a flight lands her first, so what it plays isn't undone by the landing
        function landNow() {
            if (pendingLanding) {
                pendingLanding();
            }
        }

        function otherPerch() {
            return owl.dataset.perch === "high" ? "low" : "high";
        }

        function say(id) {
            window.clio.balloon(id, owl, {repeat: true});
        }

        function cycleClick() {
            // The clicks after the first: steps 0, 1, 2 are cycle 1's A, B, C, and so on
            const step = clicks - 2;
            const cycle = Math.floor(step / 3) + 1;
            const part = step % 3;
            if (cycle > CYCLES) {
                inWidget = true;
                // Said where she lands, so the balloon is by her
                moveTo("widget", function () {
                    say("owl-cycle-5");
                });
                return;
            }
            if (part === 0) {
                if (cycle === CYCLES && sprite()) {
                    sprite().stop();
                    sprite().show("espaldas");
                }
                say("owl-cycle-" + cycle);
            } else if (part === 1) {
                play("ciclo" + cycle);
            } else {
                moveTo(otherPerch());
            }
        }

        owl.addEventListener("click", function () {
            if (inWidget) {
                landNow();
                window.clio.open();
                return;
            }
            landNow();
            clicks += 1;
            if (clicks === 1) {
                // Only opened (Clio busy, waiting or off): the first click is still to come
                if (!window.clio.trigger("owl-first-click")) {
                    clicks = 0;
                }
                return;
            }
            cycleClick();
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

        owl.hidden = false;
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
