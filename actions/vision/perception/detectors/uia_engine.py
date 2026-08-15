# actions/vision/perception/detectors/uia_engine.py
from __future__ import annotations
import time
from PIL import Image

from actions.vision.contracts import DetectionResult, BoundingBox
from actions.vision.perception.base_detector import BaseDetector

class UIAutomationDetector(BaseDetector):
    def __init__(self):
        super().__init__(name="uia_engine", timeout_ms=150)

    def get_capabilities(self) -> dict:
        return {
            "supported_types": ["button", "menu_item", "input_field", "window"],
            "avg_latency_ms": 15,
            "accuracy": 0.98,
            "cpu_cost": "low",
            "requires_gpu": False
        }

    def detect(self, target: str, img: Image.Image, region: tuple | None = None) -> DetectionResult | None:
        """
        Query Windows native UI Automation accessibility tree to locate element bounds by title/automation_id.
        """
        start_t = time.time()
        try:
            from automation_platform.automation.ui_automation import uia_engine
            # Detector timeouts must stay short; the visual cascade owns retries.
            res = uia_engine.find_element(title=target, timeout=max(0.15, self.timeout_ms / 1000.0))
            if res:
                if isinstance(res, dict) and "rect" in res:
                    r = res["rect"]
                else:
                    rect = res.rectangle()
                    r = (rect.left, rect.top, rect.right, rect.bottom)
                w = r[2] - r[0]
                h = r[3] - r[1]
                if w <= 0 or h <= 0:
                    return None
                bbox = BoundingBox(x=r[0], y=r[1], width=w, height=h)
                dur_ms = (time.time() - start_t) * 1000.0
                return DetectionResult(
                    type="button",
                    label=target,
                    confidence=0.98,
                    bounding_box=bbox,
                    coordinate_space="global",
                    source="uia_engine",
                    metadata={"duration_ms": round(dur_ms, 2)}
                )
        except Exception:
            pass

        return None

uia_engine_detector = UIAutomationDetector()
