# Vision and browser extension

## Vision task lifecycle

Every unified vision task now follows the same lifecycle:

1. Resolve the most recent real application window. JARVIS's own process, frameless tools, desktop shells, and capture overlays are explicitly excluded.
2. Restore it if minimized, maximize it, bring it to the foreground, and wait briefly for its bounds to settle.
3. Capture the physical monitor containing that window. The captured image records its virtual-desktop origin, monitor index, and backend.
4. Prefer structured UI information. Browser tasks use the extension DOM; native applications use Windows UI Automation.
5. Fall back through templates, OCR, and semantic image reasoning.
6. Convert screenshot-local detections into virtual-desktop coordinates before input.
7. Do not reuse an element unless its window rectangle and screen fingerprint still match. Click actions bypass the coordinate cache.

If the desktop is locked or capture fails, the task returns an error. It does not create a synthetic screen and click against it.

## How the browser extension works

The unpacked Manifest V3 extension in `browser_extension/` has three layers:

- `background.js` is the service worker. It maintains a local-only WebSocket connection to `ws://127.0.0.1:8765`, manages tabs/windows, and forwards commands and responses.
- `content_script.js` runs inside each normal webpage. It reads the DOM, enumerates visible interactive elements (including open shadow roots), ranks them by text, ARIA metadata, role, document region, and ordinal, then locates or clicks the best match.
- Files under `core/` provide optional page features such as selector generation, safety rules, AI-stream completion, history, and the Alt+V crop inspector.

The Python server is `automation_platform/browser_bridge.py`. On startup it accepts the extension connection and exposes synchronous helpers such as:

```python
bridge.maximize_window()
bridge.locate_semantic("first ChatGPT result link")
bridge.click_semantic("first ChatGPT result link")
bridge.read_dom("main")
```

For browser clicks, `VisionManager` first asks the extension to click the matching DOM node. This avoids DPI, zoom, toolbar-height, advertisement, and screen-position errors. If the extension is unavailable or the browser blocks content scripts on a protected page, the normal OCR/vision cascade is used.

Alt+V draws a page-region selector. The content script reports the CSS-pixel region and viewport scale; the service worker captures the visible tab and sends both to Python. The bridge listens for `VISION_CROP_CAPTURED`.

Both the browser crop selector and the desktop region selector keep the underlying page visible and automatically close after 15 seconds. Escape, right-click, losing focus, or changing tabs also cancels the browser selector, preventing a stuck full-screen dimmer.

### Installation

1. Start JARVIS so the local WebSocket server is listening.
2. Open `chrome://extensions` or `edge://extensions`.
3. Enable Developer mode.
4. Choose **Load unpacked** and select the repository's `browser_extension` directory.
5. Reload the extension after changing its source. Its popup/side panel should report `Connected`.

Chrome internal pages, the extension store, PDF viewers, and some policy-managed pages do not permit content-script injection. Visual fallback is expected on those pages.

## Advanced vision API

Call through the manager:

```python
from actions.vision.manager import vision_manager

result = vision_manager.analyze_advanced(
    capabilities=["objects", "segmentation", "faces", "activities", "ocr", "depth"]
)
```

Current local capabilities:

- Object detection and tracking: a local `yolo11n.pt`/`yolov8n.pt` model when available; OpenCV person detection otherwise. Track IDs persist across streamed frames.
- Segmentation: model instance masks when supported; honest foreground/background GrabCut masks otherwise.
- Faces: OpenCV face detection. Identity matching is disabled unless a user explicitly enrolls a face with `consent=True`; enrollment is memory-only.
- Activity: temporal tracked-object motion classified as stationary, moving, or walking/running for tracked people.
- OCR: Tesseract words with confidence and bounding boxes.
- Depth/3D: OpenCV stereo SGBM with a left/right image pair, optional calibrated metric depth and XYZ point-cloud projection, or a local MiDaS ONNX model for monocular relative depth.

Optional weights belong in `config/vision/models/`:

```text
yolo11n.pt       object detection; segmentation requires a segmentation-capable YOLO weight
midas_small.onnx monocular relative depth
```

Install `ultralytics` only if YOLO weights will be used. Install `face_recognition` only if consented identity matching is required. No model is downloaded automatically, and no face template is persisted by this module.

Depth values are relative unless the stereo camera is calibrated with focal length and baseline. They must not be presented as metric distance without calibration.
