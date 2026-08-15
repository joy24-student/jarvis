/**
 * JARVIS Autonomous Event Player Engine
 * Replays macro steps with 7-tier selector resolution, smart wait logic, and self-healing.
 */
const JARVIS_Player = {
  
  async executeMacro(macro, variables = {}) {
    console.log(`[JARVIS Player] Starting Macro Execution: "${macro.name}"`, macro);
    const steps = macro.steps ? [...macro.steps] : [];

    for (let i = 0; i < steps.length; i++) {
      const step = steps[i];
      console.log(`[JARVIS Player] Executing Step ${i + 1}/${steps.length}: ${step.type}`, step);

      const success = await this.executeStep(step, variables);
      if (!success) {
        console.error(`[JARVIS Player] Step ${i + 1} (${step.type}) Failed. Aborting execution.`);
        return { status: "FAILED", failedStepIndex: i, step };
      }
    }

    console.log(`[JARVIS Player] Macro "${macro.name}" Executed Successfully!`);
    return { status: "SUCCESS" };
  },

  async executeStep(step, variables = {}) {
    const self = this;

    const res = await JARVIS_ValidationEngine.executeWithSelfHealing(async () => {
      switch (step.type) {
        case "navigate":
          return await JARVIS_NavigationEngine.navigateTo(step.url);

        case "click": {
          const el = JARVIS_SelectorEngine.resolveElement(step.selectors);
          if (!el) throw new Error("Element not found for click");

          el.scrollIntoView({ behavior: "smooth", block: "center" });
          el.click();

          // Rapid 30ms step completion tick
          await new Promise(r => setTimeout(r, 30));
          return true;
        }

        case "input": {
          const el = JARVIS_SelectorEngine.resolveElement(step.selectors);
          if (!el) throw new Error("Element not found for input");
          
          let text = step.text || "";
          text = self.substituteVariables(text, variables);
          
          // Step Completion Logic for Input: Inject and verify completion via polling
          return await JARVIS_ClipboardEngine.injectValueWithCompletion(el, text, 3000);
        }

        case "copy": {
          const el = step.selectors ? JARVIS_SelectorEngine.resolveElement(step.selectors) : document.activeElement;
          const text = await JARVIS_ClipboardEngine.copyFromElement(el);
          variables["previous_output"] = text;
          return true;
        }

        case "checkpoint": {
          console.log(`[JARVIS Player] 🛑 Checkpoint Gate Reached: "${step.stage_name || 'Stage Review'}"`);
          // Scroll page and pause briefly for visual review
          window.scrollTo({ top: step.scroll_offset || 0, behavior: 'smooth' });
          await new Promise(r => setTimeout(r, 2000));
          return true;
        }

        case "wait_ai_complete":
          return await JARVIS_AIDetector.waitForAICompletion(step.timeoutMs || 60000);

        case "wait":
          return await JARVIS_WaitEngine.waitUntil(step);

        default:
          console.warn(`[JARVIS Player] Unknown step type: ${step.type}`);
          return true;
      }
    }, 3, 1000);

    return res.success;
  },

  substituteVariables(text, variables = {}) {
    if (!text || typeof text !== "string") return text;

    let result = text;
    // Replace standard tokens: {topic}, {today}, {uuid}, {timestamp}
    result = result.replace(/\{today\}/g, new Date().toISOString().split("T")[0]);
    result = result.replace(/\{timestamp\}/g, new Date().toISOString());
    result = result.replace(/\{uuid\}/g, Math.random().toString(36).substring(2, 9));

    // Replace custom variables
    for (const [key, value] of Object.entries(variables)) {
      const reg = new RegExp(`\\{${key}\\}`, "g");
      result = result.replace(reg, value);
    }

    return result;
  }
};

window.JARVIS_Player = JARVIS_Player;

// Listen for execution commands from background service worker
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "EXECUTE_MACRO") {
    JARVIS_Player.executeMacro(msg.macro, msg.variables).then(res => {
      sendResponse(res);
    });
    return true;
  }
  else if (msg.action === "START_CROP_TOOL") {
    if (window.JARVIS_ScreenshotEngine) {
      window.JARVIS_ScreenshotEngine.startCropTool((rect) => {
        chrome.runtime.sendMessage({ action: "CROP_VISION_ANALYZE", rect }, (res) => {
          if (res && res.analysis) {
            alert("🤖 JARVIS AI Vision Analysis:\n\n" + res.analysis);
          } else if (res && res.message) {
            alert("❌ Vision Error: " + res.message);
          }
        });
      });
    }
  }
});
