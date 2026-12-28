(function () {
    "use strict";

    const MAX_LENGTH = 120;

    if (window.__pinnacleBottleneckInitialized) {
        return;
    }

    window.__pinnacleBottleneckInitialized = true;

    function isAgentTicketPage() {
        return /^\/helpdesk\/tickets\/[^/]+\/?$/.test(
            window.location.pathname
        );
    }

    function findBottleneckInputs() {
        return document.querySelectorAll(
            [
                'input[data-fieldname="bottleneck"]',
                'textarea[data-fieldname="bottleneck"]',
                'input[name="bottleneck"]',
                'textarea[name="bottleneck"]',
                '[data-fieldname="bottleneck"] input',
                '[data-fieldname="bottleneck"] textarea'
            ].join(",")
        );
    }

    function initializeField(input) {
        // Prevent duplicate counters and event listeners.
        if (input.dataset.pinnacleBottleneck === "true") {
            return;
        }

        input.dataset.pinnacleBottleneck = "true";

        // Native browser character restriction.
        input.setAttribute("maxlength", MAX_LENGTH);

        const counter = document.createElement("div");

        counter.className = "pinnacle-bottleneck-counter";

        counter.setAttribute("aria-live", "polite");

        input.insertAdjacentElement("afterend", counter);

        function updateCounter() {
            const characterCount = input.value.length;

            counter.textContent =
                `${characterCount} / ${MAX_LENGTH} characters`;

            counter.classList.toggle(
                "pinnacle-counter-warning",
                characterCount >= 100 &&
                characterCount < MAX_LENGTH
            );

            counter.classList.toggle(
                "pinnacle-counter-limit",
                characterCount >= MAX_LENGTH
            );

            if (characterCount === MAX_LENGTH) {
                counter.textContent += " — Limit reached";
            }

            if (characterCount > MAX_LENGTH) {
                counter.textContent += " — Limit exceeded";
            }
        }

        input.addEventListener("input", updateCounter);

        input.addEventListener("focus", updateCounter);

        input.addEventListener("change", updateCounter);

        // Display the count for existing saved values.
        updateCounter();
    }

    function initializeBottleneckFields() {
        if (!isAgentTicketPage()) {
            return;
        }

        findBottleneckInputs().forEach(initializeField);
    }

    function initialize() {
        console.info(
            "[Pinnacle Helpdesk] Bottleneck validation loaded."
        );

        initializeBottleneckFields();

        let scheduled = false;

        const observer = new MutationObserver(() => {
            if (scheduled) {
                return;
            }

            scheduled = true;

            requestAnimationFrame(() => {
                scheduled = false;
                initializeBottleneckFields();
            });
        });

        observer.observe(document.body, {
            childList: true,
            subtree: true
        });

        window.addEventListener(
            "popstate",
            initializeBottleneckFields
        );
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initialize,
            { once: true }
        );
    } else {
        initialize();
    }
})();