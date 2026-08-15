/**
 * JARVIS Supreme Web Suite — Notification Reader Engine
 * Captures browser notifications, web toasts, alerts, and modal popups, sending them to JARVIS.
 */

(function () {

  // Intercept window Notification API
  if (window.Notification) {
    const OriginalNotification = window.Notification;
    window.Notification = function (title, options) {
      notifyJarvisNotification({
        type: "NOTIFICATION_READ",
        title: title,
        body: options ? (options.body || "") : "",
        icon: options ? (options.icon || "") : "",
        url: window.location.href,
        timestamp: Date.now()
      });
      return new OriginalNotification(title, options);
    };
    window.Notification.prototype = OriginalNotification.prototype;
    window.Notification.permission = OriginalNotification.permission;
    window.Notification.requestPermission = OriginalNotification.requestPermission;
  }

  // Scan on-screen toast notifications (e.g. Bootstrap, SweetAlert, Toastr, custom toasts)
  function scanOnScreenToasts() {
    const toastSelectors = [
      ".toast-message", ".swal2-title", ".swal2-html-container",
      "[role='alert']", ".alert-dismissible", ".notification-toast",
      ".toast-body", ".notification-content"
    ];

    toastSelectors.forEach(sel => {
      document.querySelectorAll(sel).forEach(el => {
        const text = (el.innerText || "").trim();
        if (text && text.length > 5 && !el.dataset.jarvisLogged) {
          el.dataset.jarvisLogged = "true";
          notifyJarvisNotification({
            type: "NOTIFICATION_READ",
            title: "Web Toast / Alert",
            body: text,
            url: window.location.href,
            timestamp: Date.now()
          });
        }
      });
    });
  }

  function notifyJarvisNotification(data) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: data
      });
    }
  }

  // Observe dynamically inserted toasts
  const toastObserver = new MutationObserver(() => scanOnScreenToasts());
  toastObserver.observe(document.documentElement, { childList: true, subtree: true });

})();
