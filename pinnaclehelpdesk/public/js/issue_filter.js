(function () {
  "use strict";

  // Prevent duplicate initialization.
  if (window.__pinnacleIssueFilterInitialized) {
    return;
  }

  window.__pinnacleIssueFilterInitialized = true;

  const SEARCH_API = "/api/method/frappe.desk.search.search_link";

  const ISSUE_API = "/api/method/pinnaclehelpdesk.api.issue.get_issues";

  const originalFetch = window.fetch.bind(window);

  /**
   * Extract the current ticket ID from the Helpdesk route.
   */
  function getCurrentTicketId() {
    const match = window.location.pathname.match(
      /^\/helpdesk\/tickets\/([^/]+)\/?$/,
    );

    return match ? decodeURIComponent(match[1]) : null;
  }

  /**
   * Fetch the ticket's current team from the backend.
   */
  async function getTicketTeam(ticketId, signal) {
    const params = new URLSearchParams({
      ticket_id: ticketId,
    });

    const response = await originalFetch(`${ISSUE_API}?${params.toString()}`, {
      method: "GET",
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
      },
      signal,
    });

    if (!response.ok) {
      throw new Error(`Unable to fetch ticket team: ${response.status}`);
    }

    const result = await response.json();

    return result.message?.team || null;
  }

  /**
   * Intercept only HD Issue Link search requests.
   */
  window.fetch = async function (input, options) {
    const url = typeof input === "string" ? input : input?.url || String(input);

    const requestUrl = new URL(url, window.location.origin);

    // Preserve all unrelated requests.
    if (
      requestUrl.origin !== window.location.origin ||
      requestUrl.pathname !== SEARCH_API ||
      !options ||
      String(options.method).toUpperCase() !== "POST" ||
      typeof options.body !== "string"
    ) {
      return originalFetch(input, options);
    }

    let payload;

    try {
      payload = JSON.parse(options.body);
    } catch {
      return originalFetch(input, options);
    }

    // Apply filtering only to HD Issue.
    if (payload.doctype !== "HD Issue") {
      return originalFetch(input, options);
    }

    const ticketId = getCurrentTicketId();

    // Do not affect searches outside existing agent tickets.
    if (!ticketId) {
      return originalFetch(input, options);
    }

    try {
      const team = await getTicketTeam(ticketId, options.signal);

      // Prevent stale requests when navigating between tickets.
      if (getCurrentTicketId() !== ticketId) {
        throw new DOMException("Ticket changed", "AbortError");
      }

      // Preserve existing filters.
      payload.filters = {
        ...(payload.filters || {}),
        ...(team ? { team: team } : { name: ["=", ""] }),
      };

      console.info("[Pinnacle Issue] Applied filter:", {
        ticket: ticketId,
        team: team,
        filters: payload.filters,
      });
    } catch (error) {
      if (error.name === "AbortError" || options.signal?.aborted) {
        throw error;
      }

      console.error("[Pinnacle Issue] Unable to determine ticket team.", error);

      // Fail closed: never display unfiltered issues
      // when the ticket team cannot be determined.
      payload.filters = {
        name: ["=", ""],
      };
    }

    // Preserve original headers, credentials,
    // AbortSignal and other request options.
    return originalFetch(input, {
      ...options,
      body: JSON.stringify(payload),
    });
  };

  console.info("[Pinnacle Issue] Dynamic team-based filtering initialized.");
})();
