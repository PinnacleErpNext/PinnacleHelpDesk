(function () {
    "use strict";

    // Prevent duplicate initialization.
    if (window.__pinnacleHelpdeskInitialized) {
        return;
    }

    window.__pinnacleHelpdeskInitialized = true;

    const TAG_ROW_SELECTOR =
        "div.flex.items-start.gap-2.pt-1";

    const HIDDEN_CLASS = "pinnacle-hide-ticket-tags";

    function isAgentTicketPage() {
        return /^\/helpdesk\/tickets\/[^/]+\/?$/.test(
            window.location.pathname
        );
    }

    function hideTicketTags() {
        const rows = document.querySelectorAll(
            TAG_ROW_SELECTOR
        );

        rows.forEach((row) => {
            if (!isAgentTicketPage()) {
                row.classList.remove(HIDDEN_CLASS);
                return;
            }

            const label = Array.from(row.children).find(
                (element) =>
                    element.textContent.trim() === "Tags"
            );

            if (!label) {
                return;
            }

            row.classList.add(HIDDEN_CLASS);
        });
    }

    function initialize() {
        console.info(
            "[Pinnacle Helpdesk] Custom frontend loaded."
        );

        hideTicketTags();

        let scheduled = false;

        const observer = new MutationObserver(() => {
            if (scheduled) {
                return;
            }

            scheduled = true;

            requestAnimationFrame(() => {
                scheduled = false;
                hideTicketTags();
            });
        });

        observer.observe(document.body, {
            childList: true,
            subtree: true,
            characterData: true,
        });

        window.addEventListener(
            "popstate",
            hideTicketTags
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