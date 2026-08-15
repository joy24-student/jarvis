"""
JARVIS Supreme Orchestrator v7 - Web AI Image Generator Engine
==============================================================
Navigates autonomously to ChatGPT / Gemini / AI Studio using browser automation,
types the user's image prompt, waits for generation, extracts and downloads the
generated image, saves locally, and dispatches to Telegram / Mobile Remote Hub.

Usage:
    media_generator.generate_image("a neon cyberpunk city at night")
    media_generator.generate_with_chatgpt("a photorealistic dragon")
    media_generator.generate_with_gemini("an abstract watercolor portrait")
    media_generator.generate_with_ai_studio("a futuristic space station")
"""
from __future__ import annotations
import base64
import io
import json
import os
import time
import urllib.request
import urllib.parse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
IMAGES_DIR = BASE_DIR / "config" / "generated_images"

# Browser automation targets
CHATGPT_IMAGE_URL = "https://chatgpt.com/?model=gpt-image-1"
GEMINI_URL = "https://gemini.google.com/"
AI_STUDIO_URL = "https://aistudio.google.com/app/prompts/new_chat"


class WebAIImageGenerator:
    """
    Web-based AI Image Generation Engine.
    Launches browser, navigates to ChatGPT/Gemini/AI Studio,
    submits image prompt, waits, and extracts generated image.
    """

    def __init__(self):
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    def _load_config(self) -> dict:
        try:
            return json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _log(self, msg: str):
        print(f"[WebAIImageGenerator] {msg}")

    def _save_image_bytes(self, img_bytes: bytes, prompt_snippet: str, extension: str = "png") -> str:
        """Save image bytes to disk. Returns file path."""
        ts = time.strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in prompt_snippet[:30]).strip()
        filename = f"{safe_name}_{ts}.{extension}"
        save_path = IMAGES_DIR / filename
        save_path.write_bytes(img_bytes)
        self._log(f"Saved image: {save_path}")
        return str(save_path)

    def _save_image_base64(self, b64_data: str, prompt_snippet: str, extension: str = "png") -> str:
        """Save a base64 image string to disk."""
        img_bytes = base64.b64decode(b64_data)
        return self._save_image_bytes(img_bytes, prompt_snippet, extension)

    def _send_image_to_telegram(self, image_path: str, caption: str = "") -> bool:
        """Send the generated image to the user via Telegram."""
        try:
            from actions.telegram_bot import telegram_bot
            if not (telegram_bot.token and telegram_bot.chat_id):
                return False
            img_bytes = Path(image_path).read_bytes()
            telegram_bot.send_photo(img_bytes, caption=caption or f"Generated Image: {Path(image_path).name}")
            self._log("Sent image to Telegram.")
            return True
        except Exception as e:
            self._log(f"Telegram send failed: {e}")
            return False

    # ── Primary: Selenium/ChromeDriver Browser Automation ───────────────────────
    def _get_webdriver(self):
        """Create a Selenium Chrome WebDriver. Returns driver or None."""
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service
            opts = Options()
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-dev-shm-usage")
            opts.add_argument("--start-maximized")
            # Do NOT use headless - user needs to be logged in to ChatGPT/Gemini
            driver = webdriver.Chrome(options=opts)
            return driver
        except ImportError:
            self._log("selenium not installed.")
            return None
        except Exception as e:
            self._log(f"WebDriver init failed: {e}")
            return None

    def generate_with_chatgpt(self, prompt: str) -> tuple[bool, str, str]:
        """
        Navigate to ChatGPT, type image prompt, wait for generation,
        extract image, save, and send to Telegram.
        Returns (success, image_path, message).
        """
        self._log(f"Generating image via ChatGPT: '{prompt[:60]}'")
        driver = self._get_webdriver()
        if not driver:
            return False, "", "Selenium WebDriver not available."

        try:
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.webdriver.common.keys import Keys

            driver.get(CHATGPT_IMAGE_URL)
            self._log("Navigated to ChatGPT")
            wait = WebDriverWait(driver, 30)

            # Wait for chat input box
            input_box = wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "textarea[placeholder], div[contenteditable='true'][id*='prompt']")
                )
            )
            image_instruction = f"Generate an image: {prompt}"
            input_box.click()
            input_box.send_keys(image_instruction)
            time.sleep(0.5)
            input_box.send_keys(Keys.RETURN)
            self._log("Prompt submitted to ChatGPT, waiting for image generation...")

            # Wait for image to appear (up to 90 seconds for image generation)
            time.sleep(5)
            image_element = None
            for _ in range(30):  # Poll every 3 seconds for up to 90 seconds
                try:
                    imgs = driver.find_elements(By.CSS_SELECTOR, "img[src*='oaiusercontent'], img[alt*='Generated'], .generated-image img")
                    if imgs:
                        image_element = imgs[-1]
                        break
                    # Also check for canvas
                    canvases = driver.find_elements(By.CSS_SELECTOR, "canvas")
                    if canvases:
                        image_element = canvases[-1]
                        break
                except Exception:
                    pass
                time.sleep(3)

            if image_element:
                src = image_element.get_attribute("src") or ""
                if src.startswith("http"):
                    # Download the image
                    with urllib.request.urlopen(src, timeout=30) as resp:
                        img_bytes = resp.read()
                    save_path = self._save_image_bytes(img_bytes, prompt, "png")
                    driver.quit()
                    self._send_image_to_telegram(save_path, f"ChatGPT Generated: {prompt[:80]}")
                    return True, save_path, f"Image generated via ChatGPT and saved to {save_path}"
                elif src.startswith("data:image"):
                    b64 = src.split(",", 1)[1]
                    save_path = self._save_image_base64(b64, prompt, "png")
                    driver.quit()
                    self._send_image_to_telegram(save_path, f"ChatGPT Generated: {prompt[:80]}")
                    return True, save_path, f"Image generated via ChatGPT and saved to {save_path}"

            driver.quit()
            return False, "", "Image not found after generation timeout."

        except Exception as e:
            try:
                driver.quit()
            except Exception:
                pass
            self._log(f"ChatGPT generation error: {e}")
            return False, "", f"ChatGPT generation failed: {e}"

    def generate_with_gemini(self, prompt: str) -> tuple[bool, str, str]:
        """
        Navigate to Gemini, type image prompt, wait for generation,
        extract image, save, and send to Telegram.
        Returns (success, image_path, message).
        """
        self._log(f"Generating image via Gemini: '{prompt[:60]}'")
        driver = self._get_webdriver()
        if not driver:
            return False, "", "Selenium WebDriver not available."

        try:
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.webdriver.common.keys import Keys

            driver.get(GEMINI_URL)
            self._log("Navigated to Gemini")
            wait = WebDriverWait(driver, 30)

            # Wait for input
            input_box = wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div[contenteditable='true'], textarea.input-area, rich-textarea")
                )
            )
            image_instruction = f"Generate an image of: {prompt}"
            input_box.click()
            input_box.send_keys(image_instruction)
            time.sleep(0.5)
            input_box.send_keys(Keys.RETURN)
            self._log("Prompt submitted to Gemini, waiting for image...")

            # Wait for generated image (up to 90 seconds)
            time.sleep(5)
            image_element = None
            for _ in range(30):
                try:
                    imgs = driver.find_elements(By.CSS_SELECTOR, ".response-container img, .message-content img, img[alt*='Generated']")
                    if imgs:
                        image_element = imgs[-1]
                        break
                except Exception:
                    pass
                time.sleep(3)

            if image_element:
                src = image_element.get_attribute("src") or ""
                if src.startswith("http"):
                    with urllib.request.urlopen(src, timeout=30) as resp:
                        img_bytes = resp.read()
                    save_path = self._save_image_bytes(img_bytes, prompt, "png")
                    driver.quit()
                    self._send_image_to_telegram(save_path, f"Gemini Generated: {prompt[:80]}")
                    return True, save_path, f"Image generated via Gemini and saved to {save_path}"
                elif src.startswith("data:image"):
                    b64 = src.split(",", 1)[1]
                    save_path = self._save_image_base64(b64, prompt, "png")
                    driver.quit()
                    self._send_image_to_telegram(save_path, f"Gemini Generated: {prompt[:80]}")
                    return True, save_path, f"Image generated via Gemini and saved to {save_path}"

            driver.quit()
            return False, "", "Image not found after Gemini generation timeout."

        except Exception as e:
            try:
                driver.quit()
            except Exception:
                pass
            self._log(f"Gemini generation error: {e}")
            return False, "", f"Gemini generation failed: {e}"

    def generate_with_ai_studio(self, prompt: str) -> tuple[bool, str, str]:
        """
        Navigate to AI Studio, type image prompt, extract generated image.
        Returns (success, image_path, message).
        """
        self._log(f"Generating image via AI Studio: '{prompt[:60]}'")
        driver = self._get_webdriver()
        if not driver:
            return False, "", "Selenium WebDriver not available."

        try:
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.webdriver.common.keys import Keys

            driver.get(AI_STUDIO_URL)
            self._log("Navigated to AI Studio")
            wait = WebDriverWait(driver, 30)

            input_box = wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "textarea, div[contenteditable='true']")
                )
            )
            image_instruction = f"Generate an image: {prompt}"
            input_box.click()
            input_box.send_keys(image_instruction)
            time.sleep(0.5)
            input_box.send_keys(Keys.RETURN)
            self._log("Prompt submitted to AI Studio, waiting for generation...")

            time.sleep(8)
            image_element = None
            for _ in range(30):
                try:
                    imgs = driver.find_elements(By.CSS_SELECTOR, ".response img, .output-image img, img[src*='generated']")
                    if imgs:
                        image_element = imgs[-1]
                        break
                except Exception:
                    pass
                time.sleep(3)

            if image_element:
                src = image_element.get_attribute("src") or ""
                if src.startswith("data:image"):
                    b64 = src.split(",", 1)[1]
                    save_path = self._save_image_base64(b64, prompt, "png")
                    driver.quit()
                    self._send_image_to_telegram(save_path, f"AI Studio Generated: {prompt[:80]}")
                    return True, save_path, f"Image generated via AI Studio and saved to {save_path}"

            driver.quit()
            return False, "", "Image not found after AI Studio generation timeout."

        except Exception as e:
            try:
                driver.quit()
            except Exception:
                pass
            self._log(f"AI Studio generation error: {e}")
            return False, "", f"AI Studio generation failed: {e}"

    def generate_image(self, prompt: str, preferred_service: str = "chatgpt") -> tuple[bool, str, str]:
        """
        Smart image generator - tries preferred service first, with fallbacks.
        preferred_service: 'chatgpt', 'gemini', or 'ai_studio'
        Returns (success, image_path, message).
        """
        self._log(f"Generating image with preferred={preferred_service}: '{prompt[:60]}'")

        # Build service priority list
        services = {
            "chatgpt": self.generate_with_chatgpt,
            "gemini": self.generate_with_gemini,
            "ai_studio": self.generate_with_ai_studio,
        }
        order = [preferred_service] + [k for k in services if k != preferred_service]

        for service_name in order:
            fn = services.get(service_name)
            if fn:
                ok, path, msg = fn(prompt)
                if ok:
                    self._log(f"Success via {service_name}: {path}")
                    return ok, path, msg
                self._log(f"{service_name} failed, trying next...")

        return False, "", "All image generation services failed."

    # ── Convenience: Open browser for user to see ───────────────────────────────
    def open_image_service(self, service: str = "chatgpt") -> tuple[bool, str]:
        """Open the image generation service in browser without automation."""
        urls = {
            "chatgpt": CHATGPT_IMAGE_URL,
            "gemini": GEMINI_URL,
            "ai_studio": AI_STUDIO_URL,
        }
        url = urls.get(service.lower(), CHATGPT_IMAGE_URL)
        try:
            import webbrowser
            webbrowser.open(url)
            return True, f"Opened {service} in browser: {url}"
        except Exception as e:
            return False, f"Failed to open browser: {e}"

    def list_generated_images(self) -> list[dict]:
        """List all locally generated images."""
        images = []
        for f in sorted(IMAGES_DIR.glob("*"), key=lambda x: x.stat().st_mtime, reverse=True):
            if f.suffix.lower() in [".png", ".jpg", ".jpeg", ".webp"]:
                images.append({
                    "filename": f.name,
                    "path": str(f),
                    "size_kb": round(f.stat().st_size / 1024, 1),
                    "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f.stat().st_mtime)),
                })
        return images


# Singleton
media_generator = WebAIImageGenerator()
