document.addEventListener("DOMContentLoaded", () => {
  const dot = document.getElementById("dot");
  const statusText = document.getElementById("statusText");
  const tabUrl = document.getElementById("tabUrl");
  const reconnectBtn = document.getElementById("reconnectBtn");

  function checkStatus() {
    chrome.runtime.sendMessage({ type: "GET_STATUS" }, (response) => {
      if (chrome.runtime.lastError) {
        dot.classList.remove("connected");
        statusText.textContent = "Disconnected";
        return;
      }
      if (response && response.connected) {
        dot.classList.add("connected");
        statusText.textContent = "Connected";
      } else {
        dot.classList.remove("connected");
        statusText.textContent = "Disconnected";
      }
    });

    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (chrome.runtime.lastError) {
        tabUrl.textContent = "Could not read active tab";
        return;
      }
      if (tabs && tabs[0]) {
        tabUrl.textContent = tabs[0].url || tabs[0].title || "Unknown Tab";
      } else {
        tabUrl.textContent = "No active tab";
      }
    });
  }

  reconnectBtn.addEventListener("click", () => {
    statusText.textContent = "Connecting...";
    chrome.runtime.sendMessage({ target: "JARVIS_BACKEND", data: { type: "PING" } }, () => {
      if (chrome.runtime.lastError) {
        statusText.textContent = "Disconnected";
        console.warn("Reconnect ping failed:", chrome.runtime.lastError.message);
      }
      setTimeout(checkStatus, 1000);
    });
  });

  checkStatus();
  setInterval(checkStatus, 2000);
});
