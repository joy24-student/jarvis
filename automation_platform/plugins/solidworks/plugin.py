"""
JARVIS v10 - SolidWorks Plugin
================================
Automates SolidWorks via SolidWorks COM API (ActiveX), Windows UIA, and Keyboard shortcuts.

Supported Actions:
  - launch / attach
  - create_part / create_assembly / create_drawing
  - extrude / revolve / fillet / chamfer
  - export (STL, STEP, DXF, PDF, IGES)
  - rebuild / save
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
    name         = "SolidWorks"
    exe_keywords = ["sldworks", "solidworks"]
    version      = "1.0.0"
    description  = "SolidWorks CAD automation plugin (COM API + UIA)"

    def __init__(self):
        super().__init__()
        self._sw_app = None
        self._model_doc = None

    def initialize(self) -> bool:
        if not WIN32COM_AVAILABLE:
            self._log.warning("win32com is not available for SolidWorks API.")
            return False

        try:
            # Connect to running SolidWorks or start new instance
            self._sw_app = win32com.client.Dispatch("SldWorks.Application")
            self._sw_app.Visible = True
            self._api_connected = True
            self._log.info("Successfully connected to SolidWorks COM API.")
            return True
        except Exception as e:
            self._log.warning(f"Could not connect to SolidWorks COM API: {e}")
            self._api_connected = False
            return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("SolidWorks")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        params = parameters or {}
        act = action.lower().strip()
        t0 = time.time()

        self._log.info(f"Executing SolidWorks action: '{act}' with method priority {self.best_method().value}")

        # ── API Execution Route ────────────────────────────────────────────────
        if self._api_connected:
            try:
                if act in ("create_part", "new_part"):
                    return self._api_create_part(t0)
                elif act in ("extrude", "boss_extrude"):
                    depth = float(params.get("depth", 0.01))  # default 10mm (0.01m)
                    return self._api_extrude(depth, t0)
                elif act in ("export", "save_as"):
                    fmt = params.get("format", "stl").lower()
                    filepath = params.get("path", "")
                    return self._api_export(fmt, filepath, t0)
                elif act == "rebuild":
                    return self._api_rebuild(t0)
            except Exception as e:
                self._log.error(f"SolidWorks COM API execution failed: {e}. Falling back to UIA/Keyboard.")

        # ── UIA / Keyboard Fallback Route ──────────────────────────────────────
        if act in ("export", "save_as"):
            return self._use_keyboard("^s")  # Ctrl+S save shortcut
        elif act == "rebuild":
            return self._use_keyboard("^b")  # Ctrl+B rebuild in SolidWorks
        elif act in ("create_part", "new_part"):
            return self._use_keyboard("^n")  # Ctrl+N new document

        # Vision Fallback
        return self._use_vision_click(f"SolidWorks {action} button")

    # ── COM API Implementations ───────────────────────────────────────────────
    def _api_create_part(self, t0: float) -> ActionResult:
        try:
            # 1 = swDocPART
            self._model_doc = self._sw_app.NewDocument(
                self._sw_app.GetUserPreferenceStringValue(7), 1, 0, 0
            )
            return ActionResult(True, "New SolidWorks part created via COM API.", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Failed to create part via API: {e}", ExecutionMethod.API, elapsed=time.time()-t0)

    def _api_extrude(self, depth_m: float, t0: float) -> ActionResult:
        try:
            model = self._sw_app.ActiveDoc
            if not model:
                return ActionResult(False, "No active document in SolidWorks.", ExecutionMethod.API, elapsed=time.time()-t0)
            # FeatureExtrude2 command
            model.FeatureManager.FeatureExtrude2(
                True, False, False, 0, 0, depth_m, 0, False, False, False, False, 0, 0, False, False, False, False, True, True, True, 0, 0, False
            )
            return ActionResult(True, f"Extruded feature ({depth_m*1000}mm) via COM API.", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Extrude failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)

    def _api_export(self, fmt: str, filepath: str, t0: float) -> ActionResult:
        try:
            model = self._sw_app.ActiveDoc
            if not model:
                return ActionResult(False, "No active document to export.", ExecutionMethod.API, elapsed=time.time()-t0)

            if not filepath:
                doc_path = model.GetPathName()
                if doc_path:
                    filepath = str(Path(doc_path).with_suffix(f".{fmt}"))
                else:
                    filepath = str(Path.home() / "Desktop" / f"exported_part.{fmt}")

            # SaveAs3
            errors = 0
            warnings = 0
            ok = model.Extension.SaveAs(filepath, 0, 1, None, errors, warnings)
            return ActionResult(ok, f"Exported part to {filepath}", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Export failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)

    def _api_rebuild(self, t0: float) -> ActionResult:
        try:
            model = self._sw_app.ActiveDoc
            if model:
                model.EditRebuild3()
                return ActionResult(True, "SolidWorks model rebuilt.", ExecutionMethod.API, elapsed=time.time()-t0)
            return ActionResult(False, "No active model to rebuild.", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Rebuild failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)
