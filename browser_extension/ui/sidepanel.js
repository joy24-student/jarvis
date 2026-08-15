/**
 * JARVIS Supreme Web Suite — SidePanel Studio Controller
 */

document.addEventListener("DOMContentLoaded", () => {
  const dot = document.getElementById("dot");
  const statusText = document.getElementById("statusText");
  const syncStateText = document.getElementById("syncStateText");
  const summaryContent = document.getElementById("summaryContent");
  const historyList = document.getElementById("historyList");
  const historySearch = document.getElementById("historySearch");
  const reconnectBtn = document.getElementById("reconnectBtn");
  const rescanBtn = document.getElementById("rescanBtn");
  const triggerVisionBtn = document.getElementById("triggerVisionBtn");
  const downloadMediaBtn = document.getElementById("downloadMediaBtn");
  const mediaList = document.getElementById("mediaList");
  const toastList = document.getElementById("toastList");

  let localHistory = [];

  // Tab Switching
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".panel-view").forEach(p => p.classList.remove("active"));

      btn.classList.add("active");
      const targetId = btn.getAttribute("data-tab");
      const targetPanel = document.getElementById(targetId);
      if (targetPanel) targetPanel.classList.add("active");
    });
  });

  // Check Status
  function checkStatus() {
    chrome.runtime.sendMessage({ type: "GET_STATUS" }, (response) => {
      if (chrome.runtime.lastError) {
        dot.classList.remove("connected");
        statusText.textContent = "Disconnected";
        syncStateText.textContent = "Disconnected (No background)";
        syncStateText.style.color = "#ff3355";
        return;
      }
      if (response && response.connected) {
        dot.classList.add("connected");
        statusText.textContent = "Connected";
        syncStateText.textContent = "Connected (ws://127.0.0.1:8765)";
        syncStateText.style.color = "#00ff88";
      } else {
        dot.classList.remove("connected");
        statusText.textContent = "Disconnected";
        syncStateText.textContent = "Disconnected (Retrying...)";
        syncStateText.style.color = "#ff3355";
      }
    });
  }

  // Vision Crop trigger
  triggerVisionBtn.addEventListener("click", () => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs && tabs[0]) {
        chrome.tabs.sendMessage(tabs[0].id, { action: "TRIGGER_VISION_CROP" }, () => {
          if (chrome.runtime.lastError) {
            console.warn("Vision crop message failed:", chrome.runtime.lastError.message);
          }
        });
      }
    });
  });

  // Media Download Trigger
  downloadMediaBtn.addEventListener("click", () => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs && tabs[0]) {
        chrome.tabs.sendMessage(tabs[0].id, { action: "EXTRACT_MEDIA" }, (res) => {
          if (chrome.runtime.lastError) {
            console.warn("Extract media failed:", chrome.runtime.lastError.message);
            return;
          }
          if (res && res.media) {
            renderMedia(res.media);
          }
        });
      }
    });
  });

  function renderMedia(media) {
    mediaList.innerHTML = "";
    const imgs = media.images || [];
    const vids = media.videos || [];

    if (imgs.length === 0 && vids.length === 0) {
      mediaList.innerHTML = '<div class="list-sub" style="padding:8px;text-align:center;">No high-res media found on page.</div>';
      return;
    }

    imgs.slice(0, 8).forEach(url => {
      const el = document.createElement("div");
      el.className = "list-item";
      el.innerHTML = `
        <div>
          <div class="list-title">📷 Image</div>
          <div class="list-sub">${escapeHtml(url)}</div>
        </div>
        <div style="color:#00ff88;font-weight:bold;">Download</div>
      `;
      el.addEventListener("click", () => {
        chrome.downloads.download({ url: url });
      });
      mediaList.appendChild(el);
    });
  }

  // History Sync & Display
  function loadHistory() {
    chrome.history.search({ text: "", maxResults: 30 }, (items) => {
      localHistory = items || [];
      renderHistory(localHistory);
    });
  }

  function renderHistory(items) {
    historyList.innerHTML = "";
    if (!items || items.length === 0) {
      historyList.innerHTML = '<div class="list-sub" style="padding:10px;text-align:center;">No history records found.</div>';
      return;
    }

    items.forEach(item => {
      const el = document.createElement("div");
      el.className = "list-item";
      el.innerHTML = `
        <div>
          <div class="list-title">${escapeHtml(item.title || item.url)}</div>
          <div class="list-sub">${escapeHtml(item.url)}</div>
        </div>
        <div style="color:#00d4ff;font-size:12px;">➔</div>
      `;
      el.addEventListener("click", () => {
        chrome.tabs.create({ url: item.url });
      });
      historyList.appendChild(el);
    });
  }

  historySearch.addEventListener("input", () => {
    const q = historySearch.value.toLowerCase().trim();
    if (!q) {
      renderHistory(localHistory);
      return;
    }
    const filtered = localHistory.filter(h =>
      (h.title && h.title.toLowerCase().includes(q)) ||
      (h.url && h.url.toLowerCase().includes(q))
    );
    renderHistory(filtered);
  });

  // Reconnect
  reconnectBtn.addEventListener("click", () => {
    statusText.textContent = "Connecting...";
    chrome.runtime.sendMessage({ target: "JARVIS_BACKEND", data: { type: "PING" } }, () => {
      if (chrome.runtime.lastError) {
        console.warn("Reconnect ping failed:", chrome.runtime.lastError.message);
      }
      setTimeout(checkStatus, 1000);
    });
  });

  // Rescan Page Summary
  rescanBtn.addEventListener("click", () => {
    summaryContent.textContent = "Scanning page content...";
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (chrome.runtime.lastError) {
        summaryContent.textContent = "Could not extract page text.";
        console.warn("READ_DOM tab query failed:", chrome.runtime.lastError.message);
        return;
      }
      if (tabs && tabs[0]) {
        chrome.tabs.sendMessage(tabs[0].id, { action: "READ_DOM", selector: "article, main, body", mode: "text" }, (res) => {
          if (chrome.runtime.lastError) {
            summaryContent.textContent = "Could not extract page text (no content script).";
            console.warn("READ_DOM failed:", chrome.runtime.lastError.message);
            return;
          }
          if (res && res.content) {
            const snippet = res.content.slice(0, 400);
            summaryContent.innerHTML = `<b>Summary Snippet:</b><br><br>${escapeHtml(snippet)}...`;
          } else {
            summaryContent.textContent = "Could not extract page text.";
          }
        });
      }
    });
  });

  function escapeHtml(str) {
    return (str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  // Init
  checkStatus();
  loadHistory();
  setInterval(checkStatus, 3000);
  // Load blocker counters and subscribe to updates
  function updateCounters() {
    chrome.storage.local.get(["adsBlockedCount", "adultBlockedCount"], (res) => {
      const ads = Number(res.adsBlockedCount) || 0;
      const adult = Number(res.adultBlockedCount) || 0;
      const adsEl = document.getElementById("adsBlockedCount");
      const adultEl = document.getElementById("adultBlockedCount");
      if (adsEl) adsEl.textContent = ads;
      if (adultEl) adultEl.textContent = adult;
    });
  }

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local") updateCounters();
  });

  updateCounters();
});
