// The chat widget for Clio, the AI assistant (templates/lib/_clio.html). Questions go straight from the browser to
// Clio's API, which keeps the conversation and limits each visitor by their own IP; the page only remembers, in this
// tab's session storage, the conversation id Clio last gave it and the messages shown, so the chat carries on from
// page to page. Every text Clio sends is written with textContent, never as HTML.
(function () {
    "use strict";

    const STORAGE_KEY = "clio";
    const MAX_LENGTH = 1000;
    const MAX_KEPT_MESSAGES = 40;
    // Clio answers in 1 to 2.5 seconds; past this it is down or stuck
    const TIMEOUT_MS = 30000;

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
        const welcome = log.firstElementChild;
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
            } else {
                element.textContent = message.text;
            }
            return element;
        }

        function add(message) {
            state.messages.push(message);
            save();
            log.append(messageElement(message));
            log.scrollTop = log.scrollHeight;
        }

        function render() {
            log.replaceChildren(welcome);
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
                    body: JSON.stringify({
                        message: question,
                        page_language: text.language,
                        conversation_id: state.conversationId,
                    }),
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
            const question = input.value.trim();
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
                add({from: "clio", text: data.answer});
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
