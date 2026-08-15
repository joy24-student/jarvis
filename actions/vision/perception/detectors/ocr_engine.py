# actions/vision/perception/detectors/ocr_engine.py
from __future__ import annotations
import time
from PIL import Image, ImageEnhance, ImageFilter

from actions.vision.contracts import DetectionResult, BoundingBox
from actions.vision.perception.base_detector import BaseDetector

class OCREngineDetector(BaseDetector):
    def __init__(self, confidence_threshold: float = 0.55):
        super().__init__(name="ocr_engine", timeout_ms=300)
        self.confidence_threshold = confidence_threshold

    def get_capabilities(self) -> dict:
        return {
            "supported_types": ["text", "label", "word", "sentence"],
            "avg_latency_ms": 30,
            "accuracy": 0.92,
            "cpu_cost": "medium",
            "requires_gpu": False
        }

    def detect(self, target: str, img: Image.Image, region: tuple | None = None) -> DetectionResult | None:
        """
        Extracts bounding box coordinates of target text string on image using PyTesseract.
        """
        start_t = time.time()
        if img is None or not target:
            return None

        search_text = target.lower().strip()

        try:
            import pytesseract
            from actions.supreme.screen_vision_ocr import _configure_pytesseract
            _configure_pytesseract(pytesseract)
            # Preprocess image for maximum OCR accuracy (Grayscale + Contrast + Sharpen)
            proc_img = img.convert("L")
            proc_img = ImageEnhance.Contrast(proc_img).enhance(2.0)
            proc_img = proc_img.filter(ImageFilter.SHARPEN)

            data = pytesseract.image_to_data(proc_img, output_type=pytesseract.Output.DICT)
            n_boxes = len(data["text"])

            # 1. Multi-word phrase matching & contiguous bounding box merger
            search_words = search_text.split()
            if len(search_words) > 1:
                for i in range(n_boxes - len(search_words) + 1):
                    line_words = [data["text"][i + j].strip().lower() for j in range(len(search_words))]
                    if line_words == search_words or " ".join(line_words) == search_text:
                        xs = [data["left"][i + j] for j in range(len(search_words))]
                        ys = [data["top"][i + j] for j in range(len(search_words))]
                        rights = [data["left"][i + j] + data["width"][i + j] for j in range(len(search_words))]
                        bottoms = [data["top"][i + j] + data["height"][i + j] for j in range(len(search_words))]
                        
                        min_x, min_y = min(xs), min(ys)
                        merged_w = max(rights) - min_x
                        merged_h = max(bottoms) - min_y
                        
                        dur_ms = (time.time() - start_t) * 1000.0
                        return DetectionResult(
                            type="text_phrase",
                            label=search_text,
                            confidence=0.94,
                            bounding_box=BoundingBox(x=min_x, y=min_y, width=merged_w, height=merged_h),
                            coordinate_space="screenshot",
                            source="ocr_engine_phrase_merger",
                            metadata={"duration_ms": round(dur_ms, 2)}
                        )

            # 2. Single-word matching fallback
            best_match = None
            best_conf = 0.0

            for i in range(n_boxes):
                word = data["text"][i].strip()
                if word and search_text in word.lower():
                    conf = float(data["conf"][i]) / 100.0 if "conf" in data else 0.8
                    if conf > best_conf:
                        best_conf = conf
                        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
                        best_match = (x, y, w, h, word)

            dur_ms = (time.time() - start_t) * 1000.0

            if best_match:
                x, y, w, h, word = best_match
                bbox = BoundingBox(x=x, y=y, width=w, height=h)
                return DetectionResult(
                    type="text",
                    label=word,
                    confidence=best_conf if best_conf > 0 else 0.85,
                    bounding_box=bbox,
                    coordinate_space="screenshot",
                    source="ocr_engine",
                    metadata={"duration_ms": round(dur_ms, 2)}
                )
        except Exception as e:
            print(f"[OCREngineDetector] Error: {e}")

        return None

ocr_engine_detector = OCREngineDetector()
