try:
    import pyautogui
    pyautogui.FAILSAFE = False
except ImportError:
    pyautogui = None
from actions.remote_desktop.emergency_stop import emergency_stop

class InputInjector:
    def inject_mouse(
        self,
        action: str,
        norm_x: float,
        norm_y: float,
        screen_w: int = 0,
        screen_h: int = 0,
        scroll_amount: int = 0
    ) -> bool:
        if emergency_stop.is_stopped():
            print("[Input Injector] Action blocked by Emergency Stop.")
            return False

        try:
            real_w, real_h = pyautogui.size()
        except Exception:
            real_w, real_h = 1920, 1080

        w = screen_w if (screen_w and screen_w > 0) else real_w
        h = screen_h if (screen_h and screen_h > 0) else real_h

        # Clamp normalized coordinates 0.0 .. 1.0
        nx = max(0.0, min(1.0, float(norm_x)))
        ny = max(0.0, min(1.0, float(norm_y)))

        target_x = int(nx * w)
        target_y = int(ny * h)

        act = (action or "click").lower().strip()

        try:
            if act in ("move", "hover"):
                pyautogui.moveTo(target_x, target_y)

            elif act in ("click", "left_click"):
                pyautogui.click(target_x, target_y, button="left")

            elif act == "double_click":
                pyautogui.doubleClick(target_x, target_y)

            elif act in ("right_click", "contextmenu"):
                pyautogui.click(target_x, target_y, button="right")

            elif act == "middle_click":
                pyautogui.click(target_x, target_y, button="middle")

            elif act in ("mouse_down", "down"):
                pyautogui.mouseDown(target_x, target_y, button="left")

            elif act in ("mouse_up", "up"):
                pyautogui.mouseUp(target_x, target_y, button="left")

            elif act == "drag":
                pyautogui.dragTo(target_x, target_y, button="left")

            elif act in ("scroll", "scroll_up", "scroll_down"):
                amount = scroll_amount if scroll_amount != 0 else (120 if act == "scroll_up" else -120)
                pyautogui.scroll(amount, x=target_x, y=target_y)

            else:
                pyautogui.click(target_x, target_y, button="left")

            return True
        except Exception as e:
            print(f"[Input Injector] Mouse Injection Error ({act}): {e}")
            return False

input_injector = InputInjector()

