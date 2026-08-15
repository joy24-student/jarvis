# actions/vision/memory/session_state.py
from __future__ import annotations
import time
from dataclasses import dataclass, field

@dataclass
class SessionState:
    active_window: str = ""
    active_hwnd: int = 0
    mouse_x: int = 0
    mouse_y: int = 0
    hovered_element: str = ""
    selected_tool: str = ""
    active_page: str = ""
    last_updated: float = field(default_factory=time.time)

    def update_window(self, title: str, hwnd: int):
        self.active_window = title
        self.active_hwnd = hwnd
        self.last_updated = time.time()

    def update_mouse(self, x: int, y: int, element: str = ""):
        self.mouse_x = x
        self.mouse_y = y
        self.hovered_element = element
        self.last_updated = time.time()

    def to_dict(self) -> dict:
        return {
            "active_window": self.active_window,
            "active_hwnd": self.active_hwnd,
            "mouse": (self.mouse_x, self.mouse_y),
            "hovered_element": self.hovered_element,
            "selected_tool": self.selected_tool,
            "active_page": self.active_page,
            "last_updated": self.last_updated
        }

session_state = SessionState()
