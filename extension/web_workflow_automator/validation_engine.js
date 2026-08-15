/**
 * JARVIS Validation & Error Recovery Self-Healing Engine
 */
const JARVIS_ValidationEngine = {

  async executeWithSelfHealing(stepActionFn, maxRetries = 3, delayMs = 1000) {
    let lastError = null;

    for (let attempt = 1; attempt <= maxRetries; attempt++) {
      try {
        console.log(`[JARVIS Self-Healing] Executing Step Action (Attempt ${attempt}/${maxRetries})...`);
        const result = await stepActionFn();
        if (result) return { success: true, attempt, result };
      } catch (err) {
        lastError = err;
        console.warn(`[JARVIS Self-Healing] Attempt ${attempt} failed:`, err);
      }

      if (attempt < maxRetries) {
        await new Promise(r => setTimeout(r, delayMs));
      }
    }

    return {
      success: false,
      error: lastError ? lastError.message : "Step execution failed after maximum retries."
    };
  }
};

window.JARVIS_ValidationEngine = JARVIS_ValidationEngine;
