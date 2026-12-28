(function () {
  "use strict";

  const EVENT_NAME = "pinnacle_follow_up_reminder";

  if (window.__pinnacleFollowUpInitialized) {
    return;
  }

  window.__pinnacleFollowUpInitialized = true;

  let audioContext = null;

  const receivedNotifications = new Set();

  // ==========================================
  // Enable audio
  // ==========================================

  async function enableAudio() {
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;

      if (!AudioContext) {
        return;
      }

      if (!audioContext) {
        audioContext = new AudioContext();
      }

      if (audioContext.state === "suspended") {
        await audioContext.resume();
      }
    } catch (error) {
      console.warn("[Pinnacle] Audio initialization failed", error);
    }
  }

  document.addEventListener("pointerdown", enableAudio);

  document.addEventListener("keydown", enableAudio);

  // ==========================================
  // Notification beep
  // ==========================================

  function playBeep() {
    if (!audioContext || audioContext.state !== "running") {
      return;
    }

    const now = audioContext.currentTime;

    function tone(frequency, delay, duration) {
      const oscillator = audioContext.createOscillator();

      const gain = audioContext.createGain();

      oscillator.type = "sine";
      oscillator.frequency.value = frequency;

      oscillator.connect(gain);
      gain.connect(audioContext.destination);

      const start = now + delay;

      gain.gain.setValueAtTime(0.001, start);

      gain.gain.exponentialRampToValueAtTime(0.18, start + 0.01);

      gain.gain.exponentialRampToValueAtTime(0.001, start + duration);

      oscillator.start(start);
      oscillator.stop(start + duration);

      oscillator.onended = () => {
        oscillator.disconnect();
        gain.disconnect();
      };
    }

    // Three short reminder beeps.
    tone(880, 0, 0.2);
    tone(1100, 0.3, 0.2);
    tone(1320, 0.6, 0.35);
  }

  // ==========================================
  // Open ticket
  // ==========================================

  function openTicket(ticket) {
    window.focus();

    window.location.href = `/helpdesk/tickets/${encodeURIComponent(ticket)}`;
  }

  // ==========================================
  // Native desktop notification
  // ==========================================

  function showDesktopNotification(data) {
    if (!("Notification" in window)) {
      return false;
    }

    if (Notification.permission !== "granted") {
      return false;
    }

    try {
      const notification = new Notification(
        "Pinnacle Helpdesk — Follow Up Due",
        {
          body:
            `Ticket #${data.ticket}\n` +
            `${data.subject || ""}\n` +
            `Follow Up: ${data.formatted_follow_up}`,

          tag: `pinnacle-follow-up-${data.notification_id}`,

          requireInteraction: true,

          silent: audioContext?.state === "running",
        },
      );

      notification.onclick = () => {
        openTicket(data.ticket);
        notification.close();
      };

      return true;
    } catch (error) {
      console.warn("[Pinnacle] Desktop notification failed", error);

      return false;
    }
  }

  // ==========================================
  // In-app fallback notification
  // ==========================================

  function showInAppNotification(data) {
    const popup = document.createElement("div");

    popup.className = "pinnacle-follow-up-popup";

    popup.setAttribute("role", "alert");

    popup.innerHTML = `
            <strong>🔔 Follow Up Reminder</strong>

            <div class="follow-up-ticket"></div>

            <div class="follow-up-subject"></div>

            <div class="follow-up-time"></div>

            <div class="follow-up-actions">
                <button type="button" class="follow-up-open">
                    View Ticket
                </button>

                <button type="button" class="follow-up-close">
                    Dismiss
                </button>
            </div>
        `;

    popup.querySelector(".follow-up-ticket").textContent =
      `Ticket #${data.ticket}`;

    popup.querySelector(".follow-up-subject").textContent = data.subject || "";

    popup.querySelector(".follow-up-time").textContent =
      `Scheduled: ${data.formatted_follow_up}`;

    popup.querySelector(".follow-up-open").onclick = () =>
      openTicket(data.ticket);

    popup.querySelector(".follow-up-close").onclick = () => popup.remove();

    document.body.appendChild(popup);
  }

  // ==========================================
  // Realtime event handler
  // ==========================================

  function handleFollowUp(data) {
    if (!data || !data.ticket || !data.notification_id) {
      return;
    }

    if (receivedNotifications.has(data.notification_id)) {
      return;
    }

    receivedNotifications.add(data.notification_id);

    if (receivedNotifications.size > 500) {
      receivedNotifications.delete(receivedNotifications.values().next().value);
    }

    const displayed = showDesktopNotification(data);

    if (!displayed) {
      showInAppNotification(data);
    }

    playBeep();

    console.info("[Pinnacle] Follow-up reminder:", data.ticket);
  }

  // ==========================================
  // Notification permission button
  // ==========================================

  function createPermissionButton() {
    if (!("Notification" in window) || !window.isSecureContext) {
      return;
    }

    if (Notification.permission !== "default") {
      return;
    }

    const button = document.createElement("button");

    button.id = "pinnacle-enable-follow-up-notifications";

    button.textContent = "🔔 Enable Follow Up Notifications";

    button.addEventListener("click", async () => {
      // Request permission directly from user gesture.
      const permissionRequest = Notification.requestPermission();

      await enableAudio();

      const permission = await permissionRequest;

      if (permission !== "default") {
        button.remove();
      }
    });

    document.body.appendChild(button);
  }

  // ==========================================
  // Helpdesk Socket.IO Integration
  // ==========================================

  let registeredSocket = null;

  function getHelpdeskSocket() {
    const appElement = document.querySelector("#app");

    if (!appElement) {
      return null;
    }

    const vueApp = appElement.__vue_app__;

    if (!vueApp) {
      return null;
    }

    return vueApp.config?.globalProperties?.$socket || null;
  }

  function initializeRealtime() {
    const socket = getHelpdeskSocket();

    if (!socket || typeof socket.on !== "function") {
      return false;
    }

    // Prevent duplicate event registration.
    if (registeredSocket === socket) {
      return true;
    }

    // Remove our listener from the previous socket.
    if (registeredSocket) {
      registeredSocket.off(EVENT_NAME, handleFollowUp);
    }

    // Register follow-up reminder event.
    socket.on(EVENT_NAME, handleFollowUp);

    registeredSocket = socket;

    console.info("[Pinnacle] Helpdesk realtime listener registered.");

    console.info("[Pinnacle] Socket connected:", socket.connected);

    console.info("[Pinnacle] Socket namespace:", socket.nsp);

    return true;
  }

  function initialize() {
    createPermissionButton();

    let attempts = 0;

    const timer = setInterval(() => {
      attempts++;

      if (initializeRealtime()) {
        clearInterval(timer);

        console.info("[Pinnacle] Follow-up notification system ready.");
      } else if (attempts >= 120) {
        clearInterval(timer);

        console.error("[Pinnacle] Unable to locate Helpdesk Socket.IO client.");
      }
    }, 500);
  }

  // ==========================================
  // Start notification system
  // ==========================================

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }

  // ==========================================
  // Browser testing
  // ==========================================

  window.pinnacleTestFollowUp = function () {
    handleFollowUp({
      ticket: "0208",
      subject: "GST Registration Issue",
      formatted_follow_up: new Date().toLocaleString(),

      notification_id: `TEST-${Date.now()}`,
    });
  };

  window.pinnacleTestFollowUpBeep = playBeep;
})();
