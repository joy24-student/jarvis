import os
import tempfile
import time
from typing import Optional, Tuple

class ScreenshotTool:
    """Multi-mode screen capture tool supporting Rectangle, Fullscreen, and Clipboard modes."""

    @classmethod
    def capture_fullscreen(cls, save_path: Optional[str] = None) -> str:
        from PIL import ImageGrab
        img = ImageGrab.grab()
        path = save_path or os.path.join(tempfile.gettempdir(), f"screenshot_{int(time.time())}.png")
        img.save(path, "PNG")
        return path

    @classmethod
    def capture_region(cls, region: Tuple[int, int, int, int], save_path: Optional[str] = None) -> str:
        """region = (x, y, width, height)"""
        from PIL import ImageGrab
        x, y, w, h = region
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        path = save_path or os.path.join(tempfile.gettempdir(), f"screenshot_region_{int(time.time())}.png")
        img.save(path, "PNG")
        return path

    @classmethod
    def copy_to_clipboard(cls, image_path: str):
        try:
            from PIL import Image
            import io
            import win32clipboard
            
            image = Image.open(image_path)
            output = io.BytesIO()
            image.convert("RGB").save(output, "BMP")
            data = output.getvalue()[14:]
            output.close()

            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
            win32clipboard.CloseClipboard()
        except Exception:
            pass
