/**
 * JARVIS Supreme Web Suite — Background Service Worker
 * Manages WebSocket connection to JARVIS backend (ws://127.0.0.1:8765),
 * handles SidePanel API, URL navigation, history database sync, and ad-block rules.
 */

const JARVIS_WS_URL = "ws://127.0.0.1:8765";
let ws = null;
let isConnected = false;
let reconnectTimer = null;
let outboundQueue = [];
const MAX_QUEUE_SIZE = 150;

// Initialize
connectToJarvis();
setupSidePanel();

let pingInterval = null;

function startKeepAlive() {
  clearInterval(pingInterval);
  pingInterval = setInterval(() => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "PING", timestamp: Date.now() }));
    } else {
      clearInterval(pingInterval);
    }
  }, 20000);
}

function connectToJarvis() {
  if (ws && (ws.readyState === WebSocket.CONNECTING || ws.readyState === WebSocket.OPEN)) {
    return;
  }

  try {
    ws = new WebSocket(JARVIS_WS_URL);

    ws.onopen = () => {
      console.log("[JARVIS Supreme Extension] Connected to WebSocket bridge on 127.0.0.1:8765");
      isConnected = true;
      updateStatusStorage("connected");
      clearTimeout(reconnectTimer);
      ws.send(JSON.stringify({
        type: "REGISTER_EXTENSION",
        version: "4.1.0",
        timestamp: Date.now()
      }));
      flushOutboundQueue();
      startKeepAlive();
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleJarvisCommand(msg);
      } catch (err) {
        console.error("[JARVIS Extension] Message parse error:", err);
      }
    };

    ws.onclose = () => {
      isConnected = false;
      clearInterval(pingInterval);
      updateStatusStorage("disconnected");
      console.warn("[JARVIS Supreme Extension] WebSocket closed, will reconnect.");
      scheduleReconnect();
    };

    ws.onerror = (err) => {
      isConnected = false;
      clearInterval(pingInterval);
      updateStatusStorage("disconnected");
      console.warn("[JARVIS Supreme Extension] WebSocket error:", err);
    };
  } catch (err) {
    console.warn("[JARVIS Supreme Extension] Failed to start WebSocket:", err);
    scheduleReconnect();
  }
}

function scheduleReconnect() {
  clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(() => connectToJarvis(), 3000);
}

function updateStatusStorage(status) {
  chrome.storage.local.set({ jarvisConnectionStatus: status, lastUpdated: Date.now() });
}

function setupSidePanel() {
  if (chrome.sidePanel && chrome.sidePanel.setPanelBehavior) {
    chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
  }
}

// Command Handler for JARVIS commands
function handleJarvisCommand(command) {
  const action = command.action || command.type;

  if (action === "VISION_CROP_RESULT") {
    const text = command.result || "Vision analysis complete.";
    if (chrome.notifications && chrome.notifications.create) {
      chrome.notifications.create({
        type: "basic",
        iconUrl: "icons/icon128.png",
        title: "JARVIS AI Vision Analysis",
        message: text.slice(0, 250),
        priority: 2
      });
    }
    return;
  }

  if (action === "MAXIMIZE_WINDOW") {
    chrome.windows.getCurrent({}, (currentWindow) => {
      if (!currentWindow) {
        sendToJarvis({ type: "COMMAND_RESPONSE", command_id: command.id, success: false, error: "No browser window" });
        return;
      }
      chrome.windows.update(currentWindow.id, { state: "maximized", focused: true }, (updated) => {
        const err = chrome.runtime.lastError;
        sendToJarvis({
          type: "COMMAND_RESPONSE",
          command_id: command.id,
          success: !err,
          error: err ? err.message : undefined,
          window_id: updated ? updated.id : currentWindow.id,
          state: updated ? updated.state : currentWindow.state
        });
      });
    });
    return;
  }

  if (action === "GET_HISTORY" || action === "SEARCH_HISTORY") {
    const query = command.query || command.text || "";
    const maxResults = command.maxResults || command.limit || 50;
    chrome.history.search({ text: query, maxResults: maxResults }, (items) => {
      const err = chrome.runtime.lastError;
      sendToJarvis({
        type: "COMMAND_RESPONSE",
        command_id: command.id,
        success: !err,
        history: (items || []).map(item => ({
          title: item.title,
          url: item.url,
          visitCount: item.visitCount,
          lastVisitTime: item.lastVisitTime
        })),
        error: err ? err.message : undefined
      });
    });
    return;
  }

  // ──────────────────────────────────────────────────────────────────────────
  // TAB MANAGEMENT ENGINE
  // ──────────────────────────────────────────────────────────────────────────
  if (action === "OPEN_TAB" || action === "OPEN_URL") {
    const url = command.url || "about:blank";
    const active = command.active !== false;
    chrome.tabs.create({ url: url, active: active }, (tab) => {
      sendToJarvis({
        type: "COMMAND_RESPONSE",
        command_id: command.id,
        success: true,
        tab_id: tab.id,
        message: `Opened tab: ${url}`
      });
    });
    return;
  }

  if (action === "CLOSE_TAB") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs && tabs[0]) {
        chrome.tabs.remove(tabs[0].id, () => {
          sendToJarvis({
            type: "COMMAND_RESPONSE",
            command_id: command.id,
            success: true,
            message: "Closed active tab"
          });
        });
      }
    });
    return;
  }

  if (action === "SWITCH_TAB") {
    const match = (command.match || command.query || "").toLowerCase().trim();
    if (!match) {
      sendToJarvis({ type: "COMMAND_RESPONSE", command_id: command.id, success: false, error: "No tab match query provided" });
      return;
    }

    // 1. Search tabs in current window
    chrome.tabs.query({ currentWindow: true }, (tabs) => {
      let target = (tabs || []).find(t =>
        (t.title && t.title.toLowerCase().includes(match)) ||
        (t.url && t.url.toLowerCase().includes(match))
      );

      if (target) {
        chrome.tabs.update(target.id, { active: true }, (updated) => {
          sendToJarvis({
            type: "COMMAND_RESPONSE",
            command_id: command.id,
            success: true,
            tab_id: updated.id,
            message: `Switched to active tab: ${updated.title}`
          });
        });
        return;
      }

      // 2. Search tabs across all windows
      chrome.tabs.query({}, (allTabs) => {
        target = (allTabs || []).find(t =>
          (t.title && t.title.toLowerCase().includes(match)) ||
          (t.url && t.url.toLowerCase().includes(match))
        );

        if (target) {
          chrome.windows.update(target.windowId, { focused: true }, () => {
            chrome.tabs.update(target.id, { active: true }, (updated) => {
              sendToJarvis({
                type: "COMMAND_RESPONSE",
                command_id: command.id,
                success: true,
                tab_id: updated.id,
                message: `Switched to tab: ${updated.title}`
              });
            });
          });
          return;
        }

        // 3. Fallback to searching Browser History
        chrome.history.search({ text: match, maxResults: 10 }, (historyItems) => {
          if (historyItems && historyItems.length > 0) {
            const topMatch = historyItems[0];
            chrome.tabs.create({ url: topMatch.url, active: true }, (newTab) => {
              sendToJarvis({
                type: "COMMAND_RESPONSE",
                command_id: command.id,
                success: true,
                opened_from_history: true,
                tab_id: newTab.id,
                message: `No open tab matched '${match}'. Opened from history: ${topMatch.title || topMatch.url}`
              });
            });
          } else {
            sendToJarvis({
              type: "COMMAND_RESPONSE",
              command_id: command.id,
              success: false,
              error: `No open tab or browser history matching '${match}'`
            });
          }
        });
      });
    });
    return;
  }

  if (action === "REOPEN_LAST_TAB" || action === "OPEN_LAST_HISTORY") {
    chrome.history.search({ text: "", maxResults: 5 }, (items) => {
      if (items && items.length > 0) {
        chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
          const activeUrl = (tabs && tabs[0]) ? tabs[0].url : "";
          const matchItem = items.find(i => i.url !== activeUrl) || items[0];
          chrome.tabs.create({ url: matchItem.url, active: true }, (newTab) => {
            sendToJarvis({
              type: "COMMAND_RESPONSE",
              command_id: command.id,
              success: true,
              tab_id: newTab.id,
              message: `Reopened last visited page from history: ${matchItem.title || matchItem.url}`
            });
          });
        });
      } else {
        sendToJarvis({
          type: "COMMAND_RESPONSE",
          command_id: command.id,
          success: false,
          error: "No recent browsing history found"
        });
      }
    });
    return;
  }

  if (action === "LIST_TABS") {
    chrome.tabs.query({ currentWindow: true }, (tabs) => {
      const tabList = (tabs || []).map(t => ({
        id: t.id,
        title: t.title,
        url: t.url,
        active: t.active,
        favIconUrl: t.favIconUrl
      }));
      sendToJarvis({
        type: "COMMAND_RESPONSE",
        command_id: command.id,
        success: true,
        tabs: tabList
      });
    });
    return;
  }

  if (action === "RELOAD_TAB") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs && tabs[0]) {
        chrome.tabs.reload(tabs[0].id, { bypassCache: command.bypassCache || false }, () => {
          sendToJarvis({
            type: "COMMAND_RESPONSE",
            command_id: command.id,
            success: true,
            message: "Reloaded tab"
          });
        });
      }
    });
    return;
  }

  if (action === "DUPLICATE_TAB") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs && tabs[0]) {
        chrome.tabs.duplicate(tabs[0].id, (newTab) => {
          sendToJarvis({
            type: "COMMAND_RESPONSE",
            command_id: command.id,
            success: true,
            tab_id: newTab.id,
            message: "Duplicated tab"
          });
        });
      }
    });
    return;
  }

  // Active tab DOM/automation commands
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (!tabs || tabs.length === 0) return;
    const activeTab = tabs[0];
    chrome.tabs.sendMessage(activeTab.id, command, (response) => {
      if (chrome.runtime.lastError) {
        sendToJarvis({
          type: "COMMAND_RESPONSE",
          command_id: command.id,
          success: false,
          error: chrome.runtime.lastError.message
        });
      } else if (response) {
        sendToJarvis({
          type: "COMMAND_RESPONSE",
          command_id: command.id,
          ...response
        });
      }
    });
  });
}


// Keyboard shortcuts (Alt+V for Vision Crop)
chrome.commands.onCommand.addListener((command) => {
  if (command === "toggle_vision_crop") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (tabs && tabs[0]) {
        chrome.tabs.sendMessage(tabs[0].id, { action: "TRIGGER_VISION_CROP" }, () => {
          if (chrome.runtime.lastError) {
            console.warn("Vision crop command failed:", chrome.runtime.lastError.message);
          }
        });
      }
    });
  }
});


function sendToJarvis(msg) {
  const payload = JSON.stringify(msg);
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(payload);
    return;
  }

  if (outboundQueue.length >= MAX_QUEUE_SIZE) {
    outboundQueue.shift();
  }
  outboundQueue.push(payload);
  }

function flushOutboundQueue() {
  if (!ws || ws.readyState !== WebSocket.OPEN) {
    return;
  }
  while (outboundQueue.length > 0) {
    const payload = outboundQueue.shift();
    try {
      ws.send(payload);
    } catch (err) {
      console.warn("[JARVIS Supreme Extension] Failed to flush queued message:", err);
      outboundQueue.unshift(payload);
      break;
    }
  }
}

// Listener for messages from content scripts & popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (!request || typeof request !== "object") {
    return false;
  }
  if (request.target === "JARVIS_BACKEND" && request.data && typeof request.data === "object") {
    const payload = {
      ...request.data,
      tabId: sender.tab ? sender.tab.id : null,
      tabUrl: sender.tab ? sender.tab.url : null,
      tabTitle: sender.tab ? sender.tab.title : null
    };
    if (payload.type === "VISION_CROP_CAPTURED" && sender.tab) {
      chrome.tabs.captureVisibleTab(sender.tab.windowId, { format: "png" }, (dataUrl) => {
        const err = chrome.runtime.lastError;
        sendToJarvis({ ...payload, screenshot_data_url: err ? "" : dataUrl, capture_error: err ? err.message : "" });
        sendResponse({ received: !err, error: err ? err.message : undefined });
      });
      return true;
    }
    // Update local counters for safety/ad events so UI can display metrics
    try {
      if (payload.type === "SAFETY_BLOCKED") {
        chrome.storage.local.get(["adultBlockedCount"], (res) => {
          const current = Number(res.adultBlockedCount) || 0;
          chrome.storage.local.set({ adultBlockedCount: current + 1 });
        });
      } else if (payload.type === "AD_BLOCKED" || payload.type === "TRACKER_BLOCKED") {
        const add = Number(payload.count) || 1;
        chrome.storage.local.get(["adsBlockedCount"], (res) => {
          const current = Number(res.adsBlockedCount) || 0;
          chrome.storage.local.set({ adsBlockedCount: current + add });
        });
      }
    } catch (e) {}

    sendToJarvis(payload);
    sendResponse({ received: true });
  } else if (request.type === "GET_STATUS") {
    sendResponse({ connected: isConnected });
  }
  return true;
});

// Navigation listener
chrome.webNavigation.onCompleted.addListener((details) => {
  if (details.frameId === 0) {
    sendToJarvis({
      type: "PAGE_LOADED",
      url: details.url,
      timestamp: Date.now()
    });
  }
});
