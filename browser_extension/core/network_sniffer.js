/**
 * JARVIS Supreme Web Suite — Network REST API Sniffer
 * Intercepts window.fetch & XMLHttpRequest to capture REST API calls and response payloads.
 */

(function () {
  const origFetch = window.fetch;
  if (origFetch) {
    window.fetch = async function (...args) {
      const url = typeof args[0] === "string" ? args[0] : (args[0] ? args[0].url : "");
      const opts = args[1] || {};
      const method = (opts.method || "GET").toUpperCase();

      try {
        const response = await origFetch.apply(this, args);
        const clone = response.clone();
        
        if (url && (url.includes("/api/") || url.includes(".json") || response.headers.get("content-type")?.includes("application/json"))) {
          clone.text().then(text => {
            notifyNetworkApi({
              type: "NETWORK_API_SNIFFED",
              url: url,
              method: method,
              status: response.status,
              response_snippet: text.slice(0, 1000),
              timestamp: Date.now()
            });
          }).catch(() => {});
        }
        return response;
      } catch (err) {
        return origFetch.apply(this, args);
      }
    };
  }

  function notifyNetworkApi(data) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: data
      });
    }
  }

})();
