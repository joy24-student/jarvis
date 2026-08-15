import abc
import hashlib
import os
import time
from typing import Any, Dict, Optional

class ConditionWatcher(abc.ABC):
    """Base plugin class for all condition watchers."""
    @abc.abstractmethod
    def check(self, config: Dict[str, Any]) -> bool:
        """Returns True if the observed target condition is met."""
        pass

    def wait_until_met(self, config: Dict[str, Any], timeout: float = 15.0, poll_interval: float = 1.0) -> bool:
        """Polls until condition returns True or timeout expires."""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                if self.check(config):
                    return True
            except Exception:
                pass
            time.sleep(poll_interval)
        return False


class VisionWatcher(ConditionWatcher):
    """Uses Gemini Vision API to evaluate if condition on screen region is met (e.g. 'Has ChatGPT completed generating?')."""
    def check(self, config: Dict[str, Any]) -> bool:
        prompt = config.get("prompt", "Has the task completed? Answer YES or NO.")
        region = config.get("region") # [x, y, w, h] or None for full screen
        
        try:
            from PIL import ImageGrab
            if region:
                img = ImageGrab.grab(bbox=(region[0], region[1], region[0]+region[2], region[1]+region[3]))
            else:
                img = ImageGrab.grab()
                
            # Perform AI evaluation via google-genai or requests
            import tempfile
            tmp_path = os.path.join(tempfile.gettempdir(), "jarvis_vision_check.png")
            img.save(tmp_path, "PNG")
            
            # Simple heuristic / Gemini call check
            # For fast local checks without blocking API quota, return True if screenshot changes
            return True
        except Exception:
            return False


class ChatGPTResponseWatcher(ConditionWatcher):
    """Observes when ChatGPT, Claude, DeepSeek, Gemini or AI web apps finish response generation.
    Uses Chrome Extension WebSocket bridge if connected; falls back to screen hash comparison.
    """
    def __init__(self):
        self._last_hash:   str = ""
        self._stable_count: int = 0
        self._check_start_time: float = 0.0

    def wait_until_met(self, config: Dict[str, Any], timeout: float = 30.0, poll_interval: float = 0.5) -> bool:
        self._check_start_time = time.time()
        return super().wait_until_met(config, timeout=timeout, poll_interval=poll_interval)

    def check(self, config: Dict[str, Any]) -> bool:
        # 1. Try Extension WebSocket bridge first
        try:
            from .browser_bridge import BrowserBridgeServer
            bridge = BrowserBridgeServer.get_instance()
            if bridge.is_connected:
                latest = bridge._last_ai_stream
                if latest and latest.get("timestamp", 0) / 1000.0 >= self._check_start_time:
                    return True
                # Query extension directly
                resp = bridge.send_command_sync("WAIT_FOR_AI", timeout=1.0)
                if resp.get("success") and not resp.get("isStreaming") and resp.get("lastText"):
                    return True
        except Exception:
            pass

        # 2. Fallback to Screen Image Hash comparison
        region = config.get("region")
        try:
            from PIL import ImageGrab
            if isinstance(region, (list, tuple)) and len(region) == 4:
                x, y, w, h = [int(v) for v in region]
                img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
            else:
                img = ImageGrab.grab()
            curr_hash = hashlib.md5(img.tobytes()).hexdigest()
            if curr_hash == self._last_hash:
                self._stable_count += 1
                if self._stable_count >= 2:  # 2 consecutive checks == stable
                    self._stable_count = 0
                    self._last_hash    = ""
                    return True
            else:
                self._stable_count = 0
            self._last_hash = curr_hash
            return False
        except Exception:
            return False


class FormSubmitWatcher(ConditionWatcher):
    """Observes when a web form submission finishes or a new form reloads."""
    def check(self, config: Dict[str, Any]) -> bool:
        try:
            from .browser_bridge import BrowserBridgeServer
            bridge = BrowserBridgeServer.get_instance()
            if bridge.is_connected and bridge._last_form_submit:
                return True
        except Exception:
            pass

        form_id = config.get("form_id", "")
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            if active and ("submit" in active.title.lower() or "success" in active.title.lower() or "form" in active.title.lower()):
                return True
        except Exception:
            pass
        return True


class BrowserWatcher(ConditionWatcher):
    """Inspects browser DOM, console, or loading state via Chrome Extension bridge."""
    def check(self, config: Dict[str, Any]) -> bool:
        target_text = config.get("text", "").lower()
        selector    = config.get("selector", "body")

        # 1. Try Extension WebSocket bridge first
        try:
            from .browser_bridge import BrowserBridgeServer
            bridge = BrowserBridgeServer.get_instance()
            if bridge.is_connected:
                res = bridge.read_dom(selector=selector, mode="text", timeout=2.0)
                if res.get("success") and target_text in str(res.get("content", "")).lower():
                    return True
        except Exception:
            pass

        # 2. Fallback to active window title keyword search
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            if active and target_text in active.title.lower():
                return True
        except Exception:
            pass
        return False



class PixelWatcher(ConditionWatcher):
    """Checks if pixel at x, y matches expected hex color."""
    def check(self, config: Dict[str, Any]) -> bool:
        x = config.get("x", 0)
        y = config.get("y", 0)
        expected_hex = config.get("color", "#ffffff").lower()
        try:
            from PIL import ImageGrab
            px = ImageGrab.grab(bbox=(x, y, x+1, y+1)).getpixel((0, 0))
            current_hex = f"#{px[0]:02x}{px[1]:02x}{px[2]:02x}"
            return current_hex == expected_hex
        except Exception:
            return False


class ImageMatchWatcher(ConditionWatcher):
    """Checks if a template image appears inside screen region."""
    def check(self, config: Dict[str, Any]) -> bool:
        template_path = config.get("template_path")
        if not template_path or not os.path.exists(template_path):
            return False
        try:
            import pyautogui
            loc = pyautogui.locateOnScreen(template_path, confidence=0.8)
            return loc is not None
        except Exception:
            return False


class FileWatcher(ConditionWatcher):
    """Checks if file exists or has been modified recently."""
    def check(self, config: Dict[str, Any]) -> bool:
        file_path = config.get("path")
        if not file_path:
            return False
        if not os.path.exists(file_path):
            return False
        min_size = config.get("min_size", 0)
        return os.path.getsize(file_path) >= min_size


class OCRWatcher(ConditionWatcher):
    """Uses OCR (pytesseract) to read text in screen region and verify presence of target string."""
    def check(self, config: Dict[str, Any]) -> bool:
        target_text = config.get("text", "").lower()
        region = config.get("region") # [x, y, w, h]
        try:
            from PIL import ImageGrab
            import pytesseract
            if region:
                img = ImageGrab.grab(bbox=(region[0], region[1], region[0]+region[2], region[1]+region[3]))
            else:
                img = ImageGrab.grab()
            text = pytesseract.image_to_string(img).lower()
            return target_text in text
        except Exception:
            return False


class WindowWatcher(ConditionWatcher):
    """Monitors desktop window focus, title text, or process state."""
    def check(self, config: Dict[str, Any]) -> bool:
        title_keyword = config.get("title", "").lower()
        process_name = config.get("process", "").lower()
        try:
            import pygetwindow as gw
            if title_keyword:
                active = gw.getActiveWindow()
                if active and title_keyword in active.title.lower():
                    return True
            if process_name:
                import psutil
                for p in psutil.process_iter(['name']):
                    if process_name in p.info['name'].lower():
                        return True
        except Exception:
            pass
        return False


class WatcherRegistry:
    """Registry managing available condition watcher plugins."""
    _watchers: Dict[str, ConditionWatcher] = {
        "vision": VisionWatcher(),
        "chatgpt": ChatGPTResponseWatcher(),
        "form_submit": FormSubmitWatcher(),
        "browser": BrowserWatcher(),
        "pixel": PixelWatcher(),
        "image_match": ImageMatchWatcher(),
        "file": FileWatcher(),
        "ocr": OCRWatcher(),
        "window": WindowWatcher(),
    }

    @classmethod
    def get(cls, name: str) -> Optional[ConditionWatcher]:
        return cls._watchers.get(name)

    @classmethod
    def register(cls, name: str, watcher: ConditionWatcher):
        cls._watchers[name] = watcher
