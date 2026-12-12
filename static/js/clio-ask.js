// Asking Clio about what the visitor is reading (FR89, story 16.7): three ways into the chat that bring the reading
// with them, through clio.askAbout (static/js/clio.js), which opens the chat as the panel always opens, puts a
// suggested question in the field (never sent) and keeps the context, shown above the field, for the next question.
// Loaded with defer after clio.js, so window.clio is there. Nothing shows until the chat works (clio.js marks its root
// data-started): without JavaScript, or without CLIO_URL, the page has none of it.
//
//   - A case card's "> ask clio" (main/templates/main/_lib/_case_card.html, data-clio-ask-section): rendered hidden
//     and translated by the template, shown here. Its section is the case's title.
//   - "ask Clio" by text selected inside one region marked data-clio-reading (a case's blocks, a post's summary and
//     body): its fragment is the selection, its section the nearest heading before it in the region. Only for a
//     selection with words in it, wholly inside one region, touching no nav, footer, form, field, Clio's chat or owl
//     (her buttons in the text do not count); one ending at the next block's start (a triple-click) counts as ending
//     after the words before it. It goes in the DOM right after the selected block (the region's child where the
//     selection ends), so Tab reaches it next (also when the pointer's selecting focused the page's main, tabindex
//     -1, from where Tab would start at the top), and is placed under the selection's end; hidden, it is out of the
//     DOM. It goes when the selection goes (unless it has the focus), on Escape (its focus going to the page's main),
//     and while Clio sleeps ("Send Clio to sleep") it never shows.
//   - "ask clio" on each code block of a post's body (blog/rendering.py's div.highlight > pre): its fragment is the
//     code, its section the nearest heading before it.
//
// clio.js caps the section and the fragment as Clio does. The buttons' words and the suggested questions are the
// chat's data-text-ask-* (templates/lib/_clio.html). The card and code buttons work while Clio sleeps: they only open
// the chat, as the error pages' "Ask Clio" does.
(function () {
    "use strict";

    const REGION = "[data-clio-reading]";
    // What a selection must not touch: the page's navigation and forms, fields, and Clio's chat and owl (her buttons
    // in the text, .clio-ask, are not what the visitor reads, and do not count)
    const AVOID = "nav, footer, form, input, textarea, select, [contenteditable], [data-clio], [data-clio-owl], "
        + "[data-clio-owl-tooltip]";
    const HEADINGS = "h1, h2, h3, h4, h5, h6";
    // The selection settles before the button shows: no flicker while the visitor drags
    const SETTLE_MS = 150;
    const GAP = 6;

    function elementOf(node) {
        return node && node.nodeType === Node.ELEMENT_NODE ? node : (node ? node.parentElement : null);
    }

    // The last heading of the region before the node (or holding it), as one line; null when there is none
    function headingFor(region, node) {
        const element = elementOf(node);
        let found = null;
        region.querySelectorAll(HEADINGS).forEach(function (heading) {
            if (heading.contains(element)
                || heading.compareDocumentPosition(element) & Node.DOCUMENT_POSITION_FOLLOWING) {
                found = heading;
            }
        });
        return found ? found.textContent.replace(/\s+/g, " ").trim() || null : null;
    }

    function makeButton(className, words, name) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = className;
        button.textContent = words;
        if (name) {
            button.setAttribute("aria-label", name);
        }
        button.setAttribute("aria-haspopup", "dialog");
        button.setAttribute("aria-controls", "clio-panel");
        return button;
    }

    function start() {
        const root = document.querySelector("[data-clio]");
        const clio = window.clio;
        if (!root || !root.hasAttribute("data-started") || !clio || typeof clio.askAbout !== "function") {
            return;
        }
        const text = root.dataset;

        // Case cards: the template's buttons
        document.querySelectorAll("[data-clio-ask-section]").forEach(function (button) {
            button.hidden = false;
            button.addEventListener("click", function () {
                clio.askAbout({section: button.dataset.clioAskSection, question: text.textAskCase});
            });
        });

        // Code blocks of a post's body
        document.querySelectorAll(REGION + " .highlight").forEach(function (block) {
            const code = block.querySelector("pre");
            const region = block.closest(REGION);
            if (!code) {
                return;
            }
            const button = makeButton("clio-ask clio-ask--code", text.textAskCodeButton, text.textAskCodeName);
            button.addEventListener("click", function () {
                clio.askAbout({
                    fragment: code.innerText,
                    section: headingFor(region, block),
                    question: text.textAskCode,
                });
            });
            block.append(button);
            // Room under the code for the button, so it covers neither the code nor its scrollbar
            block.classList.add("clio-ask-room");
        });

        // Selected text
        const button = makeButton("clio-ask clio-ask--selection", text.textAskSelectionButton,
            text.textAskSelectionName);
        button.hidden = true;
        // What the button asks about, read when it showed: a click may take the selection away
        let about = null;
        let timer = null;

        // Out of the DOM too, so a hidden button never sits in the text
        function hide() {
            clearTimeout(timer);
            about = null;
            button.hidden = true;
            button.remove();
        }

        // A selection that ends at the very start of a node (a triple-click ends at the next block's start) is taken
        // to end after the last words before that point
        function settled(range) {
            if (range.collapsed || range.endOffset !== 0) {
                return range;
            }
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
                acceptNode: function (node) {
                    return node.data.trim() && !node.parentElement.closest(".clio-ask")
                        ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
                },
            });
            walker.currentNode = range.endContainer;
            const last = walker.previousNode();
            if (!last) {
                return range;
            }
            const moved = range.cloneRange();
            moved.setEnd(last, last.length);
            return moved.collapsed ? range : moved;
        }

        // The region the whole selection is in, if it touches nothing to avoid; else null
        function regionOf(range) {
            const start = elementOf(range.startContainer);
            const end = elementOf(range.endContainer);
            const region = start ? start.closest(REGION) : null;
            if (!region || !end || end.closest(REGION) !== region) {
                return null;
            }
            if (elementOf(range.commonAncestorContainer).closest(AVOID)) {
                return null;
            }
            const touches = Array.from(region.querySelectorAll(AVOID)).some(function (element) {
                return range.intersectsNode(element);
            });
            return touches ? null : region;
        }

        // The region's child the selection ends in
        function blockOf(region, range) {
            let element = elementOf(range.endContainer);
            if (element === region) {
                // endOffset counts the region's child nodes: the element at or before the one the end follows
                let node = region.childNodes[range.endOffset - 1] || null;
                while (node && node.nodeType !== Node.ELEMENT_NODE) {
                    node = node.previousSibling;
                }
                element = node;
            }
            while (element && element.parentElement !== region) {
                element = element.parentElement;
            }
            return element;
        }

        // Under the selection's end, inside the view's width; placed by measuring, whatever its containing block
        function place(range) {
            const rects = range.getClientRects();
            const last = rects.length ? rects[rects.length - 1] : range.getBoundingClientRect();
            button.style.left = "0px";
            button.style.top = "0px";
            const origin = button.getBoundingClientRect();
            const width = origin.width;
            const viewport = document.documentElement.clientWidth;
            const left = Math.max(GAP, Math.min(last.right - width, viewport - width - GAP));
            button.style.left = (left - origin.left) + "px";
            button.style.top = (last.bottom + GAP - origin.top) + "px";
        }

        function update() {
            if (clio.asleep()) {
                hide();
                return;
            }
            const selection = window.getSelection();
            const range = selection && selection.rangeCount === 1 && !selection.isCollapsed
                ? settled(selection.getRangeAt(0)) : null;
            const words = range ? selection.toString() : "";
            const region = range && words.trim() ? regionOf(range) : null;
            if (!region) {
                // The keyboard may have taken the focus to it: it stays while it has it
                if (document.activeElement !== button) {
                    hide();
                }
                return;
            }
            const block = blockOf(region, range);
            if (!block) {
                hide();
                return;
            }
            about = {fragment: words, section: headingFor(region, range.startContainer)};
            if (block.nextElementSibling !== button) {
                block.after(button);
            }
            button.hidden = false;
            place(range);
        }

        // mousedown would take the selection away before the click
        button.addEventListener("mousedown", function (event) {
            event.preventDefault();
        });
        button.addEventListener("click", function () {
            const asked = about;
            hide();
            if (asked) {
                clio.askAbout({fragment: asked.fragment, section: asked.section, question: text.textAskSelection});
            }
        });
        // Left by the keyboard after the selection went: it goes too
        button.addEventListener("blur", function () {
            clearTimeout(timer);
            timer = setTimeout(update, 0);
        });
        document.addEventListener("selectionchange", function () {
            clearTimeout(timer);
            timer = setTimeout(update, SETTLE_MS);
        });
        document.addEventListener("keydown", function (event) {
            if (button.hidden) {
                return;
            }
            if (event.key === "Escape") {
                // The focus goes to the page's content, never to nowhere
                if (document.activeElement === button) {
                    const main = document.querySelector("main[tabindex]");
                    if (main) {
                        main.focus({preventScroll: true});
                    }
                }
                hide();
            } else if (event.key === "Tab" && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey) {
                // Selecting with the pointer focuses what holds the text when it can take the focus (the page's main,
                // tabindex -1), and Tab would start again from its top: from there, or from nowhere, Tab goes to the
                // button, as it does from the text itself
                const from = document.activeElement;
                if (!from || from === document.body || (from.tabIndex < 0 && from.contains(button))) {
                    event.preventDefault();
                    button.focus();
                }
            }
        });
        document.addEventListener("clio:sleep", hide);
        window.addEventListener("resize", function () {
            if (!button.hidden) {
                clearTimeout(timer);
                timer = setTimeout(update, SETTLE_MS);
            }
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
