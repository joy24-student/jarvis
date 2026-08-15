"""
JARVIS v10 - Microsoft UIA (UI Automation) Engine
===================================================
Wraps Microsoft UI Automation via pywinauto to:
- Enumerate all UI elements in any app
- Click buttons, menu items, tabs, checkboxes
- Read text from labels, edit boxes, lists
- Fill forms, invoke commands
- Detect dialogs and popups automatically

Method priority: UIA first, falls back to pyautogui coordinates.
"""
from __future__ import annotations
import time
from typing import Any, Optional

try:
    from pywinauto import Application, Desktop
    from pywinauto.controls.uiawrapper import UIAWrapper
    from pywinauto.findwindows import ElementNotFoundError
    PYWINAUTO_AVAILABLE = True
except ImportError:
    PYWINAUTO_AVAILABLE = False

from automation_platform.core.logger import log


class UIAEngine:
    """
    Microsoft UI Automation engine using pywinauto.
    Finds and interacts with any UI element by name, type, or auto-id.
    """

    def __init__(self):
        self._log = log.get("uia")
        if not PYWINAUTO_AVAILABLE:
            self._log.warning("pywinauto not installed. UIA will be unavailable. pip install pywinauto")
        self._app_cache: dict[int, Any] = {}  # hwnd -> pywinauto app

    def _get_app(self, hwnd: int | None = None) -> Optional[Any]:
        """Connect to app by hwnd, or use the focused window."""
        if not PYWINAUTO_AVAILABLE:
            return None
        try:
            if hwnd:
                if hwnd not in self._app_cache:
                    self._app_cache[hwnd] = Application(backend="uia").connect(handle=hwnd)
                return self._app_cache[hwnd]
            else:
                # Connect to the focused window
                from automation_platform.automation.window_manager import window_manager
                win = window_manager.get_focused_window()
                if win and win.hwnd:
                    return self._get_app(win.hwnd)
            return None
        except Exception as e:
            self._log.error(f"UIA connect failed: {e}")
            return None

    def _get_window(self, hwnd: int | None = None) -> Optional[Any]:
        app = self._get_app(hwnd)
        if not app:
            return None
        try:
            return app.top_window()
        except Exception as e:
            self._log.error(f"UIA top_window error: {e}")
            return None

    # ── Element Finding ──────────────────────────────────────────────────────────
    def find_element(
        self,
        title: str = "",
        control_type: str = "",
        auto_id: str = "",
        hwnd: int | None = None,
        timeout: float = 5.0,
    ) -> Optional[Any]:
        """Find a UI element by title, control type, or AutomationId."""
        win = self._get_window(hwnd)
        if not win:
            return None
        criteria = {}
        if title:        criteria["title"] = title
        if control_type: criteria["control_type"] = control_type
        if auto_id:      criteria["auto_id"] = auto_id
        try:
            el = win.child_window(**criteria).wait("visible", timeout=timeout)
            return el
        except Exception as e:
            self._log.debug(f"find_element(title={title!r}): {e}")
            return None

    def find_all_elements(self, control_type: str = "", hwnd: int | None = None) -> list:
        """Return all child elements matching a control type."""
        win = self._get_window(hwnd)
        if not win:
            return []
        try:
            if control_type:
                return win.descendants(control_type=control_type)
            return win.descendants()
        except Exception as e:
            self._log.debug(f"find_all_elements error: {e}")
            return []

    def get_element_tree(self, hwnd: int | None = None, depth: int = 3) -> list[dict]:
        """Return the UI element tree as a list of dicts (for profiling)."""
        win = self._get_window(hwnd)
        if not win:
            return []
        results = []
        try:
            def _traverse(el, d):
                if d <= 0:
                    return
                try:
                    info = {
                        "title":        el.window_text(),
                        "control_type": el.element_info.control_type,
                        "auto_id":      el.element_info.automation_id,
                        "class_name":   el.element_info.class_name,
                        "rect":         str(el.rectangle()),
                        "enabled":      el.is_enabled(),
                    }
                    results.append(info)
                    for child in el.children():
                        _traverse(child, d - 1)
                except Exception:
                    pass
            _traverse(win, depth)
        except Exception as e:
            self._log.debug(f"get_element_tree error: {e}")
        return results

    # ── Interaction ──────────────────────────────────────────────────────────────
    def click(self, title: str = "", control_type: str = "", auto_id: str = "", hwnd: int | None = None) -> bool:
        """Click a UI element by title or type."""
        el = self.find_element(title=title, control_type=control_type, auto_id=auto_id, hwnd=hwnd)
        if el is None:
            self._log.warning(f"click: element not found (title={title!r})")
            return False
        try:
            el.click_input()
            self._log.info(f"Clicked: '{title or control_type}'")
            return True
        except Exception as e:
            self._log.error(f"click error: {e}")
            return False

    def double_click(self, title: str = "", hwnd: int | None = None) -> bool:
        el = self.find_element(title=title, hwnd=hwnd)
        if el:
            try:
                el.double_click_input()
                return True
            except Exception as e:
                self._log.error(f"double_click error: {e}")
        return False

    def type_text(self, title: str, text: str, hwnd: int | None = None, clear_first: bool = True) -> bool:
        """Type text into a text field found by title."""
        el = self.find_element(title=title, hwnd=hwnd)
        if el is None:
            el = self.find_element(control_type="Edit", hwnd=hwnd)
        if el is None:
            self._log.warning(f"type_text: field not found (title={title!r})")
            return False
        try:
            el.click_input()
            if clear_first:
                el.type_keys("^a{DELETE}")
            el.type_keys(text, with_spaces=True)
            self._log.info(f"Typed '{text[:30]}' into '{title}'")
            return True
        except Exception as e:
            self._log.error(f"type_text error: {e}")
            return False

    def invoke_menu(self, *menu_path: str, hwnd: int | None = None) -> bool:
        """
        Navigate and invoke a menu item.
        Example: invoke_menu("File", "Export", "As PDF")
        """
        win = self._get_window(hwnd)
        if not win:
            return False
        try:
            win.menu_select("->".join(menu_path))
            self._log.info(f"Menu: {' -> '.join(menu_path)}")
            time.sleep(0.3)
            return True
        except Exception as e:
            self._log.error(f"invoke_menu error: {e}")
            return False

    def get_text(self, title: str = "", control_type: str = "Edit", hwnd: int | None = None) -> str:
        """Read text content from a UI element."""
        el = self.find_element(title=title, control_type=control_type, hwnd=hwnd)
        if el:
            try:
                return el.window_text() or el.get_value() or ""
            except Exception:
                pass
        return ""

    def check_checkbox(self, title: str, check: bool = True, hwnd: int | None = None) -> bool:
        el = self.find_element(title=title, control_type="CheckBox", hwnd=hwnd)
        if el:
            try:
                current = el.get_toggle_state()
                if (check and current == 0) or (not check and current == 1):
                    el.click_input()
                return True
            except Exception as e:
                self._log.error(f"check_checkbox error: {e}")
        return False

    def select_combo(self, title: str, value: str, hwnd: int | None = None) -> bool:
        """Select a value from a ComboBox dropdown."""
        el = self.find_element(title=title, control_type="ComboBox", hwnd=hwnd)
        if el:
            try:
                el.select(value)
                return True
            except Exception as e:
                self._log.error(f"select_combo error: {e}")
        return False

    def wait_for_dialog(self, title: str, timeout: float = 10.0, hwnd: int | None = None) -> Optional[Any]:
        """Wait for a dialog with the given title to appear."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            win = self._get_window(hwnd)
            if win:
                try:
                    dlg = win.child_window(title=title, control_type="Window")
                    if dlg.exists():
                        return dlg
                except Exception:
                    pass
            time.sleep(0.5)
        return None

    def dismiss_dialog(self, button_title: str = "OK", hwnd: int | None = None) -> bool:
        """Dismiss a dialog by clicking its OK/Cancel/Yes button."""
        return self.click(title=button_title, control_type="Button", hwnd=hwnd)

    def get_all_buttons(self, hwnd: int | None = None) -> list[str]:
        """Return titles of all buttons in the current window."""
        els = self.find_all_elements(control_type="Button", hwnd=hwnd)
        return [el.window_text() for el in els if el.window_text()]

    def get_all_menus(self, hwnd: int | None = None) -> list[str]:
        """Return all top-level menu items."""
        win = self._get_window(hwnd)
        if not win:
            return []
        try:
            menu = win.menu()
            if menu:
                return [item.text() for item in menu.items()]
        except Exception:
            pass
        return []

    def find_all_browser_links(self, hwnd: int | None = None) -> list:
        """Find all hyperlink elements in active window, sorted top-to-bottom.
        
        Note: UIA descendants walking on modern Chromium browser windows causes uncatchable
        native C Access Violation crashes (0xC0000005) in UIAutomationCore.dll.
        Fallback to ScreenVisionOCR (Gemini Vision / Tesseract) for visual link detection.
        """
        self._log.debug("find_all_browser_links: UIA tree walk bypassed for safety; using visual OCR/Vision fallback.")
        return []

    def is_available(self) -> bool:
        return PYWINAUTO_AVAILABLE


# Singleton
uia_engine = UIAEngine()
