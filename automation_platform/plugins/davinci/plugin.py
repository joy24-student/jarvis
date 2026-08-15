"""
JARVIS v10 - DaVinci Resolve Plugin
===================================
Automates DaVinci Resolve via DaVinci Resolve Scripting API (Python API), UIA, and Keyboard shortcuts.

Supported Actions:
  - add_to_timeline / split_clip / cut / delete
  - color_grade / apply_lut
  - export_video / render_queue
  - sync_audio
"""
from __future__ import annotations
import time
from pathlib import Path
from automation_platform.plugins.base_plugin import BasePlugin, ActionResult, ExecutionMethod


class Plugin(BasePlugin):
    name         = "DaVinci"
    exe_keywords = ["resolve", "davinci"]
    version      = "1.0.0"
    description  = "DaVinci Resolve video editing plugin (Scripting API + Shortcuts)"

    def __init__(self):
        super().__init__()
        self._resolve = None
        self._project_mgr = None
        self._current_project = None

    def initialize(self) -> bool:
        # Try loading DaVinci Resolve Scripting Module (fusionscript / DaVinciResolveScript)
        try:
            import DaVinciResolveScript as bmd
            self._resolve = bmd.scriptapp("Resolve")
            if self._resolve:
                self._project_mgr = self._resolve.GetProjectManager()
                self._current_project = self._project_mgr.GetCurrentProject()
                self._api_connected = True
                self._log.info("Connected to DaVinci Resolve Scripting API.")
                return True
        except ImportError:
            pass
        except Exception as e:
            self._log.warning(f"DaVinci Scripting API connect failed: {e}")

        self._api_connected = False
        return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("Resolve")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        params = parameters or {}
        act = action.lower().strip()
        t0 = time.time()

        if self._api_connected and self._current_project:
            try:
                if act in ("export_video", "render", "deliver"):
                    return self._api_render(params, t0)
                elif act in ("create_timeline", "new_timeline"):
                    name = params.get("name", "JARVIS Timeline")
                    timeline = self._current_project.CreateEmptyTimeline(name)
                    return ActionResult(bool(timeline), f"Timeline '{name}' created via API.", ExecutionMethod.API, elapsed=time.time()-t0)
            except Exception as e:
                self._log.error(f"DaVinci API failed: {e}")

        # Shortcut Fallbacks for DaVinci Resolve
        shortcuts = {
            "cut":         "ctrl+\\",  # Split clip in Resolve
            "split":       "ctrl+\\",
            "delete":      "backspace",
            "ripple_del":  "shift+backspace",
            "export":      "ctrl+m",    # Go to Deliver page / render
            "new_timeline":"ctrl+n",
            "full_screen": "ctrl+f",
            "save":        "ctrl+s",
        }
        sc = shortcuts.get(act)
        if sc:
            return self._use_keyboard(sc)

        # UIA / Vision fallback
        return self._use_vision_click(f"DaVinci Resolve {action} button")

    def _api_render(self, params: dict, t0: float) -> ActionResult:
        try:
            target_dir = params.get("dir", str(Path.home() / "Videos"))
            preset     = params.get("preset", "H.264 Master")
            self._current_project.SetCurrentRenderFormatAndCodec("mp4", "H264")
            self._current_project.SetRenderSettings({"TargetDir": target_dir, "CustomName": "JARVIS_Export"})
            job_id = self._current_project.AddRenderJob()
            self._current_project.StartRendering(job_id)
            return ActionResult(True, f"Started rendering job {job_id} to {target_dir}", ExecutionMethod.API, elapsed=time.time()-t0)
        except Exception as e:
            return ActionResult(False, f"Render failed: {e}", ExecutionMethod.API, elapsed=time.time()-t0)
