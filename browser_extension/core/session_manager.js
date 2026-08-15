/**
 * JARVIS Supreme Web Suite — Session & Cookie Manager
 * Exports active domain cookies & auth session to JARVIS Python backend.
 */

(function () {

  function exportSessionCookies() {
    if (typeof chrome !== "undefined" && chrome.cookies) {
      chrome.cookies.getAll({ url: window.location.href }, (cookies) => {
        const cookieDict = {};
        (cookies || []).forEach(c => {
          cookieDict[c.name] = c.value;
        });

        chrome.runtime.sendMessage({
          target: "JARVIS_BACKEND",
          data: {
            type: "COOKIES_EXPORTED",
            url: window.location.href,
            domain: window.location.hostname,
            cookies: cookieDict,
            timestamp: Date.now()
          }
        });
      });
    }
  }

  // Expose command
  if (typeof chrome !== "undefined" && chrome.runtime) {
    chrome.runtime.onMessage.addListener((cmd, sender, sendResponse) => {
      if (cmd.action === "EXPORT_COOKIES") {
        exportSessionCookies();
        sendResponse({ success: true, message: "Exporting session cookies to JARVIS" });
      }
      return true;
    });
  }

})();
