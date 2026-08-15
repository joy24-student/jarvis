"""
JARVIS v13 - Continuous 3D Viewport & Model Tree Engine
=========================================================
Specialized 3D viewport navigation (Orbit, Pan, Zoom, Drag-and-Drop) using
smooth Bezier curve mouse interpolation, and UIA TreeWalker for navigating
complex model trees (SolidWorks FeatureManager, ANSYS Schematic, Simulink).
"""
from __future__ import annotations
import math
import time
from typing import Tuple, Optional, List

try:
    import pyautogui
    pyautogui.FAILSAFE = False
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

from automation_platform.core.logger import log
from automation_platform.automation.window_manager import window_manager
from automation_platform.automation.ui_automation import uia_engine


class CAD3DEngine:
    """
    Continuous 3D CAD & Simulation Interaction Engine.
    Handles 3D orbit, pan, zoom, component drag-and-drop, and tree navigation.
    """

    def __init__(self):
        self._log = log.get("cad_3d_engine")

    # ── Smooth Bezier Curve Mouse Movement (Human-like / Natural CAD orbit) ───────
    def _bezier_curve(self, p0: Tuple[int, int], p1: Tuple[int, int], p2: Tuple[int, int], p3: Tuple[int, int], steps: int = 15) -> List[Tuple[int, int]]:
        """Calculate points along a Cubic Bezier curve for smooth mouse movements."""
        points = []
        for i in range(steps + 1):
            t = i / float(steps)
            u = 1 - t
            tt = t * t
            uu = u * u
            uuu = uu * u
            ttt = tt * t

            x = uuu * p0[0] + 3 * uu * t * p1[0] + 3 * u * tt * p2[0] + ttt * p3[0]
            y = uuu * p0[1] + 3 * uu * t * p1[1] + 3 * u * tt * p2[1] + ttt * p3[1]
            points.append((int(x), int(y)))
        return points

    # ── 3D Viewport Orbit / Pan / Zoom ──────────────────────────────────────────
    def orbit_3d(self, dx: int = 150, dy: int = 100, app_name: str = "") -> bool:
        """
        Orbit/Rotate 3D viewport (MMB drag with smooth Bezier interpolation).
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        if app_name:
            win = window_manager.find_window(app_name)
            if win:
                window_manager.activate(win.hwnd)

        # Center viewport starting position
        start_x, start_y = pyautogui.size()[0] // 2, pyautogui.size()[1] // 2
        end_x, end_y = start_x + dx, start_y + dy

        # Bezier control points for natural smooth curve
        ctrl1 = (start_x + dx // 3, start_y + dy // 4)
        ctrl2 = (start_x + 2 * (dx // 3), start_y + 3 * (dy // 4))

        points = self._bezier_curve((start_x, start_y), ctrl1, ctrl2, (end_x, end_y), steps=12)

        try:
            pyautogui.moveTo(start_x, start_y)
            pyautogui.mouseDown(button="middle")
            for pt in points:
                pyautogui.moveTo(pt[0], pt[1])
                time.sleep(0.01)
            pyautogui.mouseUp(button="middle")
            self._log.info(f"3D Orbit executed ({dx}px, {dy}px)")
            return True
        except Exception as e:
            self._log.error(f"3D Orbit failed: {e}")
            return False

    def pan_3d(self, dx: int = 100, dy: int = 100, app_name: str = "") -> bool:
        """
        Pan 3D viewport (Ctrl + MMB drag).
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        if app_name:
            win = window_manager.find_window(app_name)
            if win:
                window_manager.activate(win.hwnd)

        start_x, start_y = pyautogui.size()[0] // 2, pyautogui.size()[1] // 2
        end_x, end_y = start_x + dx, start_y + dy

        try:
            pyautogui.keyDown("ctrl")
            pyautogui.moveTo(start_x, start_y)
            pyautogui.mouseDown(button="middle")
            pyautogui.moveTo(end_x, end_y, duration=0.2)
            pyautogui.mouseUp(button="middle")
            pyautogui.keyUp("ctrl")
            self._log.info(f"3D Pan executed ({dx}px, {dy}px)")
            return True
        except Exception as e:
            pyautogui.keyUp("ctrl")
            self._log.error(f"3D Pan failed: {e}")
            return False

    def zoom_3d(self, clicks: int = 5, app_name: str = "") -> bool:
        """
        Zoom 3D viewport via mouse wheel scroll.
        Positive = zoom in, Negative = zoom out.
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        if app_name:
            win = window_manager.find_window(app_name)
            if win:
                window_manager.activate(win.hwnd)

        try:
            cx, cy = pyautogui.size()[0] // 2, pyautogui.size()[1] // 2
            pyautogui.scroll(clicks * 100, x=cx, y=cy)
            self._log.info(f"3D Zoom executed ({clicks} clicks)")
            return True
        except Exception as e:
            self._log.error(f"3D Zoom failed: {e}")
            return False

    def drag_and_drop_component(self, start_pos: Tuple[int, int], end_pos: Tuple[int, int]) -> bool:
        """
        Drag a component or block from a palette/tree into the 3D canvas.
        """
        if not PYAUTOGUI_AVAILABLE:
            return False
        try:
            pyautogui.moveTo(start_pos[0], start_pos[1])
            pyautogui.mouseDown(button="left")
            time.sleep(0.1)
            pyautogui.moveTo(end_pos[0], end_pos[1], duration=0.3)
            time.sleep(0.1)
            pyautogui.mouseUp(button="left")
            self._log.info(f"Component drag-and-drop from {start_pos} to {end_pos}")
            return True
        except Exception as e:
            self._log.error(f"Drag and drop failed: {e}")
            return False

    # ── Model Tree Traversal (FeatureManager / ANSYS Tree) ──────────────────────
    def select_tree_node(self, node_name: str, app_name: str = "") -> bool:
        """
        Select a tree node by name (e.g., 'Front Plane', 'Sketch1', 'Mesh', 'Setup').
        """
        if app_name:
            win = window_manager.find_window(app_name)
            if win:
                window_manager.activate(win.hwnd)

        ok = uia_engine.click(title=node_name, control_type="TreeItem")
        if not ok:
            ok = uia_engine.click(title=node_name)

        if ok:
            self._log.info(f"Selected tree node: '{node_name}'")
            return True

        self._log.warning(f"Tree node '{node_name}' not found via UIA.")
        return False


# Singleton
cad_3d_engine = CAD3DEngine()
