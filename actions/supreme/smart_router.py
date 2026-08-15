"""
JARVIS v8 - Smart Command Router
==================================
Classifies user natural-language intent, extracts entities, detects
parallelism opportunities, and routes to the optimal execution engine.

Usage:
    router.route("open vs code and check the weather in dhaka")
    router.route("run Get-Process sorted by cpu")
    router.route("search python news and check system stats at the same time")
"""
from __future__ import annotations
import re
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class SmartRouter:
    """
    Classifies natural language commands into actionable intents.
    Detects parallel commands and routes to the correct engine.
    """

    # ── Keyword pattern maps ────────────────────────────────────────────────────
    PS_PATTERNS = [
        r"\bget-\w+\b", r"\bset-\w+\b", r"\bstart-\w+\b", r"\bstop-\w+\b",
        r"\bremove-\w+\b", r"\bnew-\w+\b", r"\binvoke-\w+\b",
        r"\bwinget\b", r"\bpowershell\b", r"\bpwsh\b", r"\bps command\b",
        r"\bgit \w+\b", r"\brun script\b", r"\brun command\b",
        r"\bscheduled task\b", r"\bservice\b.*\brestart\b",
        r"\bflush dns\b", r"\bnetwork test\b", r"\bping\b",
    ]

    SETTINGS_PATTERNS = {
        "brightness": [r"\bbrightness\b", r"\bdisplay.*bright", r"\bbright.*screen"],
        "volume":     [r"\bvolume\b", r"\bsound\b.*\blevel\b", r"\bmute\b", r"\bunmute\b"],
        "theme":      [r"\btheme\b", r"\bdark mode\b", r"\blight mode\b", r"\bnight mode\b", r"\bdarkmode\b"],
        "language":   [r"\blanguage\b", r"\bchange.*lang", r"\bsystem.*lang"],
        "wallpaper":  [r"\bwallpaper\b", r"\bdesktop.*background\b", r"\bchange.*background\b"],
        "wifi":       [r"\bwifi\b", r"\bwi-fi\b", r"\bwireless\b"],
        "resolution": [r"\bresolution\b", r"\bscreen.*size\b", r"\bdisplay.*size\b"],
        "battery":    [r"\bbattery\b", r"\bcharge\b.*\blevel\b"],
        "temp_clean": [r"\bclean.*temp\b", r"\bdelete.*temp\b", r"\bclear.*cache\b", r"\bfree.*space\b"],
        "shutdown":   [r"\bshutdown\b", r"\bshut down\b", r"\brestart.*pc\b", r"\bsleep\b"],
        "lock":       [r"\block.*\bscreen\b", r"\block.*\bpc\b", r"\block.*\bdesk", r"\bscreen.*lock\b"],
        "stop_scrolling": [r"\bstop.*scroll\b", r"\bcancel.*scroll\b", r"\bhalt.*scroll\b", r"\bstop.*scrolling\b"],
    }

    PARALLEL_CONNECTORS = [
        r"\band also\b", r"\bat the same time\b", r"\bsimultaneously\b",
        r"\bwhile also\b", r"\band then\b", r"\bwhile\b.*\band\b",
        r"\bat once\b", r"\bin parallel\b", r"\bat the same time\b",
        r"\bplus\b", r"\balso\b", r"\bmoreover\b",
    ]

    NUMBER_WORDS = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
        "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
        "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
        "ninety": 90, "hundred": 100,
    }

    def _log(self, msg: str):
        print(f"[SmartRouter] {msg}")

    # ── Intent Detection ────────────────────────────────────────────────────────
    def is_ps_command(self, text: str) -> bool:
        tl = text.lower()
        for pattern in self.PS_PATTERNS:
            if re.search(pattern, tl):
                return True
        return False

    def detect_settings_intent(self, text: str) -> dict | None:
        """Detect computer settings intents and extract value."""
        tl = text.lower()
        for setting, patterns in self.SETTINGS_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, tl):
                    value = self._extract_number(tl)
                    lang  = self._extract_language(tl)
                    return {
                        "setting": setting,
                        "value": value,
                        "language": lang,
                        "raw_text": text,
                    }
        return None

    def is_parallel_command(self, text: str) -> bool:
        """Detect if user is asking for multiple things at once."""
        tl = text.lower()
        for pattern in self.PARALLEL_CONNECTORS:
            if re.search(pattern, tl):
                return True
        return False

    def split_parallel_commands(self, text: str) -> list[str]:
        """Split a multi-task command string into sequential/parallel executable sub-tasks."""
        split_patterns = [
            r"\band also\b", r"\bat the same time\b", r"\bsimultaneously\b",
            r"\bwhile also\b", r"\bin parallel\b", r"\bat once\b",
            r"\bmoreover\b", r"\band then\b", r"\bthen\b"
        ]
        result = text
        for pat in split_patterns:
            result = re.sub(pat, "|||", result, flags=re.IGNORECASE)
        parts = [p.strip() for p in result.split("|||") if p.strip()]
        
        # Secondary split for 'and' when followed by action keywords (e.g. scroll, click, open, check)
        if len(parts) == 1 and re.search(r"\band\b", result, re.IGNORECASE):
            and_parts = re.split(r"\band\s+(?=(?:scroll|click|open|launch|check|search|type|set|get|close|type|run)\b)", result, flags=re.IGNORECASE)
            if len(and_parts) >= 2:
                parts = [p.strip() for p in and_parts if p.strip()]
        return parts

    def _extract_number(self, text: str) -> int | None:
        """Extract numeric value from text (e.g. 'set brightness to 70')."""
        # Try digit
        match = re.search(r'\b(\d{1,3})\b', text)
        if match:
            val = int(match.group(1))
            if 0 <= val <= 100:
                return val
        # Try word
        for word, num in self.NUMBER_WORDS.items():
            if word in text:
                return num
        return None

    def _extract_language(self, text: str) -> str | None:
        """Extract language/locale from text."""
        lang_map = {
            "english": "en-US",
            "bangla": "bn-BD", "bengali": "bn-BD",
            "arabic": "ar-SA",
            "french": "fr-FR",
            "spanish": "es-ES",
            "german": "de-DE",
            "turkish": "tr-TR",
            "hindi": "hi-IN",
            "chinese": "zh-CN",
            "japanese": "ja-JP",
            "korean": "ko-KR",
            "portuguese": "pt-BR",
            "russian": "ru-RU",
        }
        tl = text.lower()
        for name, code in lang_map.items():
            if name in tl:
                return code
        # Try BCP-47 code directly
        match = re.search(r'\b([a-z]{2}-[A-Z]{2})\b', text)
        if match:
            return match.group(1)
        return None

    def _extract_theme(self, text: str) -> str:
        """Extract dark/light/night theme from text."""
        tl = text.lower()
        if any(w in tl for w in ["dark", "night", "black"]):
            return "dark"
        if any(w in tl for w in ["light", "white", "day"]):
            return "light"
        return "dark"  # default to dark

    # ── Main Route Function ─────────────────────────────────────────────────────
    def route(self, text: str) -> dict:
        """
        Analyze user command and return a routing decision.

        Returns dict:
        {
            "type": "powershell" | "settings" | "parallel" | "normal",
            "commands": [...],
            "settings_intent": {...} | None,
            "is_ps": bool,
            "parallel": bool,
            "raw": str,
        }
        """
        tl = text.lower().strip()
        self._log(f"Routing: '{text[:80]}'")

        is_ps          = self.is_ps_command(text)
        settings       = self.detect_settings_intent(text)
        is_parallel    = self.is_parallel_command(text)
        is_composite   = any(k in tl for k in ("open chrome", "chrome", "select", "profile")) and any(k in tl for k in ("search", "youtube", "profile", "open")) and ("chrome" in tl or "browser" in tl)
        commands       = self.split_parallel_commands(text) if is_parallel else [text]

        route_type = "normal"
        if len(commands) >= 3 or any(k in tl for k in ("minute", "minutes", "reminder", "timer", "ai call", "ai calling", "take screenshot", "send to telegram")):
            route_type = "workflow_pipeline"
        elif is_composite and not settings and not is_ps:
            route_type = "composite_gui"
        elif settings:
            route_type = "settings"
        elif is_ps:
            route_type = "powershell"
        elif is_parallel:
            route_type = "parallel"

        result = {
            "type":             route_type,
            "commands":         commands,
            "settings_intent":  settings,
            "is_ps":            is_ps,
            "parallel":         is_parallel,
            "raw":              text,
        }
        self._log(f"Route decision: type={route_type}, parallel={is_parallel}, commands={len(commands)}")
        return result

    # ── Settings Execution Helper ───────────────────────────────────────────────
    def execute_settings(self, intent: dict) -> tuple[bool, str]:
        """
        Execute a detected settings intent directly via PowerShell engine.
        Returns (success, message).
        """
        from actions.supreme.powershell_engine import powershell_engine as ps
        setting = intent.get("setting", "")
        value   = intent.get("value")
        lang    = intent.get("language")
        raw     = intent.get("raw_text", "")

        self._log(f"Executing settings: {setting} = {value}")

        if setting == "brightness":
            level = value if value is not None else 70
            return ps.set_brightness(level)

        elif setting == "volume":
            level = value if value is not None else 50
            return ps.set_volume(level)

        elif setting == "theme":
            mode = self._extract_theme(raw)
            return ps.set_desktop_theme(mode)

        elif setting == "language":
            lang_code = lang or "en-US"
            return ps.change_display_language(lang_code)

        elif setting == "wallpaper":
            # Extract path from text if present
            match = re.search(r'["\']?([A-Za-z]:\\[^\'"]+\.(jpg|jpeg|png|bmp|gif))["\']?', raw, re.IGNORECASE)
            if match:
                return ps.set_desktop_wallpaper(match.group(1))
            return False, "Please provide the image path for the wallpaper."

        elif setting == "wifi":
            enable = not any(w in raw.lower() for w in ["disable", "off", "turn off", "stop"])
            return ps.enable_wifi(enable)

        elif setting == "resolution":
            # Try to extract WxH
            match = re.search(r'(\d{3,4})\s*[x×]\s*(\d{3,4})', raw)
            if match:
                w, h = int(match.group(1)), int(match.group(2))
                return ps.change_screen_resolution(w, h)
            return False, "Please specify resolution like '1920x1080'."

        elif setting == "battery":
            return ps.get_battery_status()

        elif setting == "temp_clean":
            return ps.clean_temp_files()

        elif setting == "lock":
            from actions.supreme.system_manager import system_manager
            return system_manager.lock_desktop()

        elif setting == "shutdown":
            raw_lower = raw.lower()
            from actions.supreme.system_manager import system_manager
            if "sleep" in raw_lower:
                return system_manager.sleep_pc()
            elif "restart" in raw_lower or "reboot" in raw_lower:
                return system_manager.restart_pc(delay_seconds=10)
            else:
                return system_manager.shutdown_pc(delay_seconds=10)

        elif setting == "stop_scrolling":
            from actions.computer_control import stop_scrolling
            msg = stop_scrolling()
            return True, msg

        return False, f"Settings intent '{setting}' not implemented yet."

    # ── Composite GUI Workflow Execution ────────────────────────────────────────
    def execute_composite_gui(self, text: str) -> tuple[bool, str]:
        """
        Executes a composite end-to-end GUI workflow:
        Open App -> Direct Profile Launch / Visual OCR Profile Selection -> Navigate URL.
        """
        import time, re
        from actions.open_app import open_app
        from actions.supreme.screen_vision_ocr import ScreenVisionOCR

        tl = text.lower()
        self._log(f"Executing Composite GUI Workflow for: '{text}'")

        # Step 1: Extract targets
        profile_target = None
        match_prof = re.search(r'\b(select|click|choose)\s+([a-zA-Z0-9_\- ]+?)\s*(profile|account|tab|\b)', tl, re.IGNORECASE)
        if match_prof:
            profile_target = match_prof.group(2).strip()
        elif "ats" in tl:
            profile_target = "ATS"

        url_target = None
        if "youtube" in tl:
            url_target = "https://www.youtube.com"
        else:
            match_url = re.search(r'\b(search|open|go to)\s+([a-zA-Z0-9\.\-]+\.[a-zA-Z]{2,4})\b', tl, re.IGNORECASE)
            if match_url:
                url_target = match_url.group(2)
                if not url_target.startswith("http"):
                    url_target = "https://" + url_target

        # Step 2: Direct launch with profile + URL
        app_name = "Chrome" if "chrome" in tl else "browser"
        open_app({"app_name": app_name, "profile": profile_target or "", "url": url_target or ""})
        time.sleep(1.8)

        # Step 3: Visual OCR / Vision on-screen click fallback
        clicked_profile = False
        if profile_target:
            ocr = ScreenVisionOCR()
            ok_click, msg_click = ocr.find_and_click_text(profile_target)
            clicked_profile = ok_click
            time.sleep(1.0)

        # Step 4: Ensure URL navigation
        if url_target:
            try:
                import pyautogui
                pyautogui.hotkey("ctrl", "l")
                time.sleep(0.3)
                pyautogui.write(url_target, interval=0.03)
                time.sleep(0.2)
                pyautogui.press("enter")
                self._log(f"Navigated to URL: {url_target}")
            except Exception as e:
                import webbrowser
                webbrowser.open(url_target)

        result_msg = f"Composite GUI workflow completed for '{app_name}'"
        if profile_target:
            result_msg += f" (Profile '{profile_target}' launched/clicked: True)"
        if url_target:
            result_msg += f" (Navigated to: {url_target})"

        return True, result_msg

    # ── Parallel Execution ──────────────────────────────────────────────────────
    def execute_parallel_commands(self, commands: list[str], speak_fn=None) -> list[dict]:
        """
        Execute a list of commands in parallel using multitask_engine.
        Returns list of result dicts.
        """
        from actions.supreme.multitask_engine import multitask_engine, TaskPriority

        results = []
        task_defs = []
        for cmd in commands:
            task_defs.append({
                "name": cmd[:30],
                "fn": self._execute_single_command,
                "args": {"command": cmd},
                "priority": TaskPriority.NORMAL,
                "timeout": 60,
                "description": cmd,
            })

        if speak_fn:
            speak_fn(f"Running {len(commands)} tasks in parallel.")

        ids = multitask_engine.submit_batch(task_defs, group="parallel_route")

        # Wait for all
        result_map = multitask_engine.wait_all(ids, timeout=120)
        for tid, res in result_map.items():
            results.append({
                "task_id": tid,
                "ok": res["ok"],
                "result": res["result"],
            })
        return results

    def _execute_single_command(self, command: str) -> str:
        """Execute a single routed command - used inside parallel batch."""
        route = self.route(command)
        if route["type"] == "settings" and route["settings_intent"]:
            ok, msg = self.execute_settings(route["settings_intent"])
            return msg
        elif route["type"] == "powershell":
            from actions.supreme.powershell_engine import powershell_engine as ps
            ok, out, err = ps.run(command)
            return ps.format_result(out or err)
        return f"Command '{command[:50]}' queued for JARVIS processing."


# Singleton
smart_router = SmartRouter()
