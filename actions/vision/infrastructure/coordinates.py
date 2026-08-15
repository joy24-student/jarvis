# actions/vision/infrastructure/coordinates.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Tuple
import ctypes

@dataclass
class DisplayMonitor:
    index: int
    left: int
    top: int
    width: int
    height: int
    is_primary: bool

class CoordinateConverter:
    def __init__(self):
        self._monitors = self._detect_monitors()

    def _detect_monitors(self) -> list[DisplayMonitor]:
        monitors = []
        try:
            import mss
            with mss.mss() as sct:
                for idx, m in enumerate(sct.monitors):
                    if idx == 0:
                        continue # mss index 0 is bounding box of all monitors combined
                    monitors.append(DisplayMonitor(
                        index=idx,
                        left=m["left"],
                        top=m["top"],
                        width=m["width"],
                        height=m["height"],
                        is_primary=(idx == 1)
                    ))
        except Exception:
            # Fallback to single primary display
            user32 = ctypes.windll.user32
            w = user32.GetSystemMetrics(0)
            h = user32.GetSystemMetrics(1)
            monitors.append(DisplayMonitor(index=1, left=0, top=0, width=w, height=h, is_primary=True))
        return monitors

    def get_monitors(self) -> list[DisplayMonitor]:
        return self._monitors

    def monitor_to_global(self, monitor_index: int, rel_x: int, rel_y: int) -> Tuple[int, int]:
        """Convert monitor-relative (rel_x, rel_y) to global desktop (x, y)."""
        for m in self._monitors:
            if m.index == monitor_index:
                return m.left + rel_x, m.top + rel_y
        return rel_x, rel_y

    def global_to_monitor(self, global_x: int, global_y: int) -> Tuple[int, Tuple[int, int]]:
        """Convert global desktop (x, y) to (monitor_index, (rel_x, rel_y))."""
        for m in self._monitors:
            if m.left <= global_x < m.left + m.width and m.top <= global_y < m.top + m.height:
                return m.index, (global_x - m.left, global_y - m.top)
        return 1, (global_x, global_y)

    def window_to_global(self, hwnd: int, rel_x: int, rel_y: int) -> Tuple[int, int]:
        """Convert window-relative coordinates to global desktop coordinates."""
        try:
            rect = ctypes.wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
            return rect.left + rel_x, rect.top + rel_y
        except Exception:
            return rel_x, rel_y

    def region_to_global(self, region_x: int, region_y: int, rel_x: int, rel_y: int) -> Tuple[int, int]:
        """Convert region-relative coordinates to global desktop coordinates."""
        return region_x + rel_x, region_y + rel_y

coordinate_converter = CoordinateConverter()
