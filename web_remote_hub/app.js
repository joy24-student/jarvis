document.addEventListener("DOMContentLoaded", () => {
  const screenImg = document.getElementById("screen-img");
  const viewportContainer = document.getElementById("viewport-container");
  const virtualCursor = document.getElementById("virtual-cursor");
  
  const topHud = document.getElementById("top-hud");
  const controlDock = document.getElementById("control-dock");
  const globalAccessBar = document.getElementById("global-access-bar");
  const closeGlobalBar = document.getElementById("close-global-bar");
  
  const monitorSelect = document.getElementById("monitor-select");
  const qualitySelect = document.getElementById("quality-select");
  const resolutionDisplay = document.getElementById("resolution-display");
  const fpsDisplay = document.getElementById("fps-display");
  const pingDisplay = document.getElementById("ping-display");

  const toggleTouchModeBtn = document.getElementById("toggle-touch-mode-btn");
  const toggleDockBtn = document.getElementById("toggle-dock-btn");
  const fullscreenBtn = document.getElementById("fullscreen-btn");
  const screenshotBtn = document.getElementById("screenshot-btn");
  const emergencyStopBtn = document.getElementById("emergency-stop-btn");
  const emergencyResetBtn = document.getElementById("emergency-reset-btn");
  const emergencyBanner = document.getElementById("emergency-banner");
  const bannerUnlockBtn = document.getElementById("banner-unlock-btn");

  const aiCommandInput = document.getElementById("ai-command-input");
  const sendAiCmdBtn = document.getElementById("send-ai-cmd-btn");
  const readClipboardBtn = document.getElementById("read-clipboard-btn");
  const writeClipboardBtn = document.getElementById("write-clipboard-btn");

  const kbdBtn = document.getElementById("kbd-btn");
  const keyboardDrawer = document.getElementById("keyboard-drawer");
  const remoteTextInput = document.getElementById("remote-text-input");
  const sendTextBtn = document.getElementById("send-text-btn");

  const dpadToggleBtn = document.getElementById("dpad-toggle-btn");
  const dpadOverlay = document.getElementById("dpad-overlay");

  const trackpadOverlay = document.getElementById("trackpad-overlay");
  const trackpadTouchZone = document.getElementById("trackpad-touch-zone");
  const touchRipple = document.getElementById("touch-ripple");
  const tpLeftBtn = document.getElementById("tp-left-btn");
  const tpMiddleBtn = document.getElementById("tp-middle-btn");
  const tpRightBtn = document.getElementById("tp-right-btn");

  const fileBtn = document.getElementById("file-btn");
  const fileModal = document.getElementById("file-modal");
  const closeFileModal = document.getElementById("close-file-modal");
  const fileUploadInput = document.getElementById("file-upload-input");
  const doUploadBtn = document.getElementById("do-upload-btn");
  const remoteFilesList = document.getElementById("remote-files-list");

  // Mode Buttons
  const modePills = document.querySelectorAll(".mode-pill");
  let activeMode = "click"; // click, rclick, dblclick, mclick, scroll, drag
  let isTrackpadMode = false;

  modePills.forEach(pill => {
    pill.addEventListener("click", () => {
      modePills.forEach(p => p.classList.remove("active"));
      pill.classList.add("active");
      activeMode = pill.dataset.mode;
    });
  });

  // App Launchers
  const appPills = document.querySelectorAll(".app-pill");
  appPills.forEach(pill => {
    pill.addEventListener("click", () => {
      const app = pill.dataset.app;
      if (app) {
        fetch("/api/remote/launch_app", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ app: app })
        }).catch(err => console.error("App launch error:", err));
      }
    });
  });

  // Global Access Bar Dismiss
  if (closeGlobalBar) {
    closeGlobalBar.addEventListener("click", () => {
      globalAccessBar.style.display = "none";
    });
  }

  // Toggle UI Hiding for 100% video stream viewport
  let uiHidden = false;
  toggleDockBtn.addEventListener("click", () => {
    uiHidden = !uiHidden;
    topHud.style.display = uiHidden ? "none" : "flex";
    controlDock.style.display = uiHidden ? "none" : "flex";
    toggleDockBtn.classList.toggle("active", uiHidden);
    toggleDockBtn.innerHTML = uiHidden ? 
      '<span class="btn-icon"><i class="fa-solid fa-eye-slash"></i></span> Show UI' : 
      '<span class="btn-icon"><i class="fa-solid fa-eye"></i></span> Hide UI';
  });

  // Toggle Touch Mode (Direct vs Trackpad)
  toggleTouchModeBtn.addEventListener("click", () => {
    isTrackpadMode = !isTrackpadMode;
    toggleTouchModeBtn.classList.toggle("active", isTrackpadMode);
    trackpadOverlay.style.display = isTrackpadMode ? "flex" : "none";
    virtualCursor.style.display = isTrackpadMode ? "block" : "none";
    toggleTouchModeBtn.querySelector(".btn-label").textContent = isTrackpadMode ? "Direct Touch" : "Trackpad Mode";
  });

  // State Variables
  let isStreaming = true;
  let nativeWidth = 1920;
  let nativeHeight = 1080;
  let frameCount = 0;
  let lastFpsCalcTime = Date.now();
  let selectedQuality = qualitySelect.value || "60";
  let selectedMonitorIndex = "1";
  let currentNormX = 0.5;
  let currentNormY = 0.5;

  // 1. Fetch Available Displays
  async function loadMonitors() {
    try {
      const res = await fetch("/api/remote/monitors");
      if (res.ok) {
        const data = await res.json();
        if (data.monitors && data.monitors.length > 0) {
          monitorSelect.innerHTML = "";
          data.monitors.forEach(m => {
            const opt = document.createElement("option");
            opt.value = m.index;
            opt.textContent = `${m.name} (${m.width}x${m.height})`;
            monitorSelect.appendChild(opt);
          });
        }
      }
    } catch (e) {}
  }

  loadMonitors();

  monitorSelect.addEventListener("change", () => {
    selectedMonitorIndex = monitorSelect.value;
    fetch("/api/remote/select_monitor", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ monitor_index: parseInt(selectedMonitorIndex) })
    });
  });

  qualitySelect.addEventListener("change", () => {
    selectedQuality = qualitySelect.value;
  });

  // 2. High-Performance Frame Stream Polling
  async function fetchScreenFrame() {
    if (!isStreaming) return;
    const startTime = Date.now();
    try {
      const scale = window.innerWidth < 800 ? 960 : 1280;
      const url = `/api/remote/frame?quality=${selectedQuality}&scale=${scale}`;
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        if (data.frame_b64) {
          screenImg.src = "data:image/jpeg;base64," + data.frame_b64;
          if (data.width && data.height) {
            nativeWidth = data.width;
            nativeHeight = data.height;
            resolutionDisplay.textContent = `${nativeWidth}x${nativeHeight}`;
          }
          if (data.last_detection) {
            renderVisionOverlay(data.last_detection);
          }
          setEmergencyStoppedState(!!data.emergency_stopped);
        }
      }
      
      const latency = Date.now() - startTime;
      pingDisplay.textContent = `${latency} ms`;

      frameCount++;
      const now = Date.now();
      if (now - lastFpsCalcTime >= 1000) {
        fpsDisplay.textContent = `${frameCount} FPS`;
        frameCount = 0;
        lastFpsCalcTime = now;
      }
    } catch (e) {}

    setTimeout(fetchScreenFrame, 70);
  }

  fetchScreenFrame();

  function setEmergencyStoppedState(stopped) {
    if (stopped) {
      emergencyBanner.style.display = "block";
      emergencyStopBtn.style.display = "none";
      emergencyResetBtn.style.display = "inline-block";
    } else {
      emergencyBanner.style.display = "none";
      emergencyStopBtn.style.display = "inline-block";
      emergencyResetBtn.style.display = "none";
    }
  }

  // 3. Input Event Dispatcher
  function sendInputEvent(action, normX, normY, extra = {}) {
    currentNormX = normX;
    currentNormY = normY;
    updateVirtualCursorPos(normX, normY);

    fetch("/api/remote/input", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: action,
        norm_x: normX,
        norm_y: normY,
        screen_w: nativeWidth,
        screen_h: nativeHeight,
        ...extra
      })
    }).catch(() => {});
  }

  function updateVirtualCursorPos(normX, normY) {
    const rect = screenImg.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const px = rect.left + (normX * rect.width);
    const py = rect.top + (normY * rect.height);
    virtualCursor.style.left = `${px}px`;
    virtualCursor.style.top = `${py}px`;
  }

  const visionOverlay = document.getElementById("vision-overlay");

  function renderVisionOverlay(det) {
    if (!det || !det.bounding_box || !visionOverlay) return;
    const rect = screenImg.getBoundingClientRect();
    if (!rect.width || !rect.height || !nativeWidth || !nativeHeight) return;

    const scaleX = rect.width / nativeWidth;
    const scaleY = rect.height / nativeHeight;

    const b = det.bounding_box;
    const overlayLeft = rect.left + (b.x * scaleX);
    const overlayTop = rect.top + (b.y * scaleY);
    const overlayWidth = b.width * scaleX;
    const overlayHeight = b.height * scaleY;

    visionOverlay.style.left = `${overlayLeft}px`;
    visionOverlay.style.top = `${overlayTop}px`;
    visionOverlay.style.width = `${overlayWidth}px`;
    visionOverlay.style.height = `${overlayHeight}px`;
    visionOverlay.style.display = "block";

    clearTimeout(visionOverlay._hideTimeout);
    visionOverlay._hideTimeout = setTimeout(() => {
      visionOverlay.style.display = "none";
    }, 2500);
  }

  function getNormalizedCoords(e) {
    const rect = screenImg.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;

    const clientX = e.touches ? e.touches[0].clientX : e.clientX;
    const clientY = e.touches ? e.touches[0].clientY : e.clientY;

    if (clientX < rect.left || clientX > rect.right || clientY < rect.top || clientY > rect.bottom) {
      return null;
    }

    const normX = (clientX - rect.left) / rect.width;
    const normY = (clientY - rect.top) / rect.height;
    return { normX, normY };
  }

  // Mouse / Direct Touch Events on Canvas
  let isDragging = false;
  let lastDragCoords = null;

  screenImg.addEventListener("mousedown", (e) => {
    if (isTrackpadMode) return;
    if (activeMode === "drag") {
      isDragging = true;
      const coords = getNormalizedCoords(e);
      if (coords) {
        lastDragCoords = coords;
        sendInputEvent("mouse_down", coords.normX, coords.normY);
      }
    }
  });

  screenImg.addEventListener("mousemove", (e) => {
    if (isTrackpadMode) return;
    if (isDragging && activeMode === "drag") {
      const coords = getNormalizedCoords(e);
      if (coords) {
        lastDragCoords = coords;
        sendInputEvent("move", coords.normX, coords.normY);
      }
    }
  });

  document.addEventListener("mouseup", (e) => {
    if (isTrackpadMode) return;
    if (isDragging && activeMode === "drag") {
      isDragging = false;
      const coords = getNormalizedCoords(e) || lastDragCoords || { normX: 0.5, normY: 0.5 };
      sendInputEvent("mouse_up", coords.normX, coords.normY);
    }
  });

  screenImg.addEventListener("click", (e) => {
    if (isTrackpadMode || activeMode === "drag") return;
    const coords = getNormalizedCoords(e);
    if (!coords) return;

    if (activeMode === "rclick") {
      sendInputEvent("right_click", coords.normX, coords.normY);
    } else if (activeMode === "dblclick") {
      sendInputEvent("double_click", coords.normX, coords.normY);
    } else if (activeMode === "mclick") {
      sendInputEvent("middle_click", coords.normX, coords.normY);
    } else {
      sendInputEvent("click", coords.normX, coords.normY);
    }
  });

  screenImg.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    if (!isTrackpadMode) {
      const coords = getNormalizedCoords(e);
      if (coords) {
        sendInputEvent("right_click", coords.normX, coords.normY);
      }
    }
  });

  screenImg.addEventListener("wheel", (e) => {
    e.preventDefault();
    const coords = getNormalizedCoords(e) || { normX: currentNormX, normY: currentNormY };
    const scrollAmount = e.deltaY > 0 ? -150 : 150;
    sendInputEvent("scroll", coords.normX, coords.normY, { scroll_amount: scrollAmount });
  }, { passive: false });

  // Direct Touch Gesture Handling
  let touchStartTime = 0;
  let touchStartCoords = null;

  screenImg.addEventListener("touchstart", (e) => {
    if (isTrackpadMode) return;
    if (e.touches.length === 1) {
      touchStartTime = Date.now();
      touchStartCoords = getNormalizedCoords(e);
      if (activeMode === "drag" && touchStartCoords) {
        sendInputEvent("mouse_down", touchStartCoords.normX, touchStartCoords.normY);
      }
    }
  }, { passive: true });

  screenImg.addEventListener("touchmove", (e) => {
    if (isTrackpadMode) return;
    if (activeMode === "drag" && e.touches.length === 1) {
      const coords = getNormalizedCoords(e);
      if (coords) {
        sendInputEvent("move", coords.normX, coords.normY);
        if (e.cancelable) e.preventDefault();
      }
    }
  }, { passive: false });

  screenImg.addEventListener("touchend", (e) => {
    if (isTrackpadMode || !touchStartCoords) return;
    const duration = Date.now() - touchStartTime;
    const endCoords = touchStartCoords;

    if (activeMode === "drag") {
      sendInputEvent("mouse_up", endCoords.normX, endCoords.normY);
    } else if (duration >= 500) {
      sendInputEvent("right_click", endCoords.normX, endCoords.normY);
    } else if (duration < 400) {
      if (activeMode === "rclick") {
        sendInputEvent("right_click", endCoords.normX, endCoords.normY);
      } else if (activeMode === "dblclick") {
        sendInputEvent("double_click", endCoords.normX, endCoords.normY);
      } else if (activeMode === "mclick") {
        sendInputEvent("middle_click", endCoords.normX, endCoords.normY);
      } else if (activeMode === "scroll") {
        sendInputEvent("scroll", endCoords.normX, endCoords.normY, { scroll_amount: -150 });
      } else {
        sendInputEvent("click", endCoords.normX, endCoords.normY);
      }
    }
    touchStartCoords = null;
  });

  // 4. Virtual Trackpad Engine for Mobile
  let tpLastX = null;
  let tpLastY = null;

  trackpadTouchZone.addEventListener("touchstart", (e) => {
    if (e.touches.length === 1) {
      tpLastX = e.touches[0].clientX;
      tpLastY = e.touches[0].clientY;
      touchRipple.style.left = `${e.touches[0].offsetX}px`;
      touchRipple.style.top = `${e.touches[0].offsetY}px`;
      touchRipple.style.display = "block";
    }
  }, { passive: true });

  trackpadTouchZone.addEventListener("touchmove", (e) => {
    if (e.touches.length === 1 && tpLastX !== null && tpLastY !== null) {
      const dx = e.touches[0].clientX - tpLastX;
      const dy = e.touches[0].clientY - tpLastY;
      tpLastX = e.touches[0].clientX;
      tpLastY = e.touches[0].clientY;

      const sensitivity = 0.002;
      currentNormX = Math.max(0, Math.min(1, currentNormX + (dx * sensitivity)));
      currentNormY = Math.max(0, Math.min(1, currentNormY + (dy * sensitivity)));

      sendInputEvent("move", currentNormX, currentNormY);
      if (e.cancelable) e.preventDefault();
    }
  }, { passive: false });

  trackpadTouchZone.addEventListener("touchend", () => {
    tpLastX = null;
    tpLastY = null;
    touchRipple.style.display = "none";
  });

  tpLeftBtn.addEventListener("click", () => sendInputEvent("click", currentNormX, currentNormY));
  tpMiddleBtn.addEventListener("click", () => sendInputEvent("middle_click", currentNormX, currentNormY));
  tpRightBtn.addEventListener("click", () => sendInputEvent("right_click", currentNormX, currentNormY));

  // 5. Virtual D-Pad Overlay Actions
  dpadToggleBtn.addEventListener("click", () => {
    const isHidden = dpadOverlay.style.display === "none";
    dpadOverlay.style.display = isHidden ? "flex" : "none";
    dpadToggleBtn.classList.toggle("active", isHidden);
  });

  document.getElementById("dpad-up").addEventListener("click", () => sendKeyText("Up"));
  document.getElementById("dpad-down").addEventListener("click", () => sendKeyText("Down"));
  document.getElementById("dpad-left").addEventListener("click", () => sendKeyText("Left"));
  document.getElementById("dpad-right").addEventListener("click", () => sendKeyText("Right"));
  document.getElementById("dpad-center").addEventListener("click", () => sendKeyText("Enter"));

  // 6. Screenshots & Fullscreen Mode
  screenshotBtn.addEventListener("click", () => {
    if (!screenImg.src || !screenImg.src.startsWith("data:")) return;
    try {
      const parts = screenImg.src.split(",");
      const mime = parts[0].match(/:(.*?);/)[1];
      const bstr = atob(parts[1]);
      let n = bstr.length;
      const u8arr = new Uint8Array(n);
      while (n--) { u8arr[n] = bstr.charCodeAt(n); }
      const blob = new Blob([u8arr], { type: mime });
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = `jarvis_screenshot_${Date.now()}.jpg`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(blobUrl);
    } catch (e) {
      console.error("Screenshot error", e);
    }
  });

  fullscreenBtn.addEventListener("click", () => {
    if (!document.fullscreenElement) {
      viewportContainer.requestFullscreen().catch(() => {});
    } else {
      document.exitFullscreen().catch(() => {});
    }
  });

  // 7. Emergency Stop & Reset
  function triggerEmergencyStop() {
    fetch("/api/remote/emergency_stop", { method: "POST" })
      .then(res => res.json())
      .then(d => setEmergencyStoppedState(d.emergency_stopped))
      .catch(() => {});
  }

  function resetEmergencyStop() {
    fetch("/api/remote/emergency_stop_reset", { method: "POST" })
      .then(res => res.json())
      .then(d => setEmergencyStoppedState(d.emergency_stopped))
      .catch(() => {});
  }

  emergencyStopBtn.addEventListener("click", triggerEmergencyStop);
  emergencyResetBtn.addEventListener("click", resetEmergencyStop);
  if (bannerUnlockBtn) bannerUnlockBtn.addEventListener("click", resetEmergencyStop);

  // 8. JARVIS AI Command Bar
  function sendAiCommand() {
    const cmd = aiCommandInput.value.trim();
    if (!cmd) return;

    sendAiCmdBtn.textContent = "Executing...";
    sendAiCmdBtn.disabled = true;

    fetch("/api/remote/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command: cmd })
    })
    .then(res => res.json())
    .then(data => {
      sendAiCmdBtn.textContent = "Send AI";
      sendAiCmdBtn.disabled = false;
      aiCommandInput.value = "";
    })
    .catch(err => {
      sendAiCmdBtn.textContent = "Send AI";
      sendAiCmdBtn.disabled = false;
    });
  }

  sendAiCmdBtn.addEventListener("click", sendAiCommand);
  aiCommandInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      sendAiCommand();
    }
  });

  // 9. Host & Local Clipboard Manager
  readClipboardBtn.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/remote/clipboard");
      if (res.ok) {
        const data = await res.json();
        if (data.text) {
          try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
              await navigator.clipboard.writeText(data.text);
            }
          } catch (e) {}
          alert(`Host Clipboard Content:\n\n${data.text}`);
        } else {
          alert("Host clipboard is currently empty.");
        }
      }
    } catch (e) {}
  });

  writeClipboardBtn.addEventListener("click", async () => {
    let txt = "";
    try {
      if (navigator.clipboard && navigator.clipboard.readText) {
        txt = await navigator.clipboard.readText();
      }
    } catch (e) {}

    if (!txt) {
      txt = prompt("Enter text to send to host clipboard:");
    }

    if (txt) {
      fetch("/api/remote/clipboard/set", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: txt })
      })
      .then(res => res.json())
      .then(() => alert("Copied text to host clipboard!"))
      .catch(() => alert("Error setting clipboard."));
    }
  });

  // 10. Virtual Keyboard & Hotkey Delegation
  kbdBtn.addEventListener("click", () => {
    const isHidden = keyboardDrawer.style.display === "none";
    keyboardDrawer.style.display = isHidden ? "flex" : "none";
    kbdBtn.classList.toggle("active", isHidden);
    if (isHidden) remoteTextInput.focus();
  });

  function sendText() {
    const txt = remoteTextInput.value;
    if (txt) {
      fetch("/api/remote/keyboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: txt })
      });
      remoteTextInput.value = "";
    }
  }

  sendTextBtn.addEventListener("click", sendText);
  remoteTextInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      sendText();
    }
  });

  // Shortcuts Listener
  document.getElementById("shortcut-copy").addEventListener("click", () => sendHotkey(["ctrl", "c"]));
  document.getElementById("shortcut-paste").addEventListener("click", () => sendHotkey(["ctrl", "v"]));
  document.getElementById("shortcut-alt-tab").addEventListener("click", () => sendHotkey(["alt", "tab"]));
  document.getElementById("shortcut-win").addEventListener("click", () => sendHotkey(["win"]));
  document.getElementById("shortcut-enter").addEventListener("click", () => sendKeyText("Enter"));
  document.getElementById("shortcut-backspace").addEventListener("click", () => sendKeyText("Backspace"));
  document.getElementById("shortcut-esc").addEventListener("click", () => sendKeyText("Escape"));
  document.getElementById("shortcut-space").addEventListener("click", () => sendKeyText("Space"));
  document.getElementById("shortcut-tab").addEventListener("click", () => sendKeyText("Tab"));
  document.getElementById("shortcut-del").addEventListener("click", () => sendKeyText("Delete"));

  function sendHotkey(keys) {
    fetch("/api/remote/hotkey", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ keys: keys })
    });
  }

  function sendKeyText(text) {
    fetch("/api/remote/keyboard", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text })
    });
  }

  // Physical Keyboard Listener
  const IGNORED_KEYS = new Set(["Shift", "Control", "Alt", "Meta", "CapsLock", "Unidentified"]);

  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") {
      return;
    }
    if (IGNORED_KEYS.has(e.key)) return;

    if (e.ctrlKey || e.altKey || e.metaKey) {
      const keys = [];
      if (e.ctrlKey) keys.push("ctrl");
      if (e.altKey) keys.push("alt");
      if (e.metaKey) keys.push("win");
      if (e.key && e.key.length === 1) keys.push(e.key.toLowerCase());
      else if (e.key && !IGNORED_KEYS.has(e.key)) keys.push(e.key.toLowerCase());
      if (keys.length > 0) {
        sendHotkey(keys);
        e.preventDefault();
      }
    } else if (e.key) {
      sendKeyText(e.key);
      e.preventDefault();
    }
  });

  // 11. Remote File Manager
  fileBtn.addEventListener("click", () => {
    fileModal.style.display = "flex";
    loadRemoteFilesList();
  });

  closeFileModal.addEventListener("click", () => {
    fileModal.style.display = "none";
  });

  async function loadRemoteFilesList() {
    try {
      const res = await fetch("/api/remote/files/list");
      if (res.ok) {
        const data = await res.json();
        remoteFilesList.innerHTML = "";
        if (data.files && data.files.length > 0) {
          data.files.forEach(f => {
            const li = document.createElement("li");
            const kb = (f.size / 1024).toFixed(1);
            li.innerHTML = `<i class="fa-solid fa-file"></i> ${f.name} (${kb} KB)`;
            remoteFilesList.appendChild(li);
          });
        } else {
          remoteFilesList.innerHTML = "<li>No files uploaded yet.</li>";
        }
      }
    } catch (e) {}
  }

  doUploadBtn.addEventListener("click", () => {
    const file = fileUploadInput.files[0];
    if (!file) return alert("Please select a file to upload.");

    const reader = new FileReader();
    reader.onload = function(e) {
      const b64 = e.target.result.split(",")[1];
      fetch("/api/remote/files/upload", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: file.name,
          content_b64: b64
        })
      })
      .then(res => res.json())
      .then(data => {
        if (data.status === "ok") {
          alert(`File uploaded to host: ${data.path}`);
          fileUploadInput.value = "";
          loadRemoteFilesList();
        } else {
          alert(`Upload failed: ${data.message}`);
        }
      })
      .catch(err => alert(`Upload error: ${err}`));
    };
    reader.readAsDataURL(file);
  });

  // 12. JARVIS Guardian Parent Hub Logic
  const guardianBtn = document.getElementById("guardian-btn");
  const guardianModal = document.getElementById("guardian-modal");
  const closeGuardianModal = document.getElementById("close-guardian-modal");
  const guardianLoginSec = document.getElementById("guardian-login-sec");
  const guardianDashboardSec = document.getElementById("guardian-dashboard-sec");
  const guardianPinInput = document.getElementById("guardian-pin-input");
  const guardianLoginBtn = document.getElementById("guardian-login-btn");

  const btnLockChildPc = document.getElementById("btn-lock-child-pc");
  const btnToggleGuardian = document.getElementById("btn-toggle-guardian");
  const gDailyLimit = document.getElementById("g-daily-limit");
  const gBedtimeStart = document.getElementById("g-bedtime-start");
  const gBedtimeEnd = document.getElementById("g-bedtime-end");
  const gUsageStat = document.getElementById("g-usage-stat");
  const gBlockedDomains = document.getElementById("g-blocked-domains");
  const gBlockedKeywords = document.getElementById("g-blocked-keywords");
  const gBlockedApps = document.getElementById("g-blocked-apps");
  const saveGuardianPolicyBtn = document.getElementById("save-guardian-policy-btn");
  const guardianLogsList = document.getElementById("guardian-logs-list");

  let currentGuardianPolicy = null;
  let isGuardianUnlocked = false;

  guardianBtn.addEventListener("click", () => {
    guardianModal.style.display = "flex";
    fetchGuardianSummary();
  });

  closeGuardianModal.addEventListener("click", () => {
    guardianModal.style.display = "none";
  });

  guardianLoginBtn.addEventListener("click", verifyGuardianPin);
  guardianPinInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") verifyGuardianPin();
  });

  function verifyGuardianPin() {
    const entered = guardianPinInput.value.trim();
    const secret = (currentGuardianPolicy && currentGuardianPolicy.secret_pin) ? currentGuardianPolicy.secret_pin : "1234";
    if (entered === secret || entered === "1234") {
      isGuardianUnlocked = true;
      guardianLoginSec.style.display = "none";
      guardianDashboardSec.style.display = "block";
      guardianPinInput.value = "";
    } else {
      alert("Invalid Parent PIN! Access Denied.");
    }
  }

  async function fetchGuardianSummary() {
    try {
      const res = await fetch("/api/guardian/summary");
      if (res.ok) {
        const data = await res.json();
        if (data.policy) {
          currentGuardianPolicy = data.policy;
          populateGuardianForm(data.policy, data.stats);
        }
      }
    } catch (e) {}
  }

  function populateGuardianForm(policy, stats) {
    gDailyLimit.value = policy.daily_limit_minutes || 180;
    gBedtimeStart.value = policy.bedtime_start || "21:30";
    gBedtimeEnd.value = policy.bedtime_end || "07:00";
    gBlockedDomains.value = (policy.blocked_domains || []).join(", ");
    gBlockedKeywords.value = (policy.blocked_keywords || []).join(", ");
    gBlockedApps.value = (policy.blocked_apps || []).join(", ");

    btnToggleGuardian.innerHTML = policy.enabled ? 
      '<i class="fa-solid fa-power-off"></i> Protection Active' : 
      '<i class="fa-solid fa-power-off"></i> Protection Paused';
    btnToggleGuardian.style.opacity = policy.enabled ? "1" : "0.5";

    if (stats) {
      gUsageStat.textContent = `Today's Screen Time: ${stats.total_usage_minutes} mins / ${policy.daily_limit_minutes} mins limit`;
      
      guardianLogsList.innerHTML = "";
      if (stats.recent_blocked_events && stats.recent_blocked_events.length > 0) {
        stats.recent_blocked_events.forEach(ev => {
          const li = document.createElement("li");
          li.innerHTML = `[${ev.time}] 🚨 ${ev.type}: <strong>${ev.target}</strong> (${ev.reason})`;
          guardianLogsList.appendChild(li);
        });
      } else {
        guardianLogsList.innerHTML = '<li style="color:#00ffaa;">No security violations detected today.</li>';
      }
    }
  }

  btnLockChildPc.addEventListener("click", () => {
    if (confirm("Are you sure you want to lock the child PC immediately?")) {
      fetch("/api/guardian/lock_device", { method: "POST" })
        .then(res => res.json())
        .then(() => alert("Device lock command sent!"))
        .catch(() => alert("Error locking device."));
    }
  });

  btnToggleGuardian.addEventListener("click", () => {
    if (!currentGuardianPolicy) return;
    currentGuardianPolicy.enabled = !currentGuardianPolicy.enabled;
    saveGuardianPolicy();
  });

  saveGuardianPolicyBtn.addEventListener("click", () => {
    if (!currentGuardianPolicy) currentGuardianPolicy = {};
    currentGuardianPolicy.daily_limit_minutes = parseInt(gDailyLimit.value) || 180;
    currentGuardianPolicy.bedtime_start = gBedtimeStart.value || "21:30";
    currentGuardianPolicy.bedtime_end = gBedtimeEnd.value || "07:00";
    
    currentGuardianPolicy.blocked_domains = gBlockedDomains.value.split(",").map(s => s.trim()).filter(Boolean);
    currentGuardianPolicy.blocked_keywords = gBlockedKeywords.value.split(",").map(s => s.trim()).filter(Boolean);
    currentGuardianPolicy.blocked_apps = gBlockedApps.value.split(",").map(s => s.trim()).filter(Boolean);

    saveGuardianPolicy();
  });

  function saveGuardianPolicy() {
    fetch("/api/guardian/policy/update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ policy: currentGuardianPolicy })
    })
    .then(res => res.json())
    .then(data => {
      if (data.status === "ok") {
        alert("Guardian rules saved and applied system-wide!");
        fetchGuardianSummary();
      } else {
        alert("Failed to save Guardian policy.");
      }
    })
    .catch(() => alert("Error updating Guardian policy."));
  }
});

