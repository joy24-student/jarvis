import io
import base64

try:
    from PIL import Image, ImageDraw, ImageGrab
except ImportError:
    Image = ImageDraw = ImageGrab = None

try:
    import pyautogui
except ImportError:
    pyautogui = None

class ScreenStreamer:
    def __init__(self):
        self.selected_monitor = 1

    def select_monitor(self, idx: int):
        self.selected_monitor = max(1, idx)

    def capture_frame_base64(self, quality: int = 60, scale_width: int = 1280, draw_cursor: bool = True) -> tuple[str, int, int]:
        """
        Captures desktop screen using mss / PIL ImageGrab with cursor overlay.
        Returns: (base64_str, width, height)
        """
        img = None
        orig_w, orig_h = 1920, 1080

        # Try mss for fast capture
        try:
            import mss
            with mss.mss() as sct:
                num_monitors = len(sct.monitors)
                if num_monitors > 1:
                    mon_idx = min(self.selected_monitor, num_monitors - 1)
                    mon_idx = max(1, mon_idx)
                else:
                    mon_idx = 0
                monitor = sct.monitors[mon_idx]
                sct_img = sct.grab(monitor)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                orig_w, orig_h = img.size
        except Exception:
            img = None

        # Fallback to PIL ImageGrab
        if img is None:
            try:
                img = ImageGrab.grab()
                orig_w, orig_h = img.size
            except Exception:
                img = None

        # Fallback synthetic frame if screen capture unavailable
        if img is None:
            try:
                sw, sh = pyautogui.size()
                orig_w, orig_h = sw, sh
            except Exception:
                orig_w, orig_h = 1280, 720
            img = Image.new("RGB", (orig_w, orig_h), color=(1, 15, 24))
            draw = ImageDraw.Draw(img)
            draw.text((50, 50), "JARVIS Desktop Live Stream - Active", fill=(0, 212, 255))

        # Overlay mouse cursor position
        if draw_cursor:
            try:
                mx, my = pyautogui.position()
                if 0 <= mx < orig_w and 0 <= my < orig_h:
                    draw = ImageDraw.Draw(img)
                    r = 6
                    draw.ellipse((mx - r, my - r, mx + r, my + r), fill=(0, 230, 255), outline=(255, 255, 255))
            except Exception:
                pass

        if scale_width and orig_w > scale_width:
            aspect = orig_h / orig_w
            new_h = int(scale_width * aspect)
            img = img.resize((scale_width, new_h), Image.Resampling.BILINEAR)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=quality)
        b64_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return b64_str, orig_w, orig_h

    def get_monitors_info(self) -> list[dict]:
        monitors = []
        try:
            import mss
            with mss.mss() as sct:
                for idx, m in enumerate(sct.monitors):
                    if idx == 0 and len(sct.monitors) > 1:
                        continue
                    monitors.append({
                        "index": idx if len(sct.monitors) > 1 else 1,
                        "width": m["width"],
                        "height": m["height"],
                        "left": m["left"],
                        "top": m["top"],
                        "name": f"Display {idx}" if idx > 0 else "Primary Display"
                    })
        except Exception:
            try:
                w, h = pyautogui.size()
                monitors.append({"index": 1, "width": w, "height": h, "name": "Primary Display"})
            except Exception:
                monitors.append({"index": 1, "width": 1920, "height": 1080, "name": "Primary Display"})
        return monitors

screen_streamer = ScreenStreamer()

