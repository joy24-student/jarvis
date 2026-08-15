# actions/vision/actions/action_engine.py
from __future__ import annotations
import math
import random
import time
import pyautogui

from actions.vision.contracts import ActionRequest, ActionResult

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.02

class ActionEngine:
    def _generate_bezier_curve(self, start_x: int, start_y: int, end_x: int, end_y: int, steps: int = 15) -> list[tuple[int, int]]:
        """Generates smooth human-like Bezier curve mouse trajectory points."""
        ctrl1_x = start_x + (end_x - start_x) * 0.25 + random.randint(-40, 40)
        ctrl1_y = start_y + (end_y - start_y) * 0.25 + random.randint(-40, 40)
        ctrl2_x = start_x + (end_x - start_x) * 0.75 + random.randint(-40, 40)
        ctrl2_y = start_y + (end_y - start_y) * 0.75 + random.randint(-40, 40)

        points = []
        for i in range(steps + 1):
            t = i / steps
            x = (1-t)**3 * start_x + 3*(1-t)**2*t * ctrl1_x + 3*(1-t)*t**2 * ctrl2_x + t**3 * end_x
            y = (1-t)**3 * start_y + 3*(1-t)**2*t * ctrl1_y + 3*(1-t)*t**2 * ctrl2_y + t**3 * end_y
            points.append((int(x), int(y)))
        return points

    def execute_action(self, req: ActionRequest, target_x: int, target_y: int) -> ActionResult:
        """
        Executes action request using target profile:
        - instant (~50ms)
        - fast (~150ms)
        - human (~350ms Bezier)
        """
        start_t = time.time()
        curr_x, curr_y = pyautogui.position()

        try:
            if req.profile == "human":
                # Smooth Bezier trajectory
                points = self._generate_bezier_curve(curr_x, curr_y, target_x, target_y, steps=12)
                for px, py in points:
                    pyautogui.moveTo(px, py)
                    time.sleep(0.01)
            elif req.profile == "fast":
                pyautogui.moveTo(target_x, target_y, duration=0.12)
            else: # instant
                pyautogui.moveTo(target_x, target_y)

            # Perform requested action
            if req.action == "click":
                pyautogui.click(target_x, target_y)
            elif req.action == "double_click":
                pyautogui.doubleClick(target_x, target_y)
            elif req.action == "right_click":
                pyautogui.rightClick(target_x, target_y)
            elif req.action == "hover":
                pass # Already moved
            elif req.action == "type":
                text = req.params.get("text", "")
                pyautogui.click(target_x, target_y)
                time.sleep(0.1)
                pyautogui.typewrite(text, interval=0.03)

            dur_ms = (time.time() - start_t) * 1000.0
            return ActionResult(success=True, duration_ms=round(dur_ms, 2), attempts=1)
        except Exception as e:
            dur_ms = (time.time() - start_t) * 1000.0
            return ActionResult(success=False, duration_ms=round(dur_ms, 2), error=str(e))

action_engine = ActionEngine()
