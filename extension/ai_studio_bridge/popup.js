document.addEventListener("DOMContentLoaded", async () => {
  const statusElem = document.getElementById("server-status");
  const autoSubmitCheckbox = document.getElementById("auto-submit");
  const tgTokenInput = document.getElementById("tg-token");
  const tgChatIdInput = document.getElementById("tg-chat-id");
  const saveBtn = document.getElementById("save-btn");

  // Load saved settings from Chrome Storage
  chrome.storage.sync.get(["autoSubmit", "tgToken", "tgChatId"], (data) => {
    if (data.autoSubmit !== undefined) autoSubmitCheckbox.checked = data.autoSubmit;
    if (data.tgToken) tgTokenInput.value = data.tgToken;
    if (data.tgChatId) tgChatIdInput.value = data.tgChatId;
  });

  // Check connection to local JARVIS server
  async function checkServer() {
    try {
      const res = await fetch("http://localhost:5050/api/status", { method: "GET" });
      if (res.ok) {
        statusElem.textContent = "ONLINE";
        statusElem.className = "badge badge-online";
      } else {
        statusElem.textContent = "OFFLINE";
        statusElem.className = "badge badge-offline";
      }
    } catch {
      statusElem.textContent = "OFFLINE";
      statusElem.className = "badge badge-offline";
    }
  }

  checkServer();
  setInterval(checkServer, 5000);

  // Save Settings
  saveBtn.addEventListener("click", () => {
    const settings = {
      autoSubmit: autoSubmitCheckbox.checked,
      tgToken: tgTokenInput.value.trim(),
      tgChatId: tgChatIdInput.value.trim()
    };

    chrome.storage.sync.set(settings, async () => {
      saveBtn.textContent = "SAVED!";
      
      // Also notify local JARVIS server of updated Telegram credentials if present
      if (settings.tgToken) {
        try {
          await fetch("http://localhost:5050/api/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              telegram_token: settings.tgToken,
              telegram_chat_id: settings.tgChatId
            })
          });
        } catch (e) {
          console.warn("Could not sync config to local JARVIS server:", e);
        }
      }

      setTimeout(() => { saveBtn.textContent = "SAVE SETTINGS"; }, 2000);
    });
  });
});
