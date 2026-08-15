# actions/vision/reasoning/semantic_reasoner.py
from __future__ import annotations
import base64
import io
import json
import re
import time
import urllib.request
from pathlib import Path
from PIL import Image

from actions.vision.contracts import DetectionResult, BoundingBox

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

class SemanticReasoner:
    def __init__(self, timeout_ms: int = 6000):
        self.timeout_ms = timeout_ms

    def _load_gemini_key(self) -> str:
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            return d.get("gemini_api_key", "")
        except Exception:
            return ""

    def _img_to_base64(self, img: Image.Image) -> str:
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    def locate_element_semantically(self, target_description: str, img: Image.Image) -> DetectionResult | None:
        """
        Uses Gemini / OpenRouter Vision to locate any semantic visual element.
        Returns structured DetectionResult with bounding box.
        """
        start_t = time.time()
        width, height = img.size

        prompt = (
            f"Image dimensions are {width}x{height} pixels. "
            f"Locate the visual element, button, or icon described as: '{target_description}'. "
            f"Return ONLY valid JSON matching this schema: "
            f'{{"found": true, "x": center_pixel_x, "y": center_pixel_y, "w": width, "h": height, "confidence": 0.95}} '
            f'or {{"found": false}}'
        )

        try:
            from actions.supreme.screen_vision_ocr import ScreenVisionOCR
            ok, answer = ScreenVisionOCR().analyze_screen(prompt, img=img)
            if ok and answer:
                match = re.search(r'\{.*\}', answer, re.DOTALL)
                if match:
                    d = json.loads(match.group(0))
                    if d.get("found") and "x" in d and "y" in d:
                        cx, cy = int(d["x"]), int(d["y"])
                        w = int(d.get("w", 30))
                        h = int(d.get("h", 30))
                        x = max(0, cx - w // 2)
                        y = max(0, cy - h // 2)
                        conf = float(d.get("confidence", 0.90))
                        dur_ms = (time.time() - start_t) * 1000.0

                        return DetectionResult(
                            type="semantic_element",
                            label=target_description,
                            confidence=conf,
                            bounding_box=BoundingBox(x=x, y=y, width=w, height=h),
                            coordinate_space="screenshot",
                            source="semantic_reasoner",
                            metadata={"duration_ms": round(dur_ms, 2)}
                        )
        except Exception as e:
            print(f"[SemanticReasoner] Vision error: {e}")

        return None

semantic_reasoner = SemanticReasoner()
