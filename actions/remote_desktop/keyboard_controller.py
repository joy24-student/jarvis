try:
    import pyautogui
except ImportError:
    pyautogui = None
from actions.remote_desktop.emergency_stop import emergency_stop

SPECIAL_KEYS = {
    "enter": "enter", "\n": "enter", "\r": "enter",
    "backspace": "backspace", "\b": "backspace",
    "tab": "tab", "\t": "tab",
    "escape": "escape", "esc": "escape",
    "delete": "delete", "del": "delete",
    "space": "space",
    "arrowup": "up", "up": "up",
    "arrowdown": "down", "down": "down",
    "arrowleft": "left", "left": "left",
    "arrowright": "right", "right": "right",
    "home": "home", "end": "end",
    "pageup": "pageup", "pagedown": "pagedown",
    "insert": "insert",
    "f1": "f1", "f2": "f2", "f3": "f3", "f4": "f4", "f5": "f5", "f6": "f6",
    "f7": "f7", "f8": "f8", "f9": "f9", "f10": "f10", "f11": "f11", "f12": "f12",
}

class KeyboardController:
    def type_text(self, text: str) -> bool:
        if emergency_stop.is_stopped():
            return False

        if not text:
            return True

        lower_text = text.lower().strip()

        try:
            # Special key mapping
            if lower_text in SPECIAL_KEYS:
                pyautogui.press(SPECIAL_KEYS[lower_text])
                return True

            # Use clipboard injection only for non-ASCII or multi-line/very long strings to avoid overwriting host clipboard unnecessarily
            if any(ord(c) > 127 for c in text) or "\n" in text or "\r" in text or len(text) > 50:
                try:
                    import pyperclip
                    pyperclip.copy(text)
                    pyautogui.hotkey("ctrl", "v")
                    return True
                except Exception:
                    pass

            pyautogui.write(text, interval=0.005)
            return True
        except Exception as e:
            print(f"[Keyboard Controller] Type Error: {e}")
            return False

    def send_key_combination(self, keys: list[str]) -> bool:
        if emergency_stop.is_stopped():
            return False

        if not keys:
            return True

        try:
            clean_keys = [k.lower().strip() for k in keys]
            pyautogui.hotkey(*clean_keys)
            return True
        except Exception as e:
            print(f"[Keyboard Controller] Hotkey Error ({keys}): {e}")
            return False

keyboard_controller = KeyboardController()

