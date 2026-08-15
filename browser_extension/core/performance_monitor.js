/**
 * JARVIS Supreme Web Suite — Web Performance & Memory Monitor
 * Measures DOM load time, TTFB, layout shifts, and JS memory usage.
 */

(function () {

  function measureVitals() {
    if (!window.performance || !window.performance.timing) return;

    const t = window.performance.timing;
    const ttfb = t.responseStart - t.requestStart;
    const domLoadTime = t.domContentLoadedEventEnd - t.navigationStart;
    const fullLoadTime = t.loadEventEnd - t.navigationStart;

    let jsMemoryMb = 0;
    if (window.performance.memory) {
      jsMemoryMb = Math.round(window.performance.memory.usedJSHeapSize / (1024 * 1024));
    }

    // Warn JARVIS if memory or load time is excessive
    if (fullLoadTime > 6000 || jsMemoryMb > 300) {
      notifyPerformance({
        type: "PERFORMANCE_WARN",
        ttfb_ms: ttfb,
        dom_load_ms: domLoadTime,
        full_load_ms: fullLoadTime,
        js_memory_mb: jsMemoryMb,
        url: window.location.href,
        timestamp: Date.now()
      });
    }
  }

  function notifyPerformance(data) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: data
      });
    }
  }

  window.addEventListener("load", () => setTimeout(measureVitals, 2000));

})();
