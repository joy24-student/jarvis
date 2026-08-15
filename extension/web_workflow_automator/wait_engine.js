/**
 * JARVIS Smart Wait Engine
 * Executes intelligent wait conditions for reliable web macro automation.
 */
const JARVIS_WaitEngine = {
  
  async waitUntil(waitConfig) {
    const { type, selectors, text, url, jsCondition, timeoutMs = 30000 } = waitConfig;
    const startTime = Date.now();

    console.log(`[JARVIS Wait Engine] Executing Wait: ${type}`, waitConfig);

    switch (type) {
      case "WAIT_AI_COMPLETE":
        return await JARVIS_AIDetector.waitForAICompletion(timeoutMs);

      case "WAIT_ELEMENT_VISIBLE":
        return await this.pollUntil(() => {
          const el = JARVIS_SelectorEngine.resolveElement(selectors);
          return el && JARVIS_SelectorEngine.isVisible(el);
        }, timeoutMs);

      case "WAIT_ELEMENT_HIDDEN":
        return await this.pollUntil(() => {
          const el = JARVIS_SelectorEngine.resolveElement(selectors);
          return !el || !JARVIS_SelectorEngine.isVisible(el);
        }, timeoutMs);

      case "WAIT_TEXT":
        return await this.pollUntil(() => {
          return document.body.innerText.includes(text);
        }, timeoutMs);

      case "WAIT_URL":
        return await this.pollUntil(() => {
          return window.location.href.includes(url);
        }, timeoutMs);

      case "WAIT_CUSTOM_JS":
        return await this.pollUntil(() => {
          try {
            return eval(jsCondition);
          } catch (e) {
            return false;
          }
        }, timeoutMs);

      default:
        // Default fixed delay fallback if specified
        const delay = waitConfig.delayMs || 1000;
        await new Promise(r => setTimeout(r, delay));
        return true;
    }
  },

  pollUntil(conditionFn, timeoutMs) {
    return new Promise((resolve) => {
      const startTime = Date.now();
      const interval = setInterval(() => {
        if (conditionFn()) {
          clearInterval(interval);
          resolve(true);
        } else if (Date.now() - startTime >= timeoutMs) {
          clearInterval(interval);
          resolve(false);
        }
      }, 250);
    });
  }
};

window.JARVIS_WaitEngine = JARVIS_WaitEngine;
