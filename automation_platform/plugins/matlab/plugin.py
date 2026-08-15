"""
JARVIS v10 - MATLAB & Simulink Automation Plugin
=================================================
Automates MATLAB desktop & Simulink block diagram modeling:
  - run_script / execute_command
  - run_simulink_simulation / open_simulink_model
  - export_plot / save_figure
"""
from __future__ import annotations
import time
from typing import Optional
from pathlib import Path

from automation_platform.plugins.base_plugin import BasePlugin, ActionResult, ExecutionMethod

try:
    import matlab.engine
    MATLAB_ENGINE_AVAILABLE = True
except ImportError:
    MATLAB_ENGINE_AVAILABLE = False


class Plugin(BasePlugin):
    name         = "MATLAB"
    exe_keywords = ["matlab", "simulink"]
    version      = "1.0.0"
    description  = "MATLAB & Simulink simulation & data visualization plugin (Engine API + Shortcuts)"

    def __init__(self):
        super().__init__()
        self._matlab_eng = None

    def initialize(self) -> bool:
        if not MATLAB_ENGINE_AVAILABLE:
            return False
        try:
            sessions = matlab.engine.find_matlab()
            if sessions:
                self._matlab_eng = matlab.engine.connect_matlab(sessions[0])
            else:
                self._matlab_eng = matlab.engine.start_matlab()
            self._api_connected = True
            self._log.info("Connected to MATLAB Engine API.")
            return True
        except Exception as e:
            self._log.warning(f"MATLAB Engine connect warning: {e}")
            self._api_connected = False
            return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("MATLAB") or window_manager.find_window("Simulink")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        params = parameters or {}
        act = action.lower().strip()
        t0 = time.time()

        if self._api_connected and self._matlab_eng:
            try:
                if act in ("run_script", "execute_command"):
                    cmd = params.get("command", "")
                    out = self._matlab_eng.eval(cmd, nargout=0)
                    return ActionResult(True, f"Executed MATLAB command: '{cmd}'", ExecutionMethod.API, elapsed=time.time()-t0)
                elif act in ("run_simulink", "simulate_model"):
                    model_name = params.get("model", "")
                    self._matlab_eng.eval(f"sim('{model_name}')", nargout=0)
                    return ActionResult(True, f"Simulink model '{model_name}' simulation complete.", ExecutionMethod.API, elapsed=time.time()-t0)
            except Exception as e:
                self._log.error(f"MATLAB Engine call failed: {e}")

        # Shortcuts fallback
        from automation_platform.automation.ui_automation import uia_engine
        if act in ("run_script", "execute_command"):
            cmd = params.get("command", "")
            uia_engine.type_text("", f"{cmd}\n")
            return ActionResult(True, f"Typed command into MATLAB Command Window: '{cmd}'", ExecutionMethod.KEYBOARD, elapsed=time.time()-t0)

        elif act in ("run_simulink", "simulate_model"):
            return self._use_keyboard("^t")  # Start simulation in Simulink

        elif act in ("export_plot", "save_figure"):
            return self._use_keyboard("^s")

        return self._use_vision_click(f"MATLAB {action} button")
