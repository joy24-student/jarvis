document.addEventListener("DOMContentLoaded", () => {
  const recordBtn = document.getElementById("record-btn");
  const stopBtn = document.getElementById("stop-btn");
  const sidepanelBtn = document.getElementById("sidepanel-btn");
  const cropVisionBtn = document.getElementById("crop-vision-btn");
  const summarizeBtn = document.getElementById("summarize-btn");
  const aiContentBtn = document.getElementById("ai-content-btn");
  const adblockToggle = document.getElementById("adblock-toggle");
  const adblockBadge = document.getElementById("adblock-badge");
  const outputLog = document.getElementById("output-log");

  function showLog(text) {
    outputLog.style.display = "block";
    outputLog.textContent = text;
  }

  // Load AdBlocker & Recording state
  chrome.storage.local.get(["isRecording", "adBlockerEnabled"], (data) => {
    if (data.isRecording) {
      recordBtn.style.display = "none";
      stopBtn.style.display = "block";
    }
    const isAdBlockOn = data.adBlockerEnabled !== false;
    adblockToggle.checked = isAdBlockOn;
    updateAdblockBadge(isAdBlockOn);
  });

  function updateAdblockBadge(enabled) {
    if (enabled) {
      adblockBadge.textContent = "SHIELD ACTIVE";
      adblockBadge.className = "badge badge-active";
    } else {
      adblockBadge.textContent = "SHIELD OFF";
      adblockBadge.className = "badge badge-disabled";
    }
  }

  adblockToggle.addEventListener("change", (e) => {
    const enabled = e.target.checked;
    chrome.storage.local.set({ adBlockerEnabled: enabled }, () => {
      updateAdblockBadge(enabled);
    });
  });

  recordBtn.addEventListener("click", () => {
    chrome.runtime.sendMessage({ action: "START_RECORDING" }, () => {
      recordBtn.style.display = "none";
      stopBtn.style.display = "block";
    });
  });

  stopBtn.addEventListener("click", () => {
    chrome.runtime.sendMessage({ action: "STOP_RECORDING" }, () => {
      stopBtn.style.display = "none";
      recordBtn.style.display = "block";
    });
  });

  sidepanelBtn.addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && chrome.sidePanel) {
      chrome.sidePanel.open({ tabId: tab.id });
    }
  });

  // AI Vision Image Crop Button
  cropVisionBtn.addEventListener("click", async () => {
    showLog("📐 Starting crop tool... Select any region on screen.");
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab) {
      chrome.tabs.sendMessage(tab.id, { action: "START_CROP_TOOL" });
    }
  });

  // Page Summarizer Button
  summarizeBtn.addEventListener("click", async () => {
    showLog("📄 Extracting webpage content & generating AI summary...");
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab) {
      chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: () => ({
          url: window.location.href,
          title: document.title,
          text: document.body ? document.body.innerText.slice(0, 8000) : ""
        })
      }, (results) => {
        if (results && results[0] && results[0].result) {
          const pageData = results[0].result;
          chrome.runtime.sendMessage({
            action: "SUMMARIZE_PAGE",
            url: pageData.url,
            title: pageData.title,
            text: pageData.text
          }, (response) => {
            if (response && response.status === "ok") {
              showLog(`✅ PAGE SUMMARY:\n\n${response.summary}`);
            } else {
              showLog(`❌ Error: ${response ? response.message : "Failed to summarize page."}`);
            }
          });
        }
      });
    }
  });

  // Generate AI Content Button
  aiContentBtn.addEventListener("click", async () => {
    const prompt = window.prompt("Enter AI Content Prompt (e.g. Write a professional email reply or summary):");
    if (!prompt) return;

    showLog("✨ Generating AI Content...");
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    
    let contextText = "";
    if (tab) {
      try {
        const res = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: () => window.getSelection().toString() || document.body.innerText.slice(0, 3000)
        });
        if (res && res[0]) contextText = res[0].result;
      } catch (e) {}
    }

    chrome.runtime.sendMessage({
      action: "GENERATE_AI_CONTENT",
      prompt: prompt,
      context: contextText
    }, (response) => {
      if (response && response.status === "ok") {
        showLog(`✨ AI GENERATED CONTENT:\n\n${response.content}`);
      } else {
        showLog(`❌ Error: ${response ? response.message : "Failed to generate content."}`);
      }
    });
  });
});
