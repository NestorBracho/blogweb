// Clio's pixel-art sprite: a button that shows one frame or one animation of static/images/clio/clio-atlas.png,
// described by clio-sprites.json (exported from clio-guide/sprite). Markup:
//
//   <button type="button" class="clio-sprite" data-clio-sprite data-sprites="…/clio-sprites.json"
//           data-animation="vuelo" data-scale="2" aria-label="Clio">
//       <span class="clio-sprite__frame" aria-hidden="true"></span>
//   </button>
//
// static/css/clio-sprite.css draws the atlas (so its hashed name is right) at a whole scale, pixelated, and shows the
// first cell without JavaScript. This script only moves the atlas from frame to frame. With prefers-reduced-motion it
// never runs a timer: it shows the animation's last frame, or the first one of a loop. Clicking replays the animation,
// except on the owl (data-clio-owl), which static/js/clio-owl.js drives; other scripts can call
// element.clioSprite.play("ciclo2") or .show("espaldas"), read the sheet's .animations and .frames (to tell a name the
// sheet doesn't have yet) and listen for "clio-sprite:ready", once the sheet is in, and "clio-sprite:end". Loaded twice
// on a page (the layout's and a page's own), each sprite is still set up once.
(function () {
    "use strict";

    const DEFAULT_ANIMATION = "posada";
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sheets = new Map();

    function loadSheet(url) {
        if (!sheets.has(url)) {
            sheets.set(url, fetch(url).then(function (response) {
                if (!response.ok) {
                    throw new Error("clio-sprite: " + url + " answered " + response.status);
                }
                return response.json();
            }));
        }
        return sheets.get(url);
    }

    function durations(animation) {
        return animation.frames.map(function (name, index) {
            return Array.isArray(animation.ms) ? animation.ms[index] : animation.ms;
        });
    }

    function sprite(button, sheet) {
        const frame = button.querySelector(".clio-sprite__frame");
        let timer = null;
        let current = null;

        function show(name) {
            const rect = sheet.frames[name];
            if (rect && frame) {
                frame.style.setProperty("--x", String(rect.x));
                frame.style.setProperty("--y", String(rect.y));
            }
        }

        function stop() {
            window.clearTimeout(timer);
            timer = null;
        }

        function finish() {
            stop();
            button.dispatchEvent(new CustomEvent("clio-sprite:end", {detail: {animation: current}}));
        }

        function play(name) {
            let animation = sheet.animations[name];
            if (!animation) {
                console.warn("clio-sprite: no animation called " + name);
                name = DEFAULT_ANIMATION;
                animation = sheet.animations[name];
            }
            stop();
            current = name;
            button.dataset.animation = name;
            const frames = animation.frames;
            const times = durations(animation);

            // Still: the frame the animation rests on
            if (reducedMotion.matches || frames.length === 1 || !times[0]) {
                show(animation.loop ? frames[0] : frames[frames.length - 1]);
                finish();
                return;
            }

            let index = 0;
            function step() {
                show(frames[index]);
                const wait = times[index];
                index += 1;
                if (index === frames.length) {
                    if (!animation.loop) {
                        // The last frame stays; its time, usually 0, means "until something else happens"
                        finish();
                        return;
                    }
                    index = 0;
                }
                timer = window.setTimeout(step, wait);
            }
            step();
        }

        if (!button.hasAttribute("data-clio-owl")) {
            button.addEventListener("click", function () {
                play(button.dataset.animation || DEFAULT_ANIMATION);
            });
        }
        reducedMotion.addEventListener("change", function () {
            play(current);
        });

        button.clioSprite = {
            play: play,
            show: show,
            stop: stop,
            animations: Object.freeze(Object.assign({}, sheet.animations)),
            frames: Object.freeze(Object.assign({}, sheet.frames)),
        };
        play(button.dataset.animation || DEFAULT_ANIMATION);
        button.dispatchEvent(new CustomEvent("clio-sprite:ready"));
    }

    function start() {
        document.querySelectorAll("[data-clio-sprite]").forEach(function (button) {
            if (button.hasAttribute("data-clio-sprite-ready")) {
                return;
            }
            button.setAttribute("data-clio-sprite-ready", "");
            loadSheet(button.dataset.sprites).then(function (sheet) {
                sprite(button, sheet);
            }).catch(function (error) {
                // The first cell from the CSS stays
                console.warn(error);
            });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
