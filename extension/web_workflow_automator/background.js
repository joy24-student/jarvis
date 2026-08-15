/**
 * JARVIS Extension Background Service Worker
 * Handles Recording, Macro Execution, AI Vision Crop, Page Summarizer, and Ad Blocker
 */

let activeRecording = [];
let isRecording = false;

// Open SidePanel when extension icon is clicked
if (chrome.sidePanel && chrome.sidePanel.setPanelBehavior) {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
}

// Listen for message events from Content Scripts, Popup, or SidePanel
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "START_RECORDING") {
    isRecording = true;
    activeRecording = [];
    chrome.storage.local.set({ isRecording: true, activeRecording: [] });

    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]) chrome.tabs.sendMessage(tabs[0].id, { action: "START_RECORDING" });
    });
    sendResponse({ status: "recording_started" });
  }

  else if (msg.action === "STOP_RECORDING") {
    isRecording = false;
    chrome.storage.local.set({ isRecording: false, lastMacro: activeRecording });

    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]) chrome.tabs.sendMessage(tabs[0].id, { action: "STOP_RECORDING" });
    });
    sendResponse({ status: "recording_stopped", steps: activeRecording });
  }

  else if (msg.action === "STEP_RECORDED") {
    if (isRecording && msg.step) {
      activeRecording.push(msg.step);
      chrome.storage.local.set({ activeRecording: activeRecording });
    }
  }

  else if (msg.action === "PLAY_MACRO") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs[0]) {
        chrome.tabs.sendMessage(tabs[0].id, {
          action: "EXECUTE_MACRO",
          macro: msg.macro,
          variables: msg.variables
        }, (resp) => {
          sendResponse(resp);
        });
      }
    });
    return true;
  }

  else if (msg.action === "CROP_VISION_ANALYZE") {
    chrome.tabs.captureVisibleTab(null, { format: "png" }, async (dataUrl) => {
      if (!dataUrl) {
        sendResponse({ status: "error", message: "Failed to capture tab screenshot." });
        return;
      }

      try {
        const res = await fetch("http://localhost:5050/api/vision/crop_analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            image_b64: dataUrl,
            rect: msg.rect,
            prompt: msg.prompt || "Analyze this cropped screen region in detail and perform OCR if text is present."
          })
        });

        if (res.ok) {
          const resultData = await res.json();
          sendResponse({ status: "ok", analysis: resultData.analysis });
        } else {
          sendResponse({ status: "error", message: "JARVIS Vision API error: " + res.status });
        }
      } catch (err) {
        sendResponse({ status: "error", message: "Cannot connect to JARVIS Server: " + err.message });
      }
    });
    return true;
  }

  else if (msg.action === "SUMMARIZE_PAGE") {
    fetch("http://localhost:5050/api/browser/summarize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: msg.url,
        title: msg.title,
        text: msg.text
      })
    })
    .then(r => r.json())
    .then(data => sendResponse({ status: "ok", summary: data.summary }))
    .catch(err => sendResponse({ status: "error", message: err.message }));
    return true;
  }

  else if (msg.action === "GENERATE_AI_CONTENT") {
    fetch("http://localhost:5050/api/ai/generate_content", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt: msg.prompt,
        context: msg.context
      })
    })
    .then(r => r.json())
    .then(data => sendResponse({ status: "ok", content: data.content }))
    .catch(err => sendResponse({ status: "error", message: err.message }));
    return true;
  }
});
