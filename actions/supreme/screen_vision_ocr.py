"""
JARVIS Supreme Orchestrator v7 - Screen Vision & OCR Analysis Engine
=====================================================================
Captures desktop screen regions and extracts text, reads code snippets,
scans QR codes, and answers visual queries using Tesseract OCR + Gemini Vision.

Usage:
    ocr_engine.capture_full_screen()  -> PIL Image
    ocr_engine.extract_text()         -> str  (raw Tesseract OCR)
    ocr_engine.analyze_screen(question) -> str (Gemini Vision answer)
    ocr_engine.capture_region(x, y, w, h) -> PIL Image
    ocr_engine.scan_qr_code()         -> str
"""
from __future__ import annotations
import base64
import io
import json
import os
import time
import urllib.request
import urllib.error
import re
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
SCREENSHOTS_DIR = BASE_DIR / "config" / "screenshots"


def _configure_pytesseract(pytesseract_mod=None) -> bool:
    """Locate and configure Tesseract binary across standard Windows paths if not in PATH."""
    try:
        import importlib
        pytesseract = pytesseract_mod or importlib.import_module("pytesseract")
        if shutil.which("tesseract"):
            return True
        candidate_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
            os.path.expandvars(r"%USERPROFILE%\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
            r"C:\Tesseract-OCR\tesseract.exe",
        ]
        for p in candidate_paths:
            if os.path.exists(p):
                pytesseract.pytesseract.tesseract_cmd = p
                return True
    except Exception:
        pass
    return False


def _parse_ordinal_target(target: str) -> tuple[bool, int]:
    """Check if target description refers to an ordinal link/result (e.g. 'first link', '2nd result')."""
    target_clean = re.sub(r"[^a-z0-9]+", " ", target.lower()).strip()
    words = target_clean.split()

    first_words = {"first", "1st", "top", "initial", "primary"}
    second_words = {"second", "2nd"}
    third_words = {"third", "3rd"}
    fourth_words = {"fourth", "4th"}
    fifth_words = {"fifth", "5th"}

    link_words = {"link", "result", "search", "item", "entry", "website", "site", "url"}

    if any(w in link_words for w in words) or any(w in (first_words | second_words | third_words | fourth_words | fifth_words) for w in words):
        if any(w in first_words for w in words):
            return True, 1
        if any(w in second_words for w in words):
            return True, 2
        if any(w in third_words for w in words):
            return True, 3
        if any(w in fourth_words for w in words):
            return True, 4
        if any(w in fifth_words for w in words):
            return True, 5

    return False, 0


class ScreenVisionOCR:
    """High-precision Screen Capture, OCR, and Vision Analysis."""

    _vision_disabled_until = 0.0

    # Stable multimodal models, ordered by quality then cost. Override without
    # changing code with a comma-separated JARVIS_GEMINI_VISION_MODELS value.
    _default_gemini_models = (
        "gemini-3.6-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
        "gemini-1.5-pro",
    )

    def __init__(self):
        SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    def _load_gemini_keys(self) -> list[str]:
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            keys = list(d.get("gemini_api_keys", []))
            primary = d.get("gemini_api_key", "").strip()
            if primary and primary not in keys:
                keys.insert(0, primary)
            # Prioritize standard Google AI Studio keys starting with 'AIzaSy'
            aiza_keys = [k for k in keys if k and k.startswith("AIzaSy") and "PLACEHOLDER" not in k]
            other_keys = [k for k in keys if k and not k.startswith("AIzaSy") and "PLACEHOLDER" not in k]
            return aiza_keys + other_keys
        except Exception:
            return []

    def _load_openrouter_keys(self) -> list[str]:
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            keys = list(d.get("openrouter_api_keys", []))
            primary = d.get("openrouter_api_key", "").strip()
            if primary and primary not in keys:
                keys.insert(0, primary)
            return [k for k in keys if k and "PLACEHOLDER" not in k]
        except Exception:
            return []

    def _load_gemini_key(self) -> str:
        keys = self._load_gemini_keys()
        return keys[0] if keys else ""

    def _load_openrouter_key(self) -> str:
        keys = self._load_openrouter_keys()
        return keys[0] if keys else ""

    def _gemini_models(self) -> list[str]:
        configured = os.getenv("JARVIS_GEMINI_VISION_MODELS", "")
        models = [model.strip() for model in configured.split(",") if model.strip()]
        return models or list(self._default_gemini_models)

    @staticmethod
    def _http_error_details(error: Exception) -> tuple[int | None, str]:
        """Return an HTTP status and useful response body without leaking credentials."""
        status = getattr(error, "code", None)
        body = ""
        if isinstance(error, urllib.error.HTTPError):
            try:
                body = error.read().decode("utf-8", errors="replace")
            except Exception:
                body = ""
        return status, body or str(error)

    def _log(self, msg: str):
        print(f"[ScreenVisionOCR] {msg}")

    @staticmethod
    def _click_image_point(x: int, y: int, image) -> tuple[int, int]:
        """Translate screenshot-local pixels to virtual-desktop coordinates."""
        import pyautogui
        pyautogui.FAILSAFE = False
        if hasattr(image, "info"):
            origin_x, origin_y = image.info.get("screen_origin", (0, 0))
            click_x, click_y = round(x + origin_x), round(y + origin_y)
        else:
            screen_w, screen_h = pyautogui.size()
            image_w, image_h = image
            click_x = round(x * screen_w / image_w) if image_w else x
            click_y = round(y * screen_h / image_h) if image_h else y
        pyautogui.click(click_x, click_y)
        return click_x, click_y

    @staticmethod
    def _find_ocr_phrase(data: dict, target: str):
        """Find a phrase across adjacent Tesseract word boxes, not just one word."""
        wanted = re.sub(r"[^a-z0-9]+", " ", target.lower()).strip()
        # Instructions often say "the first ChatGPT link"; only visible label matters.
        noise = {"the", "first", "second", "third", "link", "button", "icon", "result"}
        wanted_words = [w for w in wanted.split() if w not in noise]
        if not wanted_words:
            return None
        words = []
        for i, raw in enumerate(data.get("text", [])):
            clean = re.sub(r"[^a-z0-9]+", "", str(raw).lower())
            if clean:
                words.append((i, clean))
        for start in range(len(words)):
            matched = []
            cursor = start
            for wanted_word in wanted_words:
                if cursor >= len(words) or wanted_word not in words[cursor][1]:
                    break
                matched.append(words[cursor][0])
                cursor += 1
            if len(matched) == len(wanted_words):
                left = min(data["left"][i] for i in matched)
                top = min(data["top"][i] for i in matched)
                right = max(data["left"][i] + data["width"][i] for i in matched)
                bottom = max(data["top"][i] + data["height"][i] for i in matched)
                return (left + right) // 2, (top + bottom) // 2
        return None

    # ── Screen Capture ──────────────────────────────────────────────────────────
    def capture_full_screen(self):
        """Prepare the active vision target and capture its physical monitor."""
        try:
            from actions.vision.infrastructure.window_manager import window_manager
            prepared = window_manager.prepare_for_vision(maximize=True)
            if not prepared.get("hwnd"):
                self._log("No safe external application window is available for vision")
                return None
        except Exception as e:
            self._log(f"Window preparation skipped: {e}")
        from actions.vision.perception.capture import screen_capture
        img = screen_capture.capture_full_screen()
        if img is None:
            self._log(f"Screen capture failed: {screen_capture.last_error}")
        else:
            self._log(f"Captured screen via {img.info.get('capture_backend', 'unknown')}: {img.size}")
        return img

    def capture_region(self, x: int, y: int, width: int, height: int):
        """Capture a specific region of the screen safely."""
        try:
            from actions.vision.infrastructure.window_manager import window_manager
            prepared = window_manager.prepare_for_vision(maximize=True)
            if not prepared.get("hwnd"):
                self._log("No safe external application window is available for region capture")
                return None
        except Exception:
            pass
        from actions.vision.perception.capture import screen_capture
        return screen_capture.capture_region(x, y, width, height)

    def capture_active_window(self):
        """Capture the currently active foreground window safely."""
        try:
            from actions.vision.infrastructure.window_manager import window_manager
            from actions.vision.perception.capture import screen_capture
            window = window_manager.prepare_for_vision(maximize=True)
            if not window.get("hwnd"):
                return None
            left, top, right, bottom = window["rect"]
            return screen_capture.capture_region(left, top, right - left, bottom - top)
        except Exception as e:
            self._log(f"Active window capture failed: {e}, falling back to full screen")
            return self.capture_full_screen()

    def save_screenshot(self, img, tag: str = "screen") -> str:
        """Save screenshot to disk and return path."""
        if img is None:
            return ""
        ts = time.strftime("%Y%m%d_%H%M%S")
        save_path = SCREENSHOTS_DIR / f"{tag}_{ts}.png"
        try:
            img.save(str(save_path))
            self._log(f"Saved screenshot: {save_path}")
            return str(save_path)
        except Exception as e:
            self._log(f"Save failed: {e}")
            return ""

    def _img_to_base64(self, img) -> str:
        """Convert PIL image to base64 JPEG string."""
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    # ── OCR Text Extraction ─────────────────────────────────────────────────────
    def extract_text(self, region: tuple | None = None, lang: str = "eng") -> tuple[bool, str]:
        """
        Extract text from screen using Tesseract OCR.
        region: (x, y, width, height) or None for full screen.
        """
        self._log("Running Tesseract OCR...")
        if region:
            img = self.capture_region(*region)
        else:
            img = self.capture_full_screen()

        if img is None:
            return False, "Screen capture failed."

        try:
            import importlib
            pytesseract = importlib.import_module("pytesseract")
            _configure_pytesseract(pytesseract)
            # Preprocess for better accuracy
            from PIL import ImageFilter, ImageEnhance
            img_proc = img.convert("L")  # Grayscale
            img_proc = ImageEnhance.Contrast(img_proc).enhance(2.0)
            img_proc = img_proc.filter(ImageFilter.SHARPEN)

            text = pytesseract.image_to_string(img_proc, lang=lang, config="--psm 3")
            clean_text = text.strip()
            self._log(f"OCR extracted {len(clean_text)} chars")
            return True, clean_text
        except ImportError:
            self._log("pytesseract not installed, falling back to Gemini Vision")
            return self._gemini_vision_ocr(img)
        except Exception as e:
            self._log(f"Tesseract error: {e}, using Gemini Vision fallback")
            return self._gemini_vision_ocr(img)

    def extract_text_from_image(self, image_path: str, lang: str = "eng") -> tuple[bool, str]:
        """Extract text from a saved image file."""
        try:
            from PIL import Image
            img = Image.open(image_path)
            try:
                import importlib
                pytesseract = importlib.import_module("pytesseract")
                _configure_pytesseract(pytesseract)
                text = pytesseract.image_to_string(img, lang=lang)
                return True, text.strip()
            except ImportError:
                return self._gemini_vision_ocr(img)
        except Exception as e:
            return False, f"OCR failed: {e}"

    def _gemini_vision_ocr(self, img) -> tuple[bool, str]:
        """Extract text using Gemini 2.5 Vision as OCR fallback."""
        return self.analyze_screen("Extract and return ALL text visible on the screen verbatim, maintaining formatting.", img=img)

    def find_and_click_text(self, target_text: str) -> tuple[bool, str]:
        """
        Captures the screen, uses OCR / Gemini Vision to locate target_text,
        and performs a precision mouse click on its center coordinates.
        """
        img = self.capture_full_screen()
        if img is None:
            return False, "Could not capture screen."

        width, height = img.size
        self._log(f"Finding text '{target_text}' on {width}x{height} screen...")

        # ChatGPT's composer remains centered near the bottom of the viewport.
        normalized_target = re.sub(r"[^a-z0-9]+", " ", target_text.lower()).strip()
        if normalized_target in {
            "message chatgpt", "ask chatgpt", "chatgpt prompt",
            "chatgpt message box", "chatgpt input",
        }:
            cx, cy = self._click_image_point(width // 2, int(height * 0.84), img)
            self._log(f"Focused ChatGPT composer using layout fallback at ({cx}, {cy})")
            return True, f"Focused ChatGPT message box at ({cx}, {cy})."

        # Check for ordinal search link target (e.g. 'first link', 'first search result link', '2nd result')
        is_ordinal, ord_idx = _parse_ordinal_target(target_text)

        # Method 1: Ordinal UIA Hyperlink Finder in active browser
        if is_ordinal:
            try:
                from automation_platform.automation.ui_automation import uia_engine
                links = uia_engine.find_all_browser_links()
                if links and len(links) >= ord_idx:
                    el = links[ord_idx - 1]
                    rect = el.rectangle()
                    cx, cy = (rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2
                    import pyautogui
                    pyautogui.click(cx, cy)  # UIA rectangles are already global.
                    self._log(f"Clicked ordinal link #{ord_idx} ('{target_text}') via UIA at ({cx}, {cy})")
                    return True, f"Clicked ordinal link #{ord_idx} ('{target_text}') at ({cx}, {cy})."
            except Exception as ex:
                self._log(f"UIA ordinal hyperlink search skipped: {ex}")

        # Method 2: Tesseract image_to_data
        try:
            import importlib
            pytesseract = importlib.import_module("pytesseract")
            _configure_pytesseract(pytesseract)
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            point = self._find_ocr_phrase(data, target_text)
            if point:
                cx, cy = self._click_image_point(*point, img)
                self._log(f"Clicked text '{target_text}' via Tesseract at ({cx}, {cy})")
                return True, f"Clicked '{target_text}' at ({cx}, {cy})."
        except Exception as e:
            self._log(f"Tesseract find_text skipped: {e}")

        # Method 3: Gemini / OpenRouter Vision Coordinate Finder
        if is_ordinal:
            question = (
                f"Screen dimensions are {width}x{height} pixels. "
                f"Locate the center pixel coordinates (x,y) of the {ord_idx} organic search result headline link or main link on screen. "
                f"Return ONLY JSON: {{\"found\": true, \"x\": integer_pixel_x, \"y\": integer_pixel_y}} "
                f"or {{\"found\": false}}"
            )
        else:
            question = (
                f"Screen dimensions are {width}x{height} pixels. "
                f"Locate the text, tab, or button matching '{target_text}'. "
                f"Return ONLY JSON: {{\"found\": true, \"x\": integer_pixel_x, \"y\": integer_pixel_y}} "
                f"or {{\"found\": false}}"
            )

        ok, answer = self.analyze_screen(question, img=img)
        if ok:
            try:
                match = re.search(r'\{.*\}', answer, re.DOTALL)
                if match:
                    d = json.loads(match.group(0))
                    if d.get("found") and "x" in d and "y" in d:
                        cx, cy = int(d["x"]), int(d["y"])
                        cx, cy = self._click_image_point(cx, cy, img)
                        self._log(f"Clicked '{target_text}' via Vision at ({cx}, {cy})")
                        return True, f"Clicked '{target_text}' at ({cx}, {cy})."
            except Exception as ex:
                self._log(f"Vision JSON parse error: {ex}")

        # Method 4: Fallback Windows UIA click
        try:
            from automation_platform.automation.ui_automation import uia_engine
            if uia_engine.click(title=target_text):
                return True, f"Clicked '{target_text}' via UIA."
        except Exception:
            pass

        # Method 5: Layout Positional Fallback for ordinal search targets
        if is_ordinal:
            y_offsets = [0.28, 0.42, 0.56, 0.70, 0.84]
            y_ratio = y_offsets[min(ord_idx - 1, len(y_offsets) - 1)]
            fallback_x = int(width * 0.35)
            fallback_y = int(height * y_ratio)
            cx, cy = self._click_image_point(fallback_x, fallback_y, img)
            self._log(f"Clicked ordinal search result #{ord_idx} ('{target_text}') via layout positional fallback at ({cx}, {cy})")
            return True, f"Clicked ordinal link #{ord_idx} at ({cx}, {cy}) using layout fallback."

        return False, f"Could not find or click text '{target_text}' on screen."

    def find_browser_tab(self, tab_name: str) -> tuple[bool, str]:
        """
        Scan the current browser window for a specific tab by name.
        Uses Tesseract OCR + Gemini Vision to identify the tab strip and click the matching tab.
        """
        img = self.capture_full_screen()
        if img is None:
            return False, "Could not capture screen."

        width, height = img.size
        self._log(f"Scanning browser tabs for '{tab_name}' on {width}x{height} screen...")

        # Crop the top 120px where browser tabs live
        from PIL import Image
        tab_strip = img.crop((0, 0, width, 120))

        # Method 1: Tesseract OCR on tab strip
        try:
            import importlib
            pytesseract = importlib.import_module("pytesseract")
            _configure_pytesseract(pytesseract)
            data = pytesseract.image_to_data(tab_strip, output_type=pytesseract.Output.DICT)
            n_boxes = len(data["text"])
            for i in range(n_boxes):
                txt = data["text"][i].strip()
                if txt and tab_name.lower() in txt.lower():
                    x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
                    cx, cy = x + w // 2, y + h // 2
                    cx, cy = self._click_image_point(cx, cy, img)
                    self._log(f"Clicked browser tab '{txt}' via Tesseract at ({cx}, {cy})")
                    return True, f"Switched to tab '{txt}' at ({cx}, {cy})."
        except Exception as e:
            self._log(f"Browser-tab Tesseract scan skipped: {e}")

        # Method 2: Gemini / OpenRouter Vision on full screen
        question = (
            f"Screen dimensions are {width}x{height} pixels. "
            f"I need to click the browser tab named '{tab_name}' in the tab bar (usually at top 0-100px). "
            f"Return ONLY JSON: {{\"found\": true, \"x\": integer_pixel_x, \"y\": integer_pixel_y}} "
            f"or pixel coordinates: x,y"
        )
        ok, answer = self.analyze_screen(question, img=img)
        if ok and answer:
            coords = self._parse_coords(answer, width, height)
            if coords:
                cx, cy = self._click_image_point(coords[0], coords[1], img)
                self._log(f"Clicked browser tab '{tab_name}' via Vision at ({cx}, {cy})")
                return True, f"Switched to tab '{tab_name}' at ({cx}, {cy})."

        return False, f"Could not find browser tab '{tab_name}' on screen."

    def _parse_coords(self, text: str, width: int = 1920, height: int = 1080) -> tuple[int, int] | None:
        if not text:
            return None
        # 1. JSON parse {"x": 500, "y": 486}
        try:
            match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
            if match:
                d = json.loads(match.group(0))
                if d.get("found", True) and "x" in d and "y" in d:
                    return int(d["x"]), int(d["y"])
        except Exception:
            pass

        # 2. Regex for <point>[(500, 486)]</point> or (500, 486) or 500, 486
        matches = re.findall(r'(\d{2,4})\s*,\s*(\d{2,4})', text)
        for sx, sy in matches:
            x, y = int(sx), int(sy)
            if 0 <= x <= width and 0 <= y <= height:
                return x, y
        return None

    def find_and_click_icon(self, icon_description: str) -> tuple[bool, str]:
        """
        Find and click any icon, button, or visual element on screen using Tesseract / Vision / UIA.
        Optimized for browser icons (WhatsApp, apps, extension icons in toolbar, etc.)
        """
        img = self.capture_full_screen()
        if img is None:
            return False, "Could not capture screen."

        width, height = img.size
        self._log(f"Locating icon: '{icon_description}' on {width}x{height} screen...")

        # Method 1: Tesseract text match (for labeled icons/text buttons)
        try:
            import importlib
            pytesseract = importlib.import_module("pytesseract")
            _configure_pytesseract(pytesseract)
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            n_boxes = len(data["text"])
            for i in range(n_boxes):
                txt = data["text"][i].strip()
                if txt and icon_description.lower() in txt.lower():
                    x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
                    cx, cy = x + w // 2, y + h // 2
                    cx, cy = self._click_image_point(cx, cy, img)
                    self._log(f"Clicked icon text '{txt}' via Tesseract at ({cx}, {cy})")
                    return True, f"Clicked '{txt}' at ({cx}, {cy})."
        except Exception as e:
            self._log(f"Icon Tesseract scan skipped: {e}")

        # Method 2: Vision Analysis via analyze_screen (supports Gemini models + OpenRouter failover)
        question = (
            f"Screen dimensions are {width}x{height} pixels. "
            f"Locate the UI element, icon, or button that looks like or is labeled '{icon_description}'. "
            f"This may be a graphical icon (like WhatsApp logo, chat icon, extension button etc.). "
            f"Return ONLY pixel coordinates: x,y or JSON: {{\"found\": true, \"x\": integer_pixel_x, \"y\": integer_pixel_y}}"
        )
        ok, answer = self.analyze_screen(question, img=img)
        if ok and answer:
            coords = self._parse_coords(answer, width, height)
            if coords:
                cx, cy = self._click_image_point(coords[0], coords[1], img)
                self._log(f"Clicked icon '{icon_description}' via Vision at ({cx}, {cy})")
                return True, f"Clicked '{icon_description}' at ({cx}, {cy})."

        # Method 3: Fallback Windows UIA click with fast non-blocking timeout
        try:
            from automation_platform.automation.ui_automation import uia_engine
            if uia_engine.click(title=icon_description):
                return True, f"Clicked '{icon_description}' via UIA."
        except Exception:
            pass

        return False, f"Could not find or click icon '{icon_description}' on screen."

    # ── Gemini / OpenRouter Vision Analysis ─────────────────────────────────────
    def analyze_screen(self, question: str, region: tuple | None = None, img=None) -> tuple[bool, str]:
        """
        Analyze the screen using Gemini / OpenRouter Vision to answer a question or locate elements.
        Includes automatic multi-model failover across Gemini & OpenRouter APIs.
        """
        if img is None:
            if region:
                img = self.capture_region(*region)
            else:
                img = self.capture_full_screen()

        if img is None:
            return False, "Could not capture screen."

        gemini_keys = self._load_gemini_keys()
        openrouter_keys = self._load_openrouter_keys()
        gemini_models = self._gemini_models()
        sdk_available = False
        quota_exhausted = False

        # Method 1: google.genai SDK with multi-key & multi-model failover
        if gemini_keys:
            try:
                from google import genai
                sdk_available = True
                for key in gemini_keys:
                    try:
                        client = genai.Client(api_key=key, http_options={"timeout": 10000})
                        for model_name in gemini_models:
                            try:
                                response = client.models.generate_content(
                                    model=model_name,
                                    contents=[question, img]
                                )
                                if response and response.text:
                                    self._log(f"Gemini Vision analysis successful via SDK ({model_name}, key {key[:8]}...).")
                                    return True, response.text.strip()
                            except Exception as e_mod:
                                err_str = str(e_mod)
                                self._log(f"Gemini Vision SDK ({model_name}, key {key[:8]}...) note: {err_str[:80]}")
                                if "RESOURCE_EXHAUSTED" in err_str or "429" in err_str:
                                    quota_exhausted = True
                                    break
                        if quota_exhausted:
                            # Stop trying other models with this key. Continue to
                            # the next configured key because it may belong to a
                            # different project with an independent quota pool.
                            quota_exhausted = False
                            continue
                    except Exception as e_k:
                        self._log(f"genai client init error for key {key[:8]}...: {e_k}")
            except Exception as e:
                self._log(f"genai SDK vision init error: {e}")

        # Method 2: REST fallback. Use it only when the SDK is unavailable; doing
        # both for normal model/quota errors doubles traffic and latency.
        if gemini_keys and not sdk_available and not quota_exhausted:
            img_b64 = self._img_to_base64(img)
            for key in gemini_keys:
                for model_name in gemini_models:
                    try:
                        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                        payload = json.dumps({
                            "contents": [{
                                "parts": [
                                    {"text": question},
                                    {"inline_data": {"mime_type": "image/jpeg", "data": img_b64}}
                                ]
                            }],
                            "generationConfig": {"maxOutputTokens": 4096}
                        }).encode("utf-8")

                        req = urllib.request.Request(
                            url,
                            data=payload,
                            headers={
                                "Content-Type": "application/json",
                                "x-goog-api-key": key,
                            },
                            method="POST"
                        )
                        with urllib.request.urlopen(req, timeout=20) as resp:
                            result = json.loads(resp.read().decode("utf-8"))

                        answer = result["candidates"][0]["content"]["parts"][0]["text"]
                        self._log(f"REST Gemini Vision ({model_name}, key {key[:8]}...) successful.")
                        return True, answer.strip()
                    except Exception as e:
                        status, details = self._http_error_details(e)
                        self._log(f"REST Gemini Vision ({model_name}, key {key[:8]}...) failed: HTTP {status or 'error'} {details[:80]}")
                        if status == 429 or "RESOURCE_EXHAUSTED" in details:
                            quota_exhausted = True
                            break
                if quota_exhausted:
                    break

        # Method 3: OpenRouter Multimodal Vision Fallback with multi-key support
        if openrouter_keys:
            openrouter_models = [
                "openrouter/free",
                "nvidia/nemotron-nano-12b-v2-vl:free",
                "nvidia/llama-nemotron-embed-vl-1b-v2:free",
                "google/gemma-2-9b-it:free",
                "meta-llama/llama-3.2-11b-vision-instruct:free",
            ]
            img_b64 = self._img_to_base64(img)
            for or_key in openrouter_keys:
                key_blocked = False
                for or_model in openrouter_models:
                    if key_blocked:
                        break
                    try:
                        url = "https://openrouter.ai/api/v1/chat/completions"
                        payload = json.dumps({
                            "model": or_model,
                            "messages": [
                                {
                                    "role": "user",
                                    "content": [
                                        {"type": "text", "text": question},
                                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                                    ]
                                }
                            ]
                        }).encode("utf-8")
                        req = urllib.request.Request(
                            url,
                            data=payload,
                            headers={
                                "Content-Type": "application/json",
                                "Authorization": f"Bearer {or_key}"
                            },
                            method="POST"
                        )
                        with urllib.request.urlopen(req, timeout=20) as resp:
                            result = json.loads(resp.read().decode("utf-8"))
                        text_out = result["choices"][0]["message"]["content"]
                        self._log(f"OpenRouter Vision analysis successful ({or_model}).")
                        return True, text_out.strip()
                    except Exception as e:
                        err_str = str(e)
                        self._log(f"OpenRouter Vision ({or_model}) failed: {e}")
                        if "429" in err_str or "Too Many Requests" in err_str or "Rate limit" in err_str:
                            self._log(f"OpenRouter key {or_key[:10]}... rate limited (429), switching to next key...")
                            key_blocked = True
                            break

        # Method 4: LLM Router OpenRouter fallback
        try:
            from core.llm_router import llm_router
            res = llm_router.generate(f"Analyze screen image: {question}")
            if res and getattr(res, "success", False) and getattr(res, "text", ""):
                return True, res.text.strip()
        except Exception:
            pass

        # Method 5: Diagnostic only. Capturing an image is not successful vision
        # analysis and callers must not act on it as if the question was answered.
        if img:
            try:
                w, h = img.size
                return False, f"Image captured ({w}x{h}), but no vision provider answered the question."
            except Exception:
                pass

        return False, "Screen vision analysis failed across all providers."

    def read_code_on_screen(self) -> tuple[bool, str]:
        """Specifically extract code snippets visible on screen."""
        return self.analyze_screen(
            "Extract ALL code snippets visible on screen. Return only the code with proper "
            "formatting and language labels. If no code is visible, say 'No code found.'"
        )

    def describe_screen(self) -> tuple[bool, str]:
        """Get a natural language description of what's on screen."""
        return self.analyze_screen(
            "Describe what is visible on the screen in detail. Include: application names, "
            "open windows, visible text, UI elements, and any important information displayed."
        )

    def find_element_on_screen(self, element_description: str) -> tuple[bool, str]:
        """Find and describe the location of a UI element on screen."""
        return self.analyze_screen(
            f"Find the UI element described as: '{element_description}'. "
            f"Describe exactly where it is on screen (top/bottom/left/right, approximate position). "
            f"If not found, say 'Not found'."
        )

    # ── QR Code Scanner ─────────────────────────────────────────────────────────
    def scan_qr_code(self, region: tuple | None = None) -> tuple[bool, str]:
        """Scan QR code from screen or region."""
        img = self.capture_region(*region) if region else self.capture_full_screen()
        if img is None:
            return False, "Screen capture failed."

        # Try pyzbar first
        try:
            import importlib
            pyzbar_mod = importlib.import_module("pyzbar.pyzbar")
            decode = pyzbar_mod.decode
            decoded = decode(img)
            if decoded:
                data = decoded[0].data.decode("utf-8")
                self._log(f"QR Code found: {data}")
                return True, data
            return False, "No QR code detected."
        except ImportError:
            pass

        # Fallback to Gemini Vision
        ok, text = self.analyze_screen(
            "Is there a QR code visible on screen? If yes, what does it contain? "
            "If no QR code is visible, say 'No QR code found'.",
            img=img
        )
        return ok, text

    # ── Convenience ─────────────────────────────────────────────────────────────
    def read_screen_and_answer(self, user_question: str) -> tuple[bool, str]:
        """Take a screenshot and let Gemini answer the user's question about it."""
        full_q = (
            f"Looking at this screenshot of the user's desktop, answer this question: {user_question}"
        )
        return self.analyze_screen(full_q)

    def capture_and_save(self, tag: str = "capture", region: tuple | None = None) -> str:
        """Capture screen/region and save to disk. Returns file path."""
        img = self.capture_region(*region) if region else self.capture_full_screen()
        return self.save_screenshot(img, tag)


# Singleton
screen_vision_ocr = ScreenVisionOCR()
