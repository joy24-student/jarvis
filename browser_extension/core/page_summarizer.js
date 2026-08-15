/**
 * JARVIS Supreme Web Suite — Automatic Page Summarizer Engine
 * Scans webpage content on load, extracts key text, and prepares AI summary for SidePanel & JARVIS.
 */

(function () {

  function extractMainContent() {
    // Try main article containers first
    const selectors = ["article", "main", ".article-content", ".post-content", ".content", "#content", "body"];
    let bestEl = null;

    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el && el.innerText && el.innerText.length > 200) {
        bestEl = el;
        break;
      }
    }

    if (!bestEl) bestEl = document.body;

    const rawText = (bestEl.innerText || "").replace(/\s+/g, " ").trim();
    if (rawText.length < 150) return null;

    const title = document.title || "";
    const snippet = rawText.slice(0, 1500);

    return {
      title: title,
      url: window.location.href,
      snippet: snippet,
      char_count: rawText.length,
      word_count: rawText.split(" ").length
    };
  }

  function sendPageSummaryToJarvis() {
    const data = extractMainContent();
    if (!data) return;

    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: {
          type: "PAGE_SCANNED_SUMMARY",
          ...data,
          timestamp: Date.now()
        }
      });
    }
  }

  // Trigger scanning after page settles
  if (document.readyState === "complete") {
    setTimeout(sendPageSummaryToJarvis, 1500);
  } else {
    window.addEventListener("load", () => setTimeout(sendPageSummaryToJarvis, 1500));
  }

})();
