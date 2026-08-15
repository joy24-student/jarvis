"""
JARVIS v10 - Vision Engine (Screen Capture + Gemini Vision Element Locator)
=============================================================================
Provides fallback visual element location when APIs and UIA selectors fail.
Captures screen regions, queries Gemini Vision, OCR, and caches element coordinates.
"""
from __future__ import annotations
import base64
import io
import json
import os
import time
from pathlib import Path
from typing import Optional, Tuple

try:
    from PIL import Image, ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

from automation_platform.core.logger import log

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CACHE_FILE = BASE_DIR / "config" / "vision_cache.json"
CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)


class VisionEngine:
    """
    Vision & OCR Engine.
    Locates UI elements visually on screen and caches their coordinates.
    """

    def __init__(self):
        self._log = log.get("vision")
        self._cache: dict[str, dict] = self._load_cache()

    def _load_cache(self) -> dict:
        if CACHE_FILE.exists():
            try:
                return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_cache(self):
        try:
            CACHE_FILE.write_text(json.dumps(self._cache, indent=2), encoding="utf-8")
        except Exception as e:
            self._log.error(f"Failed to save vision cache: {e}")

    # ── Screen Capture ──────────────────────────────────────────────────────────
    def capture_screen(self, region: Tuple[int, int, int, int] | None = None) -> Optional[Image.Image]:
        """Capture screenshot of screen or region (left, top, right, bottom) with multi-backend fallback."""
        try:
            from actions.vision.perception.capture import screen_capture
            if region:
                x1, y1, x2, y2 = region
                return screen_capture.capture_region(x1, y1, x2 - x1, y2 - y1)
            return screen_capture.capture_full_screen()
        except Exception:
            pass

        # Fallback 1: mss
        try:
            import mss
            with mss.mss() as sct:
                mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                sct_img = sct.grab(mon)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                if region:
                    return img.crop(region)
                return img
        except Exception:
            pass

        # Fallback 2: pyautogui
        if PYAUTOGUI_AVAILABLE:
            try:
                img = pyautogui.screenshot()
                if region:
                    return img.crop(region)
                return img
            except Exception:
                pass

        # Fallback 3: PIL ImageGrab
        if PIL_AVAILABLE:
            try:
                if region:
                    return ImageGrab.grab(bbox=region)
                return ImageGrab.grab(all_screens=True)
            except Exception:
                try:
                    return ImageGrab.grab()
                except Exception as e:
                    self._log.error(f"PIL Screen capture failed: {e}")

        # Synthetic blank frame fallback so callers never crash on display lock
        if PIL_AVAILABLE:
            try:
                from PIL import ImageDraw
                img = Image.new("RGB", (1920, 1080), color=(20, 24, 30))
                draw = ImageDraw.Draw(img)
                draw.text((50, 50), "[JARVIS] Screen capture unavailable", fill=(200, 220, 255))
                return img
            except Exception:
                pass
        return None

    def capture_and_save(self, path: str | Path) -> bool:
        img = self.capture_screen()
        if img:
            img.save(path)
            return True
        return False

    # ── Vision-based Element Location ───────────────────────────────────────────
    def find_element(self, description: str, app_name: str = "", use_cache: bool = True) -> Tuple[Optional[int], Optional[int]]:
        """
        Find (x, y) screen coordinates of a described UI element.
        Checks cache first, then VisionManager, Gemini Vision, or OCR cascade.
        """
        cache_key = f"{app_name}:{description}".lower()

        # Check cache
        if use_cache and cache_key in self._cache:
            entry = self._cache[cache_key]
            # Valid for 24 hours
            if time.time() - entry.get("timestamp", 0) < 86400:
                self._log.info(f"Vision cache hit for '{description}': ({entry['x']}, {entry['y']})")
                return entry["x"], entry["y"]

        # Strategy 1: Delegate to VisionManager multi-detector pipeline (UIA -> Template -> OCR -> Semantic VLM)
        try:
            from actions.vision.manager import vision_manager
            res = vision_manager.find_element(description)
            if res and res.bounding_box:
                x, y = res.bounding_box.center_x, res.bounding_box.center_y
                self._cache[cache_key] = {"x": x, "y": y, "timestamp": time.time()}
                self._save_cache()
                self._log.info(f"VisionManager found '{description}' at ({x}, {y}) via {res.source}")
                return x, y
        except Exception as ex:
            self._log.debug(f"VisionManager cascade skipped: {ex}")

        # Strategy 2: Direct Gemini Vision call
        img = self.capture_screen()
        if img:
            coords = self._query_gemini_vision(img, description)
            if coords:
                x, y = coords
                self._cache[cache_key] = {"x": x, "y": y, "timestamp": time.time()}
                self._save_cache()
                self._log.info(f"Gemini Vision found '{description}' at ({x}, {y})")
                return x, y

        self._log.warning(f"Vision failed to locate element: '{description}'")
        return None, None

    def find_and_click(self, description: str, app_name: str = "") -> Tuple[bool, str]:
        """Find element visually and click it."""
        # Strategy 1: Try VisionManager click
        try:
            from actions.vision.manager import vision_manager
            res = vision_manager.click_element(description)
            if res.success:
                return True, f"Clicked '{description}' via VisionManager."
        except Exception:
            pass

        # Strategy 2: Try ScreenVisionOCR text/icon finder
        try:
            from actions.supreme.screen_vision_ocr import screen_vision_ocr
            ok, msg = screen_vision_ocr.find_and_click_text(description)
            if ok:
                return True, msg
            ok_icon, msg_icon = screen_vision_ocr.find_and_click_icon(description)
            if ok_icon:
                return True, msg_icon
        except Exception:
            pass

        # Strategy 3: Coordinates from find_element
        x, y = self.find_element(description, app_name=app_name)
        if x is not None and y is not None:
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(x, y)
                return True, f"Clicked '{description}' at ({x}, {y})"
            return False, "pyautogui not available for clicking"
        return False, f"Could not find element: '{description}'"

    def _query_gemini_vision(self, img: Image.Image, description: str) -> Optional[Tuple[int, int]]:
        """Internal helper to call Gemini/OpenRouter Vision API for bounding box / coordinates."""
        try:
            api_key = os.environ.get("GEMINI_API_KEY")
            openrouter_key = os.environ.get("OPENROUTER_API_KEY")
            config_path = BASE_DIR / "config" / "api_keys.json"
            if config_path.exists():
                try:
                    data = json.loads(config_path.read_text(encoding="utf-8"))
                    if not api_key:
                        api_key = data.get("gemini_api_key")
                    if not openrouter_key:
                        openrouter_key = data.get("openrouter_api_key")
                except Exception:
                    pass

            width, height = img.size
            prompt = (
                f"Screen dimensions are {width}x{height} pixels. "
                f"Identify the center pixel coordinate of the '{description}' UI element or button in this screenshot. "
                "Return ONLY a JSON object formatted exactly as: {\"x\": <integer_pixel_x>, \"y\": <integer_pixel_y>}"
            )

            # Strategy 1: google.genai SDK across model candidates
            if api_key:
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=api_key, http_options={"timeout": 10000})
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=80)
                img_bytes = buf.getvalue()

                gemini_models = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.0-flash"]
                for model_name in gemini_models:
                    try:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=[
                                types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                                prompt
                            ]
                        )
                        txt = response.text.strip() if response and response.text else ""
                        match = re.search(r'\{.*\}', txt, re.DOTALL)
                        if match:
                            parsed = json.loads(match.group(0))
                            if "x" in parsed and "y" in parsed:
                                return int(parsed["x"]), int(parsed["y"])
                    except Exception as e_mod:
                        self._log.debug(f"Gemini Vision model {model_name} failed: {e_mod}")

            # Strategy 2: OpenRouter Multimodal Vision Fallback
            if openrouter_key:
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=80)
                img_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
                or_models = ["google/gemini-3.6-flash", "openrouter/free", "openai/gpt-4o-mini"]
                for or_m in or_models:
                    try:
                        url = "https://openrouter.ai/api/v1/chat/completions"
                        payload = json.dumps({
                            "model": or_m,
                            "messages": [{
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                                ]
                            }]
                        }).encode("utf-8")
                        req = urllib.request.Request(
                            url, data=payload,
                            headers={"Content-Type": "application/json", "Authorization": f"Bearer {openrouter_key}"},
                            method="POST"
                        )
                        with urllib.request.urlopen(req, timeout=20) as resp:
                            result = json.loads(resp.read().decode("utf-8"))
                        txt = result["choices"][0]["message"]["content"]
                        match = re.search(r'\{.*\}', txt, re.DOTALL)
                        if match:
                            parsed = json.loads(match.group(0))
                            if "x" in parsed and "y" in parsed:
                                return int(parsed["x"]), int(parsed["y"])
                    except Exception as ex:
                        self._log.debug(f"OpenRouter Vision model {or_m} failed: {ex}")

            return None
        except Exception as e:
            self._log.debug(f"Gemini Vision call failed: {e}")
            return None


# Singletons
vision_engine = VisionEngine()
vision_locator = vision_engine
