# actions/vision/memory/element_memory.py
from __future__ import annotations
import json
import time
from pathlib import Path
from actions.vision.contracts import DetectionResult, BoundingBox

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
ELEMENT_MEMORY_PATH = BASE_DIR / "config" / "vision" / "memory" / "element_memory.json"

class ElementMemory:
    def __init__(self):
        ELEMENT_MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._memory = self._load()

    def _load(self) -> dict:
        if ELEMENT_MEMORY_PATH.exists():
            try:
                return json.loads(ELEMENT_MEMORY_PATH.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def save(self):
        try:
            ELEMENT_MEMORY_PATH.write_text(json.dumps(self._memory, indent=2), encoding="utf-8")
        except Exception:
            pass

    def remember_element(self, app_name: str, element_label: str, result: DetectionResult, context: dict | None = None):
        key = f"{app_name.lower()}:{element_label.lower()}"
        self._memory[key] = {
            "label": result.label,
            "confidence": result.confidence,
            "bounding_box": result.bounding_box.to_dict() if result.bounding_box else None,
            "source": result.source,
            "timestamp": time.time(),
            "context": context or {},
        }
        self.save()

    def recall_element(self, app_name: str, element_label: str, max_age_seconds: float = 10.0, context: dict | None = None) -> DetectionResult | None:
        key = f"{app_name.lower()}:{element_label.lower()}"
        entry = self._memory.get(key)
        if not entry:
            return None

        if time.time() - entry["timestamp"] > max_age_seconds:
            return None # Expired

        if context is not None and entry.get("context", {}) != context:
            return None

        b = entry["bounding_box"]
        if not b:
            return None

        bbox = BoundingBox(x=b["x"], y=b["y"], width=b["width"], height=b["height"])
        return DetectionResult(
            label=entry["label"],
            confidence=entry["confidence"],
            bounding_box=bbox,
            source=f"memory:{entry['source']}",
            timestamp=entry["timestamp"]
        )

element_memory = ElementMemory()
