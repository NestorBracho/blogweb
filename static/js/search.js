// The search on the blog's list (blog/post_list.html): asks the posts API as the visitor types and shows the posts it
// finds above the list, as the same cards (lib/_search_result_template.html). An empty query brings the list back.
(function () {
    "use strict";

    const script = document.currentScript;
    const apiUrl = script.dataset.apiUrl;
    const lang = script.dataset.lang;

    const SEARCH_DEBOUNCE_MS = 300;
    const SEARCH_PAGE_SIZE = 10;

    // The API sends dates as ISO 8601: show them like the server does (localized_date, "dd MMM, yyyy", in UTC)
    const dateFormat = new Intl.DateTimeFormat(lang, {day: "2-digit", month: "short", year: "numeric", timeZone: "UTC"});

    function formatDate(isoDate) {
        const parts = {};
        dateFormat.formatToParts(new Date(isoDate)).forEach(function (part) {
            parts[part.type] = part.value;
        });
        return parts.day + " " + parts.month + ", " + parts.year;
    }

    function fromTemplate(id) {
        return document.getElementById(id).content.cloneNode(true);
    }

    function renderPost(post) {
        const card = fromTemplate("search-result-post-template");

        // Posts without a cover have no image to show (its URLs are empty), like their cards on the server
        const image = card.querySelector(".post-card__image");
        if (post.cover_urls.card) {
            image.href = post.url;
            image.querySelector("img").src = post.cover_urls.card;
        } else {
            image.remove();
        }
        const tag = card.querySelector(".post-card__tag");
        if (post.category) {
            tag.href = post.category.url;
            tag.textContent = post.category.name;
        } else {
            tag.remove();
        }
        const title = card.querySelector(".post-card__title a");
        title.href = post.url;
        title.textContent = post.title;
        const excerpt = card.querySelector(".post-card__excerpt");
        if (post.description) {
            excerpt.textContent = post.description;
        } else {
            excerpt.remove();
        }
        const date = card.querySelector("time");
        date.dateTime = post.published_at;
        date.textContent = formatDate(post.published_at);
        card.querySelector(".post-card__read-time").textContent = post.read_time;

        return card;
    }

    document.addEventListener("DOMContentLoaded", function () {
        const input = document.getElementById("js-search-input");
        const results = document.getElementById("js-results-container");
        const list = document.getElementById("posts-container");
        const loadMore = document.getElementById("posts-load-more");
        if (!input || !results) {
            return;
        }

        let timeout = null;
        let controller = null;

        // Either the results or the list (with its "Load more"), never both
        function show(searching) {
            results.hidden = !searching;
            list.hidden = searching;
            if (loadMore) {
                // htmx replaces this block after each page: look it up again
                document.getElementById("posts-load-more").hidden = searching;
            }
        }

        function showMessage(templateId) {
            results.replaceChildren(fromTemplate(templateId));
        }

        function search(query) {
            // A slow response for an older query must never overwrite a newer one
            if (controller) {
                controller.abort();
            }
            if (!query.trim()) {
                results.replaceChildren();
                show(false);
                return;
            }
            controller = new AbortController();
            const params = new URLSearchParams({search: query, page_size: SEARCH_PAGE_SIZE});
            fetch(apiUrl + "?" + params, {headers: {"X-Language": lang}, signal: controller.signal})
                .then(function (response) {
                    if (!response.ok) {
                        throw new Error("HTTP " + response.status);
                    }
                    return response.json();
                })
                .then(function (page) {
                    show(true);
                    if (!page.results.length) {
                        showMessage("search-no-results-template");
                        return;
                    }
                    results.replaceChildren.apply(results, page.results.map(renderPost));
                })
                .catch(function (error) {
                    // Cancelled by a newer query, which shows its own results
                    if (error.name === "AbortError") {
                        return;
                    }
                    show(true);
                    showMessage("search-error-template");
                });
        }

        input.addEventListener("input", function () {
            clearTimeout(timeout);
            timeout = setTimeout(function () {
                search(input.value);
            }, SEARCH_DEBOUNCE_MS);
        });
    });
})();
