/**
 * JARVIS High-Precision Event Recorder Engine
 */
(function () {
  let isRecording = false;

  let inputDebounceTimer = null;
  let pendingInputStep = null;

  function flushPendingInput() {
    if (inputDebounceTimer) {
      clearTimeout(inputDebounceTimer);
      inputDebounceTimer = null;
    }
    if (pendingInputStep) {
      recordStep(pendingInputStep);
      pendingInputStep = null;
    }
  }

  // Listen for messages from background script
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === "START_RECORDING") {
      isRecording = true;
      pendingInputStep = null;
      console.log("[JARVIS Recorder] 🔴 Recording Started.");
      sendResponse({ status: "recording" });
    } else if (msg.action === "STOP_RECORDING") {
      flushPendingInput();
      isRecording = false;
      console.log("[JARVIS Recorder] ⏹ Recording Stopped.");
      sendResponse({ status: "stopped" });
    }
  });

  // Check initial recording state
  chrome.storage.local.get(["isRecording"], (data) => {
    isRecording = !!data.isRecording;
  });

  function recordStep(step) {
    if (!isRecording) return;
    step.timestamp = new Date().toISOString();
    step.url = window.location.href;
    console.log("[JARVIS Recorder] Step Recorded:", step);
    
    chrome.runtime.sendMessage({
      action: "STEP_RECORDED",
      step: step
    });
  }

  // 1. Capture Click Events (Flush pending input first)
  document.addEventListener("click", (e) => {
    if (!isRecording) return;
    const target = e.target;
    // Skip recording extension UI clicks if any
    if (target.closest("#jarvis-automator-ui")) return;

    // Flush any pending text input before capturing click
    flushPendingInput();

    const selectors = JARVIS_SelectorEngine.buildSelectors(target);
    recordStep({
      type: "click",
      selectors: selectors,
      tagName: target.tagName.toLowerCase(),
      text: target.innerText ? target.innerText.trim().slice(0, 40) : ""
    });
  }, true);

  // 2. Capture Input Events (Debounced with pending tracking)
  document.addEventListener("input", (e) => {
    if (!isRecording) return;
    const target = e.target;
    clearTimeout(inputDebounceTimer);
    
    const selectors = JARVIS_SelectorEngine.buildSelectors(target);
    const val = target.value !== undefined ? target.value : (target.innerText || target.textContent || "");
    
    pendingInputStep = {
      type: "input",
      selectors: selectors,
      text: val,
      tagName: target.tagName.toLowerCase()
    };

    inputDebounceTimer = setTimeout(() => {
      flushPendingInput();
    }, 500);
  }, true);

  // 3. Capture Copy / Paste Events
  document.addEventListener("copy", (e) => {
    if (!isRecording) return;
    flushPendingInput();
    const selectedText = window.getSelection().toString().trim();
    if (selectedText) {
      recordStep({
        type: "copy",
        text: selectedText
      });
    }
  }, true);

})();
