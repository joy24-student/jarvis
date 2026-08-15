# actions/vision/infrastructure/health_monitor.py
from __future__ import annotations
from enum import Enum
import time

class SubsystemStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    OFFLINE = "offline"

class HealthMonitor:
    def __init__(self):
        self._statuses = {
            "ocr": SubsystemStatus.HEALTHY,
            "template": SubsystemStatus.HEALTHY,
            "uia": SubsystemStatus.HEALTHY,
            "semantic": SubsystemStatus.HEALTHY,
            "capture": SubsystemStatus.HEALTHY
        }
        self._failure_counts = {k: 0 for k in self._statuses}
        self._last_failure_time = {k: 0.0 for k in self._statuses}

    def record_success(self, component: str):
        if component in self._statuses:
            self._failure_counts[component] = 0
            self._statuses[component] = SubsystemStatus.HEALTHY

    def record_failure(self, component: str):
        if component in self._statuses:
            self._failure_counts[component] += 1
            self._last_failure_time[component] = time.time()
            if self._failure_counts[component] >= 3:
                self._statuses[component] = SubsystemStatus.DEGRADED
            if self._failure_counts[component] >= 5:
                self._statuses[component] = SubsystemStatus.OFFLINE
                print(f"[HealthMonitor] ⚠️ Component '{component}' tripped circuit breaker -> OFFLINE")

    def is_healthy(self, component: str) -> bool:
        status = self.get_status(component)
        return status in (SubsystemStatus.HEALTHY, SubsystemStatus.DEGRADED)

    def get_status(self, component: str) -> SubsystemStatus:
        # Auto-recover after 30s timeout
        if component in self._last_failure_time:
            if time.time() - self._last_failure_time[component] > 30.0:
                self._failure_counts[component] = 0
                self._statuses[component] = SubsystemStatus.HEALTHY
        return self._statuses.get(component, SubsystemStatus.OFFLINE)

    def get_all_statuses(self) -> dict[str, str]:
        return {k: self.get_status(k).value for k in self._statuses}

health_monitor = HealthMonitor()
