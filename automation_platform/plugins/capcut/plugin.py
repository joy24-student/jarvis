"""
JARVIS v10 - CapCut Desktop Plugin
===================================
Automates CapCut Desktop via Windows UIA, Keyboard shortcuts, and Vision fallback.

Supported Actions:
  - import_media / add_text / auto_captions
  - cut / split / delete
  - export_video
"""
from __future__ import annotations
import time
from automation_platform.plugins.base_plugin import BasePlugin, ActionResult, ExecutionMethod


class Plugin(BasePlugin):
    name         = "CapCut"
    exe_keywords = ["capcut"]
    version      = "1.0.0"
    description  = "CapCut Desktop video editor automation plugin (UIA + Shortcuts + Vision)"

    def initialize(self) -> bool:
        # CapCut does not have a public API — UIA & Keyboard are primary
        self._api_connected = False
        return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("CapCut")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        act = action.lower().strip()
        t0 = time.time()

        from automation_platform.automation.ui_automation import uia_engine

        # Try UIA first
        if act in ("export", "export_video"):
            ok = uia_engine.click(title="Export")
            if ok:
                return ActionResult(True, "Clicked Export in CapCut via UIA.", ExecutionMethod.UIA, elapsed=time.time()-t0)
            return self._use_keyboard("^e")  # Ctrl+E export in CapCut

        elif act in ("import", "import_media"):
            ok = uia_engine.click(title="Import")
            if ok:
                return ActionResult(True, "Clicked Import in CapCut.", ExecutionMethod.UIA, elapsed=time.time()-t0)
            return self._use_keyboard("^i")

        elif act in ("auto_captions", "subtitles"):
            ok = uia_engine.click(title="Text")
            time.sleep(0.5)
            ok2 = uia_engine.click(title="Auto captions")
            if ok2:
                return ActionResult(True, "Triggered Auto Captions in CapCut.", ExecutionMethod.UIA, elapsed=time.time()-t0)

        elif act in ("split", "cut"):
            return self._use_keyboard("^b")  # Ctrl+B split clip in CapCut

        elif act == "delete":
            return self._use_keyboard("{DELETE}")

        # Vision Fallback
        return self._use_vision_click(f"CapCut {action} button")
