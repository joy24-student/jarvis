# actions/vision/perception/capture.py
from __future__ import annotations
from PIL import Image

class ScreenCaptureEngine:
    def __init__(self):
        self.last_error = ""

    @staticmethod
    def _active_monitor(monitors: list[dict], requested: int | None = None) -> tuple[int, dict]:
        if requested is not None and 0 < requested < len(monitors):
            return requested, monitors[requested]
        try:
            import win32gui
            left, top, right, bottom = win32gui.GetWindowRect(win32gui.GetForegroundWindow())
            cx, cy = (left + right) // 2, (top + bottom) // 2
            for idx, mon in enumerate(monitors[1:], start=1):
                if mon["left"] <= cx < mon["left"] + mon["width"] and mon["top"] <= cy < mon["top"] + mon["height"]:
                    return idx, mon
        except Exception:
            pass
        return 1, monitors[1]

    @staticmethod
    def _annotate(img: Image.Image, left: int, top: int, backend: str, monitor_index: int) -> Image.Image:
        img.info["screen_origin"] = (int(left), int(top))
        img.info["coordinate_space"] = "screenshot"
        img.info["capture_backend"] = backend
        img.info["monitor_index"] = int(monitor_index)
        return img

    def capture_full_screen(self, monitor_index: int | None = None) -> Image.Image | None:
        """Capture the monitor containing the foreground window.

        Screenshot-local origin metadata is attached to the PIL image so detector
        boxes can be translated into virtual-desktop coordinates correctly.
        """
        errors = []
        try:
            import mss
            with mss.mss() as sct:
                idx, mon = self._active_monitor(sct.monitors, monitor_index)
                sct_img = sct.grab(mon)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                self.last_error = ""
                return self._annotate(img, mon["left"], mon["top"], "mss", idx)
        except Exception as exc:
            errors.append(f"mss: {exc}")

        try:
            import pyautogui
            img = pyautogui.screenshot()
            self.last_error = ""
            return self._annotate(img, 0, 0, "pyautogui", 1)
        except Exception as exc:
            errors.append(f"pyautogui: {exc}")

        try:
            from PIL import ImageGrab
            img = ImageGrab.grab()
            self.last_error = ""
            return self._annotate(img, 0, 0, "imagegrab", 1)
        except Exception as exc:
            errors.append(f"imagegrab: {exc}")

        # Never return a synthetic desktop: it turns a capture error into a
        # confident but entirely wrong click.
        self.last_error = "; ".join(errors) or "screen capture unavailable"
        return None

    def capture_region(self, x: int, y: int, width: int, height: int, monitor_index: int | None = None) -> Image.Image | None:
        """Capture specific screen region."""
        try:
            import mss
            with mss.mss() as sct:
                region = {"top": int(y), "left": int(x), "width": int(width), "height": int(height)}
                sct_img = sct.grab(region)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                return self._annotate(img, x, y, "mss_region", int(monitor_index or 0))
        except Exception:
            full = self.capture_full_screen(monitor_index)
            if full:
                try:
                    origin_x, origin_y = full.info.get("screen_origin", (0, 0))
                    cropped = full.crop((int(x - origin_x), int(y - origin_y), int(x - origin_x + width), int(y - origin_y + height)))
                    return self._annotate(cropped, x, y, "crop", int(full.info.get("monitor_index", 1)))
                except Exception:
                    return full
            return None

screen_capture = ScreenCaptureEngine()
