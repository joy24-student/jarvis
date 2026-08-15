# actions/vision/infrastructure/window_manager.py
from __future__ import annotations
import ctypes
import os
import time
from typing import Optional, List, Dict
import win32gui
import win32process
import psutil

class WindowManager:
    def __init__(self):
        self._own_pid = os.getpid()
        self._last_external_hwnd = 0
        try:
            # Set Process DPI Awareness for accurate pixel bounds on scaled displays
            ctypes.windll.shcore.SetProcessDpiAwareness(2) # PROCESS_PER_MONITOR_DPI_AWARE
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

    def get_foreground_window(self) -> Dict:
        """Returns metadata of currently active foreground window."""
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return {"hwnd": 0, "title": "", "process": "", "rect": (0, 0, 0, 0)}

        title = win32gui.GetWindowText(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        proc_name = ""
        try:
            if pid:
                proc_name = psutil.Process(pid).name().lower()
        except Exception:
            pass

        rect = win32gui.GetWindowRect(hwnd)
        return {
            "hwnd": hwnd,
            "title": title,
            "process": proc_name,
            "pid": pid,
            "class_name": win32gui.GetClassName(hwnd),
            "rect": rect, # (left, top, right, bottom)
            "width": rect[2] - rect[0],
            "height": rect[3] - rect[1]
        }

    def _is_safe_vision_target(self, hwnd: int) -> bool:
        """Reject JARVIS, selectors, desktop shells, and transient tool windows."""
        if not hwnd or not win32gui.IsWindow(hwnd) or not win32gui.IsWindowVisible(hwnd):
            return False
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if not pid or pid == self._own_pid:
                return False
            title = win32gui.GetWindowText(hwnd).strip().lower()
            class_name = win32gui.GetClassName(hwnd).lower()
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            if right - left < 200 or bottom - top < 150:
                return False
            if class_name in {"progman", "workerw", "shell_traywnd"}:
                return False
            if any(marker in title for marker in ("screen area capture", "capture screen area", "vision crop overlay")):
                return False
            ex_style = win32gui.GetWindowLong(hwnd, -20)  # GWL_EXSTYLE
            if ex_style & 0x00000080:  # WS_EX_TOOLWINDOW
                return False
            return bool(title)
        except Exception:
            return False

    def resolve_vision_target(self, requested_hwnd: int | None = None) -> int:
        """Resolve the real application behind JARVIS without touching overlays."""
        candidates = [int(requested_hwnd or 0), int(win32gui.GetForegroundWindow() or 0), self._last_external_hwnd]
        for hwnd in candidates:
            if self._is_safe_vision_target(hwnd):
                self._last_external_hwnd = hwnd
                return hwnd
        for window in self.enumerate_windows():
            hwnd = int(window["hwnd"])
            if self._is_safe_vision_target(hwnd):
                self._last_external_hwnd = hwnd
                return hwnd
        return 0

    def enumerate_windows(self) -> List[Dict]:
        """Returns list of all visible top-level desktop windows."""
        windows = []

        def _enum_cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
                title = win32gui.GetWindowText(hwnd)
                rect = win32gui.GetWindowRect(hwnd)
                width = rect[2] - rect[0]
                height = rect[3] - rect[1]
                if width > 100 and height > 100:
                    windows.append({
                        "hwnd": hwnd,
                        "title": title,
                        "pid": win32process.GetWindowThreadProcessId(hwnd)[1],
                        "class_name": win32gui.GetClassName(hwnd),
                        "rect": rect,
                        "width": width,
                        "height": height
                    })

        win32gui.EnumWindows(_enum_cb, None)
        return windows

    def bring_to_front(self, hwnd: int) -> bool:
        """Brings target window handle to front."""
        try:
            win32gui.ShowWindow(hwnd, 9) # SW_RESTORE
            win32gui.SetForegroundWindow(hwnd)
            return True
        except Exception:
            try:
                # Force foreground focus workaround
                ctypes.windll.user32.SwitchToThisWindow(hwnd, True)
                return True
            except Exception:
                return False

    def maximize(self, hwnd: int) -> bool:
        """Maximize a real top-level window and verify that Windows accepted it."""
        if not hwnd or not win32gui.IsWindow(hwnd):
            return False
        try:
            # SW_RESTORE first is important for minimized windows. Calling only
            # SW_MAXIMIZE on an iconic Chromium window is unreliable.
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, 9)  # SW_RESTORE
                time.sleep(0.08)
            win32gui.ShowWindow(hwnd, 3)      # SW_MAXIMIZE
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.12)
            return bool(win32gui.IsZoomed(hwnd))
        except Exception:
            try:
                ctypes.windll.user32.ShowWindow(hwnd, 3)
                ctypes.windll.user32.SwitchToThisWindow(hwnd, True)
                time.sleep(0.12)
                return bool(ctypes.windll.user32.IsZoomed(hwnd))
            except Exception:
                return False

    def prepare_for_vision(self, hwnd: int | None = None, maximize: bool = True) -> Dict:
        """Foreground and, by default, maximize the window used by a vision task.

        The returned snapshot is taken *after* the window settles so callers can
        safely use it as their coordinate-space anchor.
        """
        hwnd = self.resolve_vision_target(hwnd)
        if not hwnd:
            # No safe external application exists. Never maximize JARVIS itself.
            return {"hwnd": 0, "title": "", "process": "", "pid": 0, "rect": (0, 0, 0, 0), "width": 0, "height": 0}

        if maximize:
            self.maximize(hwnd)
        else:
            self.bring_to_front(hwnd)

        # Give browsers and GPU-rendered applications a short chance to repaint.
        previous = None
        for _ in range(5):
            try:
                current = win32gui.GetWindowRect(hwnd)
            except Exception:
                break
            if current == previous:
                break
            previous = current
            time.sleep(0.05)

        return self.get_foreground_window()

    def find_window_by_title(self, search_title: str) -> Optional[Dict]:
        search_lower = search_title.lower()
        for w in self.enumerate_windows():
            if search_lower in w["title"].lower():
                return w
        return None

window_manager = WindowManager()
