"""
JARVIS v13 - ANSYS Simulation Automation Plugin
================================================
Automates ANSYS Workbench, Mechanical, and Discovery for FEA/CFD simulations:
  - import_geometry / set_units
  - generate_mesh / mesh_refinement
  - add_boundary_condition (inlet_velocity, fixed_support, pressure)
  - solve_simulation / monitor_solver
  - export_results (stress_contours, cfd_flow)
"""
from __future__ import annotations
import time
from typing import Optional
from pathlib import Path

from automation_platform.plugins.base_plugin import BasePlugin, ActionResult, ExecutionMethod
from actions.supreme.cad_3d_engine import cad_3d_engine


class Plugin(BasePlugin):
    name         = "ANSYS"
    exe_keywords = ["ansys", "workbench", "mechanical", "discovery"]
    version      = "1.0.0"
    description  = "ANSYS Workbench & Mechanical FEA/CFD Simulation Automation Plugin"

    def initialize(self) -> bool:
        self._api_connected = False
        return False

    def detect(self) -> bool:
        from automation_platform.automation.window_manager import window_manager
        win = window_manager.find_window("ANSYS") or window_manager.find_window("Workbench")
        return win is not None

    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        params = parameters or {}
        act = action.lower().strip()
        t0 = time.time()

        from automation_platform.automation.ui_automation import uia_engine

        if act in ("import_geometry", "load_cad"):
            path = params.get("path", "")
            ok = uia_engine.invoke_menu("File", "Import", "Geometry...")
            if ok:
                return ActionResult(True, f"Opened geometry import for '{path}' in ANSYS.", ExecutionMethod.UIA, elapsed=time.time()-t0)
            return self._use_keyboard("^i")

        elif act in ("generate_mesh", "mesh"):
            # Select Mesh node in Tree
            cad_3d_engine.select_tree_node("Mesh", app_name="ANSYS")
            time.sleep(0.3)
            return self._use_keyboard("{F5}")  # Generate Mesh hotkey in ANSYS

        elif act in ("add_boundary_condition", "boundary_condition"):
            bc_type = params.get("type", "Fixed Support")
            cad_3d_engine.select_tree_node("Static Structural", app_name="ANSYS")
            time.sleep(0.3)
            ok = uia_engine.click(title=bc_type)
            return ActionResult(True, f"Added boundary condition '{bc_type}' in ANSYS.", ExecutionMethod.UIA, elapsed=time.time()-t0)

        elif act in ("solve", "solve_simulation", "run_solver"):
            cad_3d_engine.select_tree_node("Solution", app_name="ANSYS")
            time.sleep(0.3)
            return self._use_keyboard("{F5}")  # Solve in Mechanical

        elif act in ("export_results", "export_report"):
            ok = uia_engine.invoke_menu("File", "Export", "Image...")
            if ok:
                return ActionResult(True, "Triggered result export in ANSYS.", ExecutionMethod.UIA, elapsed=time.time()-t0)
            return self._use_keyboard("^e")

        elif act in ("orbit", "rotate_3d"):
            dx = int(params.get("dx", 150))
            dy = int(params.get("dy", 100))
            ok = cad_3d_engine.orbit_3d(dx=dx, dy=dy, app_name="ANSYS")
            return ActionResult(ok, "3D Viewport Orbit executed in ANSYS.", ExecutionMethod.KEYBOARD, elapsed=time.time()-t0)

        return self._use_vision_click(f"ANSYS {action} button")
