# actions/vision/infrastructure/resource_manager.py
from __future__ import annotations
import psutil
import time

class ResourceManager:
    def __init__(self, max_cpu_percent: float = 85.0, max_ram_percent: float = 90.0):
        self.max_cpu_percent = max_cpu_percent
        self.max_ram_percent = max_ram_percent
        self._last_check_time = 0.0
        self._cached_cpu = 0.0
        self._cached_ram = 0.0

    def get_system_load(self) -> tuple[float, float]:
        """Returns (cpu_percent, ram_percent). Cached for 0.5s for fast calls."""
        now = time.time()
        if now - self._last_check_time > 0.5:
            self._cached_cpu = psutil.cpu_percent(interval=None)
            self._cached_ram = psutil.virtual_memory().percent
            self._last_check_time = now
        return self._cached_cpu, self._cached_ram

    def can_execute_heavy_task(self) -> bool:
        """Returns True if CPU/RAM load is safe for heavy vision or OCR tasks."""
        cpu, ram = self.get_system_load()
        if cpu > self.max_cpu_percent or ram > self.max_ram_percent:
            print(f"[ResourceManager] Throttling heavy task: CPU={cpu}%, RAM={ram}%")
            return False
        return True

    def wait_for_resources(self, timeout_seconds: float = 2.0) -> bool:
        """Waits briefly if system is under heavy load."""
        start = time.time()
        while time.time() - start < timeout_seconds:
            if self.can_execute_heavy_task():
                return True
            time.sleep(0.2)
        return False

resource_manager = ResourceManager()
