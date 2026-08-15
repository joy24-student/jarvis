/**
 * JARVIS Supreme Web Suite — AI Vision Crop Inspector (Keyboard Shortcut: Alt+V)
 * Interactive drag overlay for cropping webpage regions and sending them to Gemini 1.5 Flash Vision.
 */

(function () {
  let isCropping = false;
  let startX = 0, startY = 0;
  let overlayEl = null;
  let boxEl = null;
  let cleanupTimer = null;

  function initVisionCrop() {
    if (isCropping) {
      cancelCrop();
      return;
    }
    isCropping = true;

    overlayEl = document.createElement("div");
    overlayEl.id = "jarvis-vision-crop-overlay";
    overlayEl.style.cssText = "position:fixed;inset:0;background:rgba(0,120,160,0.06);outline:2px solid rgba(0,212,255,0.8);z-index:2147483646;cursor:crosshair;user-select:none;";

    boxEl = document.createElement("div");
    boxEl.style.cssText = "position:fixed;border:2px solid #00d4ff;background:rgba(0,212,255,0.15);box-shadow:0 0 10px #00d4ff;pointer-events:none;display:none;z-index:1000000;";

    overlayEl.appendChild(boxEl);
    document.body.appendChild(overlayEl);

    overlayEl.addEventListener("mousedown", onMouseDown);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("mouseup", onMouseUp);
    window.addEventListener("blur", cancelCrop);
    document.addEventListener("visibilitychange", onVisibilityChange);
    overlayEl.addEventListener("contextmenu", onContextMenu);
    cleanupTimer = setTimeout(cancelCrop, 15000);
  }

  function onMouseDown(e) {
    startX = e.clientX;
    startY = e.clientY;
    boxEl.style.left = `${startX}px`;
    boxEl.style.top = `${startY}px`;
    boxEl.style.width = "0px";
    boxEl.style.height = "0px";
    boxEl.style.display = "block";

    overlayEl.addEventListener("mousemove", onMouseMove);
  }

  function onMouseMove(e) {
    const curX = e.clientX;
    const curY = e.clientY;
    const w = Math.abs(curX - startX);
    const h = Math.abs(curY - startY);
    boxEl.style.left = `${Math.min(startX, curX)}px`;
    boxEl.style.top = `${Math.min(startY, curY)}px`;
    boxEl.style.width = `${w}px`;
    boxEl.style.height = `${h}px`;
  }

  function onMouseUp(e) {
    if (!isCropping || !boxEl || boxEl.style.display === "none") return;
    const rect = boxEl.getBoundingClientRect();
    cancelCrop();

    if (rect.width > 20 && rect.height > 20) {
      notifyJarvisVisionCrop({
        type: "VISION_CROP_CAPTURED",
        region: [Math.round(rect.left), Math.round(rect.top), Math.round(rect.width), Math.round(rect.height)],
        viewport: { width: innerWidth, height: innerHeight, devicePixelRatio: window.devicePixelRatio },
        url: window.location.href,
        timestamp: Date.now()
      });
    }
  }

  function onKeyDown(e) {
    if (e.key === "Escape") {
      cancelCrop();
    }
  }

  function onVisibilityChange() {
    if (document.hidden) cancelCrop();
  }

  function onContextMenu(e) {
    e.preventDefault();
    cancelCrop();
  }

  function cancelCrop() {
    isCropping = false;
    if (overlayEl) overlayEl.remove();
    overlayEl = null;
    boxEl = null;
    clearTimeout(cleanupTimer);
    cleanupTimer = null;
    window.removeEventListener("keydown", onKeyDown);
    window.removeEventListener("mouseup", onMouseUp);
    window.removeEventListener("blur", cancelCrop);
    document.removeEventListener("visibilitychange", onVisibilityChange);
  }

  function notifyJarvisVisionCrop(data) {
    if (typeof chrome !== "undefined" && chrome.runtime) {
      chrome.runtime.sendMessage({
        target: "JARVIS_BACKEND",
        data: data
      });
    }
  }

  // Listen for keyboard command or message
  if (typeof chrome !== "undefined" && chrome.runtime) {
    chrome.runtime.onMessage.addListener((cmd, sender, sendResponse) => {
      if (cmd.action === "TRIGGER_VISION_CROP" || cmd.type === "TRIGGER_VISION_CROP") {
        initVisionCrop();
        sendResponse({ success: true, message: "Vision crop started" });
      }
      return true;
    });
  }

})();
