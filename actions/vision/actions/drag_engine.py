# actions/vision/actions/drag_engine.py
from __future__ import annotations
import time
import pyautogui
from actions.vision.contracts import ActionResult

class VisualDragEngine:
    def drag_and_drop(self, src_x: int, src_y: int, dst_x: int, dst_y: int, duration: float = 0.4) -> ActionResult:
        """Executes smooth mouse drag and drop operation between source and target pixel coordinates."""
        start_t = time.time()
        try:
            pyautogui.moveTo(src_x, src_y, duration=0.15)
            pyautogui.mouseDown(button="left")
            time.sleep(0.1)
            pyautogui.moveTo(dst_x, dst_y, duration=duration)
            time.sleep(0.1)
            pyautogui.mouseUp(button="left")
            
            dur_ms = (time.time() - start_t) * 1000.0
            return ActionResult(success=True, duration_ms=round(dur_ms, 2))
        except Exception as e:
            pyautogui.mouseUp(button="left") # Release mouse on error
            dur_ms = (time.time() - start_t) * 1000.0
            return ActionResult(success=False, duration_ms=round(dur_ms, 2), error=str(e))

drag_engine = VisualDragEngine()
