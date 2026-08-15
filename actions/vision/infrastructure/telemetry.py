# actions/vision/infrastructure/telemetry.py
from __future__ import annotations
import time
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
TELEMETRY_LOG = BASE_DIR / "config" / "vision" / "history" / "telemetry_metrics.json"

class TelemetryLogger:
    def __init__(self):
        TELEMETRY_LOG.parent.mkdir(parents=True, exist_ok=True)
        self._metrics = []

    def log_detection(self, detector: str, duration_ms: float, confidence: float, cache_hit: bool):
        entry = {
            "timestamp": time.time(),
            "detector": detector,
            "duration_ms": round(duration_ms, 2),
            "confidence": round(confidence, 3),
            "cache_hit": cache_hit
        }
        self._metrics.append(entry)
        if len(self._metrics) > 100:
            self._metrics.pop(0)

    def get_summary(self) -> dict:
        if not self._metrics:
            return {"total_calls": 0, "avg_duration_ms": 0.0, "cache_hit_rate": 0.0}

        avg_dur = sum(m["duration_ms"] for m in self._metrics) / len(self._metrics)
        cache_hits = sum(1 for m in self._metrics if m["cache_hit"])
        hit_rate = (cache_hits / len(self._metrics)) * 100.0

        return {
            "total_calls": len(self._metrics),
            "avg_duration_ms": round(avg_dur, 2),
            "cache_hit_rate_pct": round(hit_rate, 1)
        }

telemetry = TelemetryLogger()
