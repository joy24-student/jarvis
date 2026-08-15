# actions/vision/contracts.py
from __future__ import annotations
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

@dataclass
class BoundingBox:
    x: int
    y: int
    width: int
    height: int

    @property
    def center_x(self) -> int:
        return self.x + self.width // 2

    @property
    def center_y(self) -> int:
        return self.y + self.height // 2

    @property
    def tuple_box(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.width, self.height)

    def to_dict(self) -> dict:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "center_x": self.center_x,
            "center_y": self.center_y
        }

@dataclass
class DetectionResult:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: str = "element" # text, icon, button, window, region
    label: str = ""
    confidence: float = 0.0
    bounding_box: Optional[BoundingBox] = None
    coordinate_space: str = "global" # global, monitor, window, region
    source: str = "unknown" # template, ocr, uia, semantic, cache
    timestamp: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "label": self.label,
            "confidence": self.confidence,
            "bounding_box": self.bounding_box.to_dict() if self.bounding_box else None,
            "coordinate_space": self.coordinate_space,
            "source": self.source,
            "timestamp": self.timestamp,
            "metadata": self.metadata
        }

@dataclass
class ActionRequest:
    action: str # click, hover, move, drag, type
    target: str = ""
    profile: str = "fast" # instant, fast, human
    timeout_ms: int = 5000
    verify: bool = True
    params: dict = field(default_factory=dict)

@dataclass
class ActionResult:
    success: bool
    duration_ms: float
    attempts: int = 1
    verification: bool = False
    error: str = ""
    result_data: Any = None

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "duration_ms": self.duration_ms,
            "attempts": self.attempts,
            "verification": self.verification,
            "error": self.error,
            "result_data": str(self.result_data) if self.result_data else None
        }
