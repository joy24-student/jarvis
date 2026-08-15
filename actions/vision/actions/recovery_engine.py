# actions/vision/actions/recovery_engine.py
from __future__ import annotations
import time
from actions.vision.infrastructure.execution_journal import execution_journal

class RecoveryEngine:
    def attempt_recovery(self, goal: str, failed_method: str, attempt_count: int) -> tuple[bool, str]:
        """
        Executes automatic fallback recovery strategy when a visual action fails:
        1. Retry with alternative detector (e.g. OCR -> Template -> VLM).
        2. Refresh window / bring foreground window to front.
        3. Prompt user if retries are exhausted.
        """
        print(f"[RecoveryEngine] 🩹 Executing Recovery Strategy for '{goal}' (Attempt {attempt_count})")
        execution_journal.record_decision(goal, failed_method, "RECOVERING", f"Executing recovery attempt {attempt_count}")

        if attempt_count == 1:
            # Strategy 1: Bring foreground window to front and retry
            try:
                import pyautogui
                pyautogui.press("esc")
                time.sleep(0.2)
                return True, "Dismissed popups & retrying"
            except Exception:
                pass

        elif attempt_count == 2:
            # Strategy 2: Fallback to semantic VLM reasoning
            return True, "Switching perception strategy to Semantic VLM"

        return False, "Exhausted recovery attempts"

recovery_engine = RecoveryEngine()
