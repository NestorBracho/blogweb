// A post's page (blog/post.html): enlarges the body's images in a <dialog>, which keeps the focus inside, closes with
// Escape and gives the focus back to the image, and adds a copy button to each code block. The labels come
// translated from the body's data attributes. Without JavaScript the post reads the same.
document.addEventListener("DOMContentLoaded", function () {
    "use strict";

    const content = document.querySelector(".post__content");
    if (!content) {
        return;
    }

    // Enlarged images
    const dialog = document.querySelector(".image-dialog");
    if (dialog && dialog.showModal) {
        const enlarged = dialog.querySelector("img");
        const label = content.dataset.enlargeLabel;
        let opener = null;

        content.querySelectorAll("img").forEach(function (image) {
            // A button for keyboards and screen readers: Enter or Space enlarges it, like a click
            image.setAttribute("role", "button");
            image.setAttribute("tabindex", "0");
            image.setAttribute("aria-label", image.alt ? label + ": " + image.alt : label);

            function open() {
                enlarged.src = image.currentSrc || image.src;
                enlarged.alt = image.alt;
                opener = image;
                dialog.showModal();
            }

            image.addEventListener("click", open);
            image.addEventListener("keydown", function (event) {
                if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    open();
                }
            });
        });

        // A click anywhere closes it, not only on the button
        dialog.addEventListener("click", function () {
            dialog.close();
        });

        // Keyboard users carry on from the image they enlarged
        dialog.addEventListener("close", function () {
            if (opener) {
                opener.focus();
                opener = null;
            }
        });
    }

    // Copy buttons on code blocks (blog/rendering.py renders them as div.highlight > pre)
    if (navigator.clipboard) {
        content.querySelectorAll(".highlight").forEach(function (block) {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "code-copy";
            button.textContent = content.dataset.copyLabel;
            button.setAttribute("aria-label", content.dataset.copyName);
            button.addEventListener("click", function () {
                navigator.clipboard.writeText(block.querySelector("pre").innerText.trimEnd()).then(function () {
                    button.textContent = content.dataset.copiedLabel;
                    setTimeout(function () {
                        button.textContent = content.dataset.copyLabel;
                    }, 2000);
                });
            });
            block.prepend(button);
        });
    }
});
