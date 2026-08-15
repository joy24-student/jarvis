/**
 * JARVIS Interactive AI Vision Image Crop & Screen Analysis Engine
 */
const JARVIS_ScreenshotEngine = {
  
  async captureElementScreenshot(element) {
    if (!element) return null;
    try {
      const rect = element.getBoundingClientRect();
      return {
        width: Math.round(rect.width),
        height: Math.round(rect.height),
        x: Math.round(rect.left),
        y: Math.round(rect.top)
      };
    } catch (e) {
      return null;
    }
  },

  startCropTool(onCropComplete) {
    // Remove existing crop overlay if present
    const existing = document.getElementById("jarvis-crop-overlay");
    if (existing) existing.remove();

    const overlay = document.createElement("div");
    overlay.id = "jarvis-crop-overlay";
    overlay.style.cssText = `
      position: fixed;
      top: 0;
      left: 0;
      width: 100vw;
      height: 100vh;
      background: rgba(0, 10, 20, 0.4);
      z-index: 9999999;
      cursor: crosshair;
      user-select: none;
    `;

    const cropBox = document.createElement("div");
    cropBox.style.cssText = `
      position: absolute;
      border: 2px dashed #00d4ff;
      background: rgba(0, 212, 255, 0.15);
      box-shadow: 0 0 15px rgba(0, 212, 255, 0.6);
      pointer-events: none;
      display: none;
    `;

    const hint = document.createElement("div");
    hint.style.cssText = `
      position: fixed;
      top: 15px;
      left: 50%;
      transform: translateX(-50%);
      background: #00060a;
      border: 1px solid #00d4ff;
      color: #00ff88;
      padding: 8px 16px;
      border-radius: 20px;
      font-family: sans-serif;
      font-size: 13px;
      font-weight: bold;
      z-index: 10000000;
      box-shadow: 0 4px 15px rgba(0,0,0,0.8);
    `;
    hint.textContent = "📐 Click and drag to crop image region for AI Vision Analysis (Press ESC to cancel)";

    overlay.appendChild(cropBox);
    overlay.appendChild(hint);
    document.body.appendChild(overlay);

    let startX = 0, startY = 0, isDragging = false;

    const onMouseDown = (e) => {
      isDragging = true;
      startX = e.clientX;
      startY = e.clientY;
      cropBox.style.left = startX + "px";
      cropBox.style.top = startY + "px";
      cropBox.style.width = "0px";
      cropBox.style.height = "0px";
      cropBox.style.display = "block";
    };

    const onMouseMove = (e) => {
      if (!isDragging) return;
      const currentX = e.clientX;
      const currentY = e.clientY;
      const left = Math.min(startX, currentX);
      const top = Math.min(startY, currentY);
      const width = Math.abs(currentX - startX);
      const height = Math.abs(currentY - startY);

      cropBox.style.left = left + "px";
      cropBox.style.top = top + "px";
      cropBox.style.width = width + "px";
      cropBox.style.height = height + "px";
    };

    const onMouseUp = async (e) => {
      if (!isDragging) return;
      isDragging = false;
      const endX = e.clientX;
      const endY = e.clientY;

      const rect = {
        left: Math.min(startX, endX),
        top: Math.min(startY, endY),
        width: Math.abs(endX - startX),
        height: Math.abs(endY - startY)
      };

      overlay.remove();

      if (rect.width < 10 || rect.height < 10) {
        console.warn("[JARVIS Crop] Selection too small.");
        return;
      }

      console.log("[JARVIS Crop] Cropped rect:", rect);
      if (onCropComplete) {
        onCropComplete(rect);
      }
    };

    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        overlay.remove();
        document.removeEventListener("keydown", onKeyDown);
      }
    };

    overlay.addEventListener("mousedown", onMouseDown);
    overlay.addEventListener("mousemove", onMouseMove);
    overlay.addEventListener("mouseup", onMouseUp);
    document.addEventListener("keydown", onKeyDown);
  }
};

window.JARVIS_ScreenshotEngine = JARVIS_ScreenshotEngine;
