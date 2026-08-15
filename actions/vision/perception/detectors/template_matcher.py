# actions/vision/perception/detectors/template_matcher.py
from __future__ import annotations
import os
import time
import cv2
import numpy as np
from PIL import Image

from actions.vision.contracts import DetectionResult, BoundingBox
from actions.vision.perception.base_detector import BaseDetector

class OpenCVTemplateMatcher(BaseDetector):
    def __init__(self, confidence_threshold: float = 0.82):
        super().__init__(name="template_matcher", timeout_ms=100)
        self.confidence_threshold = confidence_threshold

    def get_capabilities(self) -> dict:
        return {
            "supported_types": ["icon", "button", "logo"],
            "avg_latency_ms": 12,
            "accuracy": 0.96,
            "cpu_cost": "low",
            "requires_gpu": False
        }

    def detect(self, target: str, img: Image.Image, region: tuple | None = None) -> DetectionResult | None:
        """
        Target is expected to be a file path to template image, or an asset key.
        Performs multi-scale OpenCV template matching.
        """
        start_t = time.time()
        template_path = target
        if not os.path.exists(template_path):
            return None

        try:
            # Convert PIL screen to OpenCV BGR
            screen_cv = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
            template_cv = cv2.imread(template_path)
            if template_cv is None:
                return None

            th, tw = template_cv.shape[:2]
            if screen_cv.shape[0] < th or screen_cv.shape[1] < tw:
                return None

            # Multi-scale template matching across high-DPI display scaling factors
            best_match = None
            best_val = -1.0

            for scale in [1.0, 0.8, 0.9, 1.25, 1.33, 1.5, 1.75, 2.0]:
                if scale != 1.0:
                    scaled_w = int(tw * scale)
                    scaled_h = int(th * scale)
                    if scaled_w > screen_cv.shape[1] or scaled_h > screen_cv.shape[0]:
                        continue
                    tmpl = cv2.resize(template_cv, (scaled_w, scaled_h), interpolation=cv2.INTER_AREA)
                else:
                    tmpl = template_cv
                
                res = cv2.matchTemplate(screen_cv, tmpl, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(res)

                if max_val > best_val:
                    best_val = max_val
                    sw, sh = (tmpl.shape[1], tmpl.shape[0])
                    best_match = (max_loc[0], max_loc[1], sw, sh)

            dur_ms = (time.time() - start_t) * 1000.0

            if best_val >= self.confidence_threshold and best_match:
                x, y, w, h = best_match
                bbox = BoundingBox(x=x, y=y, width=w, height=h)
                return DetectionResult(
                    type="icon",
                    label=os.path.basename(target),
                    confidence=float(best_val),
                    bounding_box=bbox,
                    coordinate_space="screenshot",
                    source="template_matcher",
                    metadata={"duration_ms": round(dur_ms, 2)}
                )
        except Exception as e:
            print(f"[OpenCVTemplateMatcher] Error: {e}")

        return None

template_matcher = OpenCVTemplateMatcher()
