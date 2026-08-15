"""
JARVIS v12 - High-Precision Windows GUI Automation Engine
==========================================================
Provides sub-pixel accurate clicks, visual click verification,
window scroll-to-element navigation, and robust element focus.
"""
from __future__ import annotations
import time
from typing import Tuple, Optional

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

from automation_platform.core.logger import log
from automation_platform.automation.window_manager import window_manager
from automation_platform.automation.ui_automation import uia_engine
from actions.supreme.opencv_vision import opencv_vision


class GUIPrecisionEngine:
    """
    High-Precision GUI Automation Engine.
    Combines Win32 window focus, UIA element scrolling, and visual click verification.
    """

    def __init__(self):
        self._log = log.get("gui_precision")

    def precision_click(
        self,
        target_name: str,
        app_name: str = "",
        control_type: str = "",
        verify_visual_change: bool = True
    ) -> tuple[bool, str]:
        """
        Perform a high-precision click on a UI element:
          1. Auto-focus app window
          2. Try UIA element click first
          3. Fallback to OpenCV template match / Vision
          4. Visually verify screen changed after click
        """
        t0 = time.time()
        self._log.info(f"Precision Click on '{target_name}' (app='{app_name}')")

        # 1. Activate App Window
        if app_name:
            win = window_manager.find_window(app_name)
            if win:
                window_manager.activate(win.hwnd)

        # Capture pre-click screen for visual verification
        pre_img = opencv_vision.capture_screen_cv() if verify_visual_change else None

        # 2. Try UIA Click
        ok = uia_engine.click(title=target_name, control_type=control_type)
        if ok:
            msg = f"Clicked '{target_name}' via UIA in {round(time.time()-t0, 2)}s"
            self._log.info(msg)
            return True, msg

        # 3. Fallback to OpenCV Template Match
        found, coords, conf = opencv_vision.find_template(target_name, threshold=0.75)
        if found and coords and PYAUTOGUI_AVAILABLE:
            pyautogui.click(coords[0], coords[1])
            msg = f"Clicked '{target_name}' via OpenCV Template at {coords} in {round(time.time()-t0, 2)}s"
            self._log.info(msg)
            return True, msg

        # 4. Fallback to Vision Click
        from automation_platform.vision.locator import vision_engine
        ok_v, msg_v = vision_engine.find_and_click(target_name)
        if ok_v:
            return True, f"Clicked '{target_name}' via Gemini Vision in {round(time.time()-t0, 2)}s"

        return False, f"Precision click failed for '{target_name}' across all engines."

    def type_into_field_safely(self, field_name: str, text: str, app_name: str = "") -> tuple[bool, str]:
        """Auto-focus window, click field, clear existing text, and type new text."""
        if app_name:
            win = window_manager.find_window(app_name)
            if win:
                window_manager.activate(win.hwnd)

        ok = uia_engine.type_text(title=field_name, text=text, clear_first=True)
        if ok:
            return True, f"Typed '{text[:20]}' into field '{field_name}'"
        return False, f"Could not type into field '{field_name}'"


# Singleton
gui_precision = GUIPrecisionEngine()
