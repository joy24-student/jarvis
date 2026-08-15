# actions/vision/perception/base_detector.py
from __future__ import annotations
import time
from abc import ABC, abstractmethod
from typing import Optional
from PIL import Image

from actions.vision.contracts import DetectionResult, BoundingBox

class BaseDetector(ABC):
    def __init__(self, name: str, timeout_ms: int = 1000):
        self.name = name
        self.timeout_ms = timeout_ms

    @abstractmethod
    def get_capabilities(self) -> dict:
        """
        Returns capability manifest:
        {
            "supported_types": ["icon", "button", "text"],
            "avg_latency_ms": 15,
            "accuracy": 0.95,
            "cpu_cost": "low",
            "requires_gpu": False
        }
        """
        pass

    @abstractmethod
    def detect(self, target: str, img: Image.Image, region: tuple | None = None) -> Optional[DetectionResult]:
        """Performs detection within timeout_ms constraint."""
        pass
