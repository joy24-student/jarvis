"""
JARVIS v10 - Keyboard & Mouse Automation Engine
===============================================
Executes hotkeys, shortcuts, string typing, clicking, dragging, and scrolling.
Uses pyautogui with safe fallbacks and explicit error handling.
"""
from __future__ import annotations
import time
from typing import Optional, Tuple

try:
    import pyautogui
    pyautogui.FAILSAFE = False
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

from automation_platform.core.logger import log


class KeyboardEngine:
    """
    Keyboard Automation Engine.
    Executes hotkeys, key combinations, and text typing.
    """

    def __init__(self):
        self._log = log.get("keyboard")

    def hotkey(self, *keys: str) -> bool:
        """
        Execute key combination.
        Supports single strings like "^s" or "ctrl+s" or separate args like ("ctrl", "s").
        """
        if not PYAUTOGUI_AVAILABLE:
            self._log.error("pyautogui unavailable for hotkey.")
            return False

        # Format key strings
        parsed_keys = []
        for k in keys:
            if isinstance(k, str):
                if "+" in k:
                    parsed_keys.extend([x.strip().lower() for x in k.split("+")])
                elif k.startswith("^"):
                    parsed_keys.extend(["ctrl", k[1:].lower()])
                else:
                    parsed_keys.append(k.lower())

        # Clean key names for pyautogui
        clean_map = {
            "ctrl": "ctrl", "control": "ctrl",
            "shift": "shift",
            "alt": "alt",
            "win": "win", "windows": "win",
            "enter": "enter", "return": "enter",
            "delete": "delete", "del": "delete",
            "backspace": "backspace",
            "esc": "escape", "escape": "escape",
            "tab": "tab", "space": "space",
        }
        final_keys = [clean_map.get(k, k) for k in parsed_keys]

        try:
            pyautogui.hotkey(*final_keys)
            self._log.info(f"Hotkey executed: {' + '.join(final_keys)}")
            return True
        except Exception as e:
            self._log.error(f"Hotkey failed ({keys}): {e}")
            return False

    def write(self, text: str, interval: float = 0.02) -> bool:
        """Type text string."""
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            pyautogui.write(text, interval=interval)
            self._log.info(f"Typed text: '{text[:30]}'")
            return True
        except Exception as e:
            self._log.error(f"Type text failed: {e}")
            return False

    def press(self, key: str) -> bool:
        """Press a single key."""
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            pyautogui.press(key)
            return True
        except Exception as e:
            self._log.error(f"Press key failed ({key}): {e}")
            return False


class MouseEngine:
    """
    Mouse Automation Engine.
    Executes clicks, double clicks, right clicks, scroll, and drag.
    """

    def __init__(self):
        self._log = log.get("mouse")

    def click(self, x: int | None = None, y: int | None = None, button: str = "left") -> bool:
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            if x is not None and y is not None:
                pyautogui.click(x, y, button=button)
            else:
                pyautogui.click(button=button)
            return True
        except Exception as e:
            self._log.error(f"Mouse click failed: {e}")
            return False

    def double_click(self, x: int | None = None, y: int | None = None) -> bool:
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            if x is not None and y is not None:
                pyautogui.doubleClick(x, y)
            else:
                pyautogui.doubleClick()
            return True
        except Exception as e:
            self._log.error(f"Mouse double click failed: {e}")
            return False

    def scroll(self, clicks: int = 5, x: int | None = None, y: int | None = None) -> bool:
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            if x is not None and y is not None:
                pyautogui.scroll(clicks, x=x, y=y)
            else:
                pyautogui.scroll(clicks)
            return True
        except Exception as e:
            self._log.error(f"Mouse scroll failed: {e}")
            return False


# Singletons
keyboard_engine = KeyboardEngine()
mouse_engine = MouseEngine()
