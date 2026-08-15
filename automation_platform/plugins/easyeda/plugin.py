"""
JARVIS v10 - EasyEDA PCB & Electronics Plugin
=============================================
Automates EasyEDA schematic & PCB design via Web REST API, UIA, and Keyboard shortcuts.

Supported Actions:
  - open_project / create_schematic
  - run_drc / export_gerber / export_pdf
  - add_component
"""
from __future__ import annotations
import time
from pathlib import Path
from automation_platform.plugins.base_plugin import BasePlugin, ActionResult, ExecutionMethod


class Plugin(BasePlugin):
    name         = "EasyEDA"
    exe_keywords = ["easyeda", "lceda"]
    version      = "1.0.0"
    description  = "EasyEDA PCB & Schematic CAD automation plugin (UIA + Keyboard + Web API)"

    def initialize(self) -> bool:
        self._api_connected = False
        return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("EasyEDA")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        act = action.lower().strip()
        t0 = time.time()

        from automation_platform.automation.ui_automation import uia_engine

        if act in ("export_gerber", "gerber"):
            ok = uia_engine.invoke_menu("Fabrication", "Generate PCB Fabrication File (Gerber)")
            if ok:
                return ActionResult(True, "Opened Gerber Export in EasyEDA.", ExecutionMethod.UIA, elapsed=time.time()-t0)
            return self._use_keyboard("^shift+g")

        elif act in ("run_drc", "drc"):
            ok = uia_engine.invoke_menu("Design", "Design Rule Check")
            if ok:
                return ActionResult(True, "Triggered DRC in EasyEDA.", ExecutionMethod.UIA, elapsed=time.time()-t0)

        elif act in ("export_pdf", "pdf"):
            ok = uia_engine.invoke_menu("File", "Export", "PDF...")
            if ok:
                return ActionResult(True, "Triggered PDF export in EasyEDA.", ExecutionMethod.UIA, elapsed=time.time()-t0)

        elif act in ("save", "save_project"):
            return self._use_keyboard("^s")

        return self._use_vision_click(f"EasyEDA {action} button")
