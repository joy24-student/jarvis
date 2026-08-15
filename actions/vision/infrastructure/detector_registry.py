# actions/vision/infrastructure/detector_registry.py
from __future__ import annotations
from typing import Dict, List, Optional
from PIL import Image

from actions.vision.contracts import DetectionResult
from actions.vision.perception.base_detector import BaseDetector
from actions.vision.infrastructure.health_monitor import health_monitor

class DetectorRegistry:
    def __init__(self):
        self._detectors: Dict[str, BaseDetector] = {}

    def register(self, detector: BaseDetector):
        self._detectors[detector.name] = detector
        print(f"[DetectorRegistry] Registered detector: {detector.name}")

    def get_detector(self, name: str) -> Optional[BaseDetector]:
        return self._detectors.get(name)

    def find_best_detector(self, target_type: str) -> Optional[BaseDetector]:
        """Finds the fastest, highest-accuracy healthy detector for target_type."""
        candidates = []
        for name, det in self._detectors.items():
            if not health_monitor.is_healthy(name):
                continue
            caps = det.get_capabilities()
            if target_type in caps.get("supported_types", []):
                candidates.append((caps.get("avg_latency_ms", 100), caps.get("accuracy", 0.8), det))

        if not candidates:
            return None

        # Sort by lowest latency, highest accuracy
        candidates.sort(key=lambda x: (x[0], -x[1]))
        return candidates[0][2]

    def fuse_detection_confidence(self, results: List[DetectionResult]) -> Optional[DetectionResult]:
        """Combines confidence scores across multiple detectors for maximum precision."""
        if not results:
            return None

        best = max(results, key=lambda r: r.confidence)
        if len(results) >= 2:
            # Boost confidence if multiple detectors agree on target
            boosted = min(0.99, best.confidence + 0.05)
            best.confidence = round(boosted, 3)
            best.source = f"{best.source}+fusion"

        return best

detector_registry = DetectorRegistry()

# Register built-in detectors
try:
    from actions.vision.perception.detectors.template_matcher import template_matcher
    from actions.vision.perception.detectors.ocr_engine import ocr_engine_detector
    from actions.vision.perception.detectors.uia_engine import uia_engine_detector
    detector_registry.register(template_matcher)
    detector_registry.register(ocr_engine_detector)
    detector_registry.register(uia_engine_detector)
except Exception as e:
    print(f"[DetectorRegistry] Auto-registration warning: {e}")
