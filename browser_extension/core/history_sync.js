/**
 * JARVIS Supreme Web Suite — History Sync Engine
 * Captures browsing history, page titles, visit times, and streams to JARVIS database.
 */

(function () {
  let pageStartTime = Date.now();
  let lastRecordedUrl = "";
  let lastRecordedTitle = "";
  let historyRecordTimer = null;

  function scheduleHistoryRecord() {
    clearTimeout(historyRecordTimer);
    historyRecordTimer = setTimeout(recordPageVisit, 250);
  }

  function recordPageVisit() {
    const url = window.location.href;
    const title = document.title || url;

    // Ignore internal extension pages or blank tabs
    if (url.startsWith("chrome://") || url.startsWith("edge://") || url.startsWith("about:")) {
      return;
    }

    if (url === lastRecordedUrl && title === lastRecordedTitle) {
      return;
    }

    lastRecordedUrl = url;
    lastRecordedTitle = title;

    notifyHistoryToJarvis({
      type: "HISTORY_RECORDED",
      url: url,
      title: title,
      domain: window.location.hostname,
      timestamp: Date.now()
    });
  }

  function notifyHistoryToJarvis(data) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: data
      });
    }
  }

  if (document.readyState === "complete") {
    recordPageVisit();
  } else {
    window.addEventListener("load", recordPageVisit);
  }

  // Track SPA navigation and hash changes for modern single-page apps
  const originalPushState = history.pushState;
  const originalReplaceState = history.replaceState;
  history.pushState = function (...args) {
    const result = originalPushState.apply(this, args);
    scheduleHistoryRecord();
    return result;
  };
  history.replaceState = function (...args) {
    const result = originalReplaceState.apply(this, args);
    scheduleHistoryRecord();
    return result;
  };
  window.addEventListener("popstate", scheduleHistoryRecord);
  window.addEventListener("hashchange", scheduleHistoryRecord);

  // Update title changes (for Single Page Apps like YouTube/Twitter)
  let lastTitle = document.title;
  const titleObserver = new MutationObserver(() => {
    if (document.title !== lastTitle) {
      lastTitle = document.title;
      recordPageVisit();
    }
  });

  const titleEl = document.querySelector("title");
  if (titleEl) {
    titleObserver.observe(titleEl, { childList: true, characterData: true, subtree: true });
  }

})();
