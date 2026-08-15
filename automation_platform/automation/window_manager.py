"""
JARVIS v10 - Universal Window Manager
======================================
Win32 + pywinauto-based window enumeration, activation, focus detection,
and window layout management for any Windows application.
"""
from __future__ import annotations
import ctypes
import ctypes.wintypes
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    import win32gui
    import win32process
    import win32con
    import win32api
    WIN32_AVAILABLE = True
except ImportError:
    WIN32_AVAILABLE = False

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

user32 = ctypes.windll.user32


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    exe_name: str
    pid: int
    visible: bool
    rect: tuple        # (left, top, right, bottom)
    width: int
    height: int

    def to_dict(self) -> dict:
        return {
            "hwnd":     self.hwnd,
            "title":    self.title,
            "exe_name": self.exe_name,
            "pid":      self.pid,
            "visible":  self.visible,
            "width":    self.width,
            "height":   self.height,
        }


class WindowManager:
    """
    Universal Windows window manager.
    Enumerate, activate, resize, focus any application window.
    """

    def __init__(self):
        from automation_platform.core.logger import log
        self._log = log.get("window_manager")
        self._own_pid = os.getpid()
        self._last_external_hwnd = 0

    def _is_safe_vision_target(self, hwnd: int) -> bool:
        try:
            win = next((item for item in self.get_all_windows() if item.hwnd == hwnd), None)
            if not win or win.pid == self._own_pid or win.width < 200 or win.height < 150:
                return False
            title = win.title.lower()
            if any(marker in title for marker in ("screen area capture", "capture screen area", "vision crop overlay")):
                return False
            class_name = ""
            if WIN32_AVAILABLE:
                class_name = win32gui.GetClassName(hwnd).lower()
                if class_name in {"progman", "workerw", "shell_traywnd"}:
                    return False
                if win32gui.GetWindowLong(hwnd, -20) & 0x00000080:
                    return False
            return bool(win.title)
        except Exception:
            return False

    def resolve_vision_target(self, requested=None) -> int | None:
        requested_hwnd = self._resolve_hwnd(requested) if requested is not None else None
        focused = self.get_focused_window()
        candidates = [requested_hwnd, focused.hwnd if focused else None, self._last_external_hwnd]
        for hwnd in candidates:
            if hwnd and self._is_safe_vision_target(hwnd):
                self._last_external_hwnd = hwnd
                return hwnd
        for win in self.get_all_windows():
            if self._is_safe_vision_target(win.hwnd):
                self._last_external_hwnd = win.hwnd
                return win.hwnd
        return None

    # ── Enumeration ─────────────────────────────────────────────────────────────
    def get_all_windows(self, visible_only: bool = True) -> list[WindowInfo]:
        """Return all open windows."""
        windows = []

        def _enum(hwnd, _):
            try:
                if visible_only and not user32.IsWindowVisible(hwnd):
                    return True
                title = self._get_title(hwnd)
                if not title:
                    return True
                pid = self._get_pid(hwnd)
                exe = self._get_exe(pid)
                rect = self._get_rect(hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                windows.append(WindowInfo(
                    hwnd=hwnd, title=title, exe_name=exe,
                    pid=pid, visible=True, rect=rect,
                    width=w, height=h,
                ))
            except Exception:
                pass
            return True

        user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)(_enum), 0)
        return windows

    def find_window(self, app_name: str) -> Optional[WindowInfo]:
        """Find a window by partial title or exe name match."""
        app_lower = app_name.lower()
        for win in self.get_all_windows():
            if app_lower in win.title.lower() or app_lower in win.exe_name.lower():
                return win
        return None

    def find_all_matching(self, app_name: str) -> list[WindowInfo]:
        """Find all windows matching an app name."""
        app_lower = app_name.lower()
        return [
            w for w in self.get_all_windows()
            if app_lower in w.title.lower() or app_lower in w.exe_name.lower()
        ]

    # ── Focus & Activation ──────────────────────────────────────────────────────
    def activate(self, hwnd_or_name) -> bool:
        """Bring a window to the foreground."""
        if isinstance(hwnd_or_name, str):
            win = self.find_window(hwnd_or_name)
            if not win:
                self._log.warning(f"Window not found: {hwnd_or_name}")
                return False
            hwnd = win.hwnd
        else:
            hwnd = hwnd_or_name

        try:
            # Restore if minimized
            user32.ShowWindow(hwnd, win32con.SW_RESTORE if WIN32_AVAILABLE else 9)
            # Set foreground
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.3)
            self._log.info(f"Activated window: {hwnd}")
            return True
        except Exception as e:
            self._log.error(f"Activate failed: {e}")
            return False

    def get_focused_window(self) -> Optional[WindowInfo]:
        """Return the currently active/focused window."""
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        try:
            title = self._get_title(hwnd)
            pid   = self._get_pid(hwnd)
            exe   = self._get_exe(pid)
            rect  = self._get_rect(hwnd)
            return WindowInfo(
                hwnd=hwnd, title=title, exe_name=exe,
                pid=pid, visible=True, rect=rect,
                width=rect[2] - rect[0], height=rect[3] - rect[1],
            )
        except Exception as e:
            self._log.error(f"get_focused_window error: {e}")
            return None

    def wait_for_window(self, app_name: str, timeout: float = 15.0, interval: float = 0.5) -> Optional[WindowInfo]:
        """Wait until a window with the given name appears."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            win = self.find_window(app_name)
            if win:
                return win
            time.sleep(interval)
        return None

    # ── Window Manipulation ─────────────────────────────────────────────────────
    def minimize(self, hwnd_or_name) -> bool:
        hwnd = self._resolve_hwnd(hwnd_or_name)
        if hwnd:
            user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
            return True
        return False

    def maximize(self, hwnd_or_name) -> bool:
        hwnd = self._resolve_hwnd(hwnd_or_name)
        if hwnd:
            try:
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    time.sleep(0.08)
                user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
                user32.SetForegroundWindow(hwnd)
                time.sleep(0.12)
                return bool(user32.IsZoomed(hwnd))
            except Exception as e:
                self._log.error(f"Maximize failed: {e}")
        return False

    def prepare_for_vision(self, hwnd_or_name=None) -> Optional[WindowInfo]:
        """Focus and maximize the target used for a visual automation step."""
        hwnd = self.resolve_vision_target(hwnd_or_name)
        if not hwnd:
            return None
        self.maximize(hwnd)
        return self.get_focused_window()

    def restore(self, hwnd_or_name) -> bool:
        hwnd = self._resolve_hwnd(hwnd_or_name)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            return True
        return False

    def resize(self, hwnd_or_name, width: int, height: int, x: int = 0, y: int = 0) -> bool:
        hwnd = self._resolve_hwnd(hwnd_or_name)
        if hwnd:
            user32.MoveWindow(hwnd, x, y, width, height, True)
            return True
        return False

    def close(self, hwnd_or_name) -> bool:
        hwnd = self._resolve_hwnd(hwnd_or_name)
        if hwnd:
            user32.PostMessage(hwnd, 0x0010, 0, 0)  # WM_CLOSE
            return True
        return False

    # ── Helpers ─────────────────────────────────────────────────────────────────
    def _resolve_hwnd(self, hwnd_or_name) -> int | None:
        if isinstance(hwnd_or_name, int):
            return hwnd_or_name
        win = self.find_window(hwnd_or_name)
        return win.hwnd if win else None

    def _get_title(self, hwnd: int) -> str:
        length = user32.GetWindowTextLengthW(hwnd) + 1
        buf = ctypes.create_unicode_buffer(length)
        user32.GetWindowTextW(hwnd, buf, length)
        return buf.value.strip()

    def _get_pid(self, hwnd: int) -> int:
        pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def _get_exe(self, pid: int) -> str:
        try:
            if PSUTIL_AVAILABLE:
                return psutil.Process(pid).name()
            if WIN32_AVAILABLE:
                h = win32api.OpenProcess(0x0400 | 0x0010, False, pid)
                return win32process.GetModuleFileNameEx(h, 0).split("\\")[-1]
        except Exception:
            pass
        return ""

    def _get_rect(self, hwnd: int) -> tuple:
        rect = ctypes.wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        return (rect.left, rect.top, rect.right, rect.bottom)

    def list_open_apps(self) -> list[dict]:
        return [w.to_dict() for w in self.get_all_windows()]

    def detect_current_app_plugin(self) -> str:
        """
        Detect which plugin to use based on the focused window.
        Returns plugin name string.
        """
        win = self.get_focused_window()
        if not win:
            return ""
        title = win.title.lower()
        exe   = win.exe_name.lower()

        app_map = {
            "sldworks":   "solidworks",
            "solidworks": "solidworks",
            "acad":       "autocad",
            "autocad":    "autocad",
            "easyeda":    "easyeda",
            "kicad":      "kicad",
            "resolve":    "davinci",
            "davinci":    "davinci",
            "premiere":   "premiere",
            "adobe premiere": "premiere",
            "capcut":     "capcut",
            "vegas":      "vegas",
            "chrome":     "browser",
            "firefox":    "browser",
            "edge":       "browser",
            "code":       "vscode",
            "notepad":    "notepad",
            "excel":      "office",
            "word":       "office",
            "powerpoint": "office",
        }
        for keyword, plugin in app_map.items():
            if keyword in title or keyword in exe:
                return plugin
        return "generic"


# Singleton
window_manager = WindowManager()
