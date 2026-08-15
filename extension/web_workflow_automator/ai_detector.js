/**
 * JARVIS AI Generation Detection Engine
 * Determines when AI generation is complete across ChatGPT, Claude, Gemini, AI Studio, DeepSeek.
 */
const JARVIS_AIDetector = {
  
  isAIGenerating() {
    // 1. Check for Stop / Cancel Generating Buttons
    const stopBtns = document.querySelectorAll('button[aria-label*="Stop"], button[aria-label*="Cancel"], .stop-button, [data-testid="stop-button"], button.stop');
    for (const btn of stopBtns) {
      if (JARVIS_SelectorEngine.isVisible(btn)) return true;
    }

    // 2. Check for Streaming Cursors & Pulsing Elements
    const streamingCursors = document.querySelectorAll('.result-streaming, .streaming, .result-thinking, .loading-indicator, mat-spinner, [role="progressbar"]');
    for (const el of streamingCursors) {
      if (JARVIS_SelectorEngine.isVisible(el)) return true;
    }

    return false;
  },

  waitForAICompletion(timeoutMs = 60000, silenceDurationMs = 1200) {
    return new Promise((resolve) => {
      const startTime = Date.now();
      let lastMutationTime = Date.now();

      const observer = new MutationObserver(() => {
        lastMutationTime = Date.now();
      });

      observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true
      });

      const checkInterval = setInterval(() => {
        const elapsed = Date.now() - startTime;
        const timeSinceMutation = Date.now() - lastMutationTime;
        const generating = this.isAIGenerating();

        // Condition for completion: NOT generating AND DOM mutation silent for > silenceDurationMs
        if (!generating && timeSinceMutation >= silenceDurationMs) {
          clearInterval(checkInterval);
          observer.disconnect();
          console.log("[JARVIS AI Detector] AI Generation Completed!");
          resolve(true);
        }

        if (elapsed >= timeoutMs) {
          clearInterval(checkInterval);
          observer.disconnect();
          console.warn("[JARVIS AI Detector] Timeout reached waiting for AI completion.");
          resolve(false);
        }
      }, 300);
    });
  }
};

window.JARVIS_AIDetector = JARVIS_AIDetector;
