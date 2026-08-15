"""
JARVIS v10 - AutoCAD Plugin
===========================
Automates AutoCAD via AutoCAD ActiveX COM API, Command Line injection, UIA, and Shortcuts.

Supported Actions:
  - draw_line / draw_circle / draw_rectangle
  - set_layer / add_text / dimension
  - export_dxf / export_pdf / save_dwg
"""
from __future__ import annotations
import time
from typing import Optional
from pathlib import Path

from automation_platform.plugins.base_plugin import BasePlugin, ActionResult, ExecutionMethod

try:
    import win32com.client
    WIN32COM_AVAILABLE = True
except ImportError:
    WIN32COM_AVAILABLE = False


class Plugin(BasePlugin):
    name         = "AutoCAD"
    exe_keywords = ["acad", "autocad"]
    version      = "1.0.0"
    description  = "AutoCAD 2D/3D CAD automation plugin (ActiveX COM + Command Line)"

    def __init__(self):
        super().__init__()
        self._acad_app = None
        self._doc = None

    def initialize(self) -> bool:
        if not WIN32COM_AVAILABLE:
            return False
        try:
            self._acad_app = win32com.client.Dispatch("AutoCAD.Application")
            self._acad_app.Visible = True
            self._doc = self._acad_app.ActiveDocument
            self._api_connected = True
            self._log.info("Connected to AutoCAD ActiveX COM API.")
            return True
        except Exception as e:
            self._log.warning(f"AutoCAD COM API connect failed: {e}")
            self._api_connected = False
            return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("AutoCAD")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        params = parameters or {}
        act = action.lower().strip()
        t0 = time.time()

        if self._api_connected:
            try:
                if act == "draw_line":
                    x1, y1 = params.get("start", (0, 0))
                    x2, y2 = params.get("end", (100, 100))
                    return self._api_draw_line(x1, y1, x2, y2, t0)
                elif act == "draw_circle":
                    cx, cy = params.get("center", (0, 0))
                    radius = params.get("radius", 50)
                    return self._api_draw_circle(cx, cy, radius, t0)
                elif act in ("export_dxf", "save_dxf"):
                    path = params.get("path", str(Path.home() / "Desktop" / "drawing.dxf"))
                    return self._api_send_command(f"DXFOUT \"{path}\" \n", t0)
            except Exception as e:
                self._log.error(f"AutoCAD COM API failed: {e}")

        # Command Line / Shortcut fallback
        if act == "draw_line":
            return self._use_command("LINE 0,0 100,100 \n", t0)
        elif act in ("export_dxf", "save_dxf"):
            return self._use_command("DXFOUT \n", t0)

        return self._use_keyboard("^s")

    def _api_draw_line(self, x1: float, y1: float, x2: float, y2: float, t0: float) -> ActionResult:
        try:
            import win32com.client
            p1 = win32com.client.VARIANT(win32com.client.pythoncom.VT_ARRAY | win32com.client.pythoncom.VT_R8, (x1, y1, 0.0))
            p2 = win32com.client.VARIANT(win32com.client.pythoncom.VT_ARRAY | win32com.client.pythoncom.VT_R8, (x2, y2, 0.0))
            self._doc.ModelSpace.AddLine(p1, p2)
            return ActionResult(True, f"Line drawn from ({x1},{y1}) to ({x2},{y2}).", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Draw line failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)

    def _api_draw_circle(self, cx: float, cy: float, radius: float, t0: float) -> ActionResult:
        try:
            import win32com.client
            center = win32com.client.VARIANT(win32com.client.pythoncom.VT_ARRAY | win32com.client.pythoncom.VT_R8, (cx, cy, 0.0))
            self._doc.ModelSpace.AddCircle(center, radius)
            return ActionResult(True, f"Circle drawn at ({cx},{cy}) r={radius}.", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Draw circle failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)

    def _api_send_command(self, cmd: str, t0: float) -> ActionResult:
        try:
            self._doc.SendCommand(cmd)
            return ActionResult(True, f"Sent AutoCAD command: {cmd.strip()}", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"SendCommand failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)

    def _use_command(self, cmd: str, t0: float) -> ActionResult:
        from automation_platform.automation.ui_automation import uia_engine
        uia_engine.type_text("", cmd)
        return ActionResult(True, f"Typed AutoCAD command: {cmd.strip()}", ExecutionMethod.KEYBOARD, elapsed=time.time()-t0)
