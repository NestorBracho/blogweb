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
//
// When Clio takes the visitor to another page (the "clio:leaving" event of clio.js, FR74), she flies off with her
// lantern ("vuelo-farol") to the perch "away", off the screen at the top right; on the next page, clio.arriving() tells
// the owl to come in from there with it and land at that page's perch. With reduced motion she just disappears, and
// appears at the next page's perch.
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
        let gone = false;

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

        // To another place: flying (with the animation flight, "vuelo" by default), or, with reduced motion, from one
        // place to the other at once. landed runs once she is there.
        function moveTo(perch, landed, flight) {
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
            play(flight || "vuelo");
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
            if (gone) {
                return;
            }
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

        // Off to the next page with Clio
        document.addEventListener("clio:leaving", function () {
            if (owl.hidden || gone) {
                return;
            }
            gone = true;
            window.clio.closeBalloon();
            window.clearTimeout(flightTimer);
            pendingLanding = null;
            if (still()) {
                owl.hidden = true;
                return;
            }
            owl.classList.remove("clio-owl--still");
            play("vuelo-farol");
            owl.dataset.perch = "away";
        });

        // Back to this page from the history's cache: she is at her perch again
        const pagePerch = owl.dataset.perch || "low";
        window.addEventListener("pageshow", function (event) {
            if (event.persisted && gone) {
                gone = false;
                inWidget = false;
                clicks = 0;
                owl.classList.add("clio-owl--still");
                owl.dataset.perch = pagePerch;
                owl.hidden = false;
                play("posada");
            }
        });

        // Arriving with Clio from another page: from "away" to this page's perch, with her lantern
        if (window.clio.arriving() && !still()) {
            owl.classList.remove("clio-owl--still");
            owl.dataset.perch = "away";
            play("vuelo-farol");
            owl.hidden = false;
            // Laid out at "away" first, so the change of perch is a flight
            owl.getBoundingClientRect();
            moveTo(pagePerch, null, "vuelo-farol");
            return;
        }

        owl.hidden = false;
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
