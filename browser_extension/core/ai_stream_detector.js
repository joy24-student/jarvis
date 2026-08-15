/** Detect completion of common streaming AI responses and notify JARVIS. */
(function () {
  let wasStreaming = false;
  let settleTimer = null;

  function streamingNow() {
    return Boolean(document.querySelector("[data-is-streaming='true'],.result-streaming,.streaming"));
  }

  function latestResponseText() {
    const nodes = document.querySelectorAll("[data-message-author-role='assistant'],.markdown,.model-response-text");
    const last = nodes[nodes.length - 1];
    return last ? (last.innerText || last.textContent || "").trim() : "";
  }

  function inspect() {
    const nowStreaming = streamingNow();
    if (nowStreaming) {
      wasStreaming = true;
      clearTimeout(settleTimer);
    } else if (wasStreaming) {
      clearTimeout(settleTimer);
      settleTimer = setTimeout(() => {
        if (streamingNow()) return;
        wasStreaming = false;
        chrome.runtime.sendMessage({
          target: "JARVIS_BACKEND",
          data: { type: "AI_STREAM_COMPLETE", text: latestResponseText(), platform: location.hostname, timestamp: Date.now() }
        });
      }, 900);
    }
  }

  new MutationObserver(inspect).observe(document.documentElement, { childList: true, subtree: true, attributes: true });
  inspect();
})();
