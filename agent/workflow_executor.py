"""
workflow_executor.py
====================
JARVIS Advanced Multi-Step Workflow Executor
Handles long sequential workflows: open browser, scroll for hours,
scan screen, click icons, read text, save to notepad — all chained.
"""
from __future__ import annotations

import time
import re
import threading
import json
from pathlib import Path
from typing import Callable

BASE_DIR = Path(__file__).resolve().parent.parent


class WorkflowStep:
    """Represents a single step in a workflow with its result."""
    def __init__(self, step_num: int, tool: str, description: str, params: dict):
        self.step_num   = step_num
        self.tool       = tool
        self.description = description
        self.params     = params
        self.result     = None
        self.ok         = False


class WorkflowExecutor:
    """
    Executes multi-step workflows with full context passing.
    Previous step results are available to subsequent steps.
    Supports: screen scan, icon click, text extraction, auto-scroll,
              timed waits, browser navigation, file saving, etc.
    """

    def __init__(self):
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def execute_workflow(
        self,
        steps: list[dict],
        speak: Callable | None = None,
        player=None,
    ) -> str:
        """Execute a list of workflow steps sequentially with full context passing."""
        self._cancel.clear()
        context: dict[int, str] = {}  # step_num -> result text
        all_results = []

        total = len(steps)
        print(f"\n[Workflow] Starting {total}-step workflow")
        if speak:
            speak(f"Starting {total}-step workflow, sir.")

        for i, step_def in enumerate(steps):
            if self._cancel.is_set():
                if speak:
                    speak("Workflow cancelled, sir.")
                return "Workflow cancelled."

            step_num = i + 1
            tool     = step_def.get("tool", "")
            desc     = step_def.get("description", "")
            params   = dict(step_def.get("parameters", step_def.get("params", {})))

            # Context injection: substitute {step_N} placeholders in params
            params = self._inject_context(params, context)

            print(f"\n[Workflow] Step {step_num}/{total}: [{tool}] {desc}")
            if speak and i > 0:  # Don't announce every step verbally, just log
                pass

            try:
                result = self._execute_step(tool, params, context, speak, player)
                from agent.executor import _result_indicates_failure
                if _result_indicates_failure(result):
                    raise RuntimeError(str(result))
                context[step_num] = result or ""
                all_results.append(f"Step {step_num} ({tool}): OK — {str(result)[:80]}")
                print(f"[Workflow] Step {step_num} OK: {str(result)[:100]}")

            except Exception as e:
                err = str(e)
                print(f"[Workflow] Step {step_num} FAILED: {err}")
                all_results.append(f"Step {step_num} ({tool}): FAILED — {err}")
                # Non-critical steps: continue; critical steps: stop
                if step_def.get("critical", False):
                    if speak:
                        speak(f"Workflow stopped at step {step_num}, sir. {err}")
                    return f"Workflow stopped at step {step_num}: {err}"

        summary = f"Workflow complete, sir. {total} steps done."
        if speak:
            speak(summary)
        return summary

    def _inject_context(self, params: dict, context: dict) -> dict:
        """Replace {step_N} placeholders in string params with prior results."""
        result = {}
        for k, v in params.items():
            if isinstance(v, str):
                for step_n, step_result in context.items():
                    placeholder = f"{{step_{step_n}}}"
                    if placeholder in v:
                        v = v.replace(placeholder, str(step_result))
            result[k] = v
        return result

    def _execute_step(
        self,
        tool: str,
        params: dict,
        context: dict,
        speak: Callable | None,
        player,
    ) -> str:
        """Route a single workflow step to the appropriate executor."""

        # ── Browser Control ─────────────────────────────────────────────────
        if tool == "browser_control":
            from actions.browser_control import browser_control
            return browser_control(parameters=params, player=player) or "Done."

        # ── Open App ────────────────────────────────────────────────────────
        elif tool == "open_app":
            from actions.open_app import open_app
            result = open_app(parameters=params, player=player) or "Done."
            time.sleep(float(params.get("wait_after", 2.0)))
            return result

        # ── Vision Click (find & click text/icon/tab on screen) ─────────────
        elif tool == "vision_click":
            target = params.get("target", "")
            mode   = params.get("mode", "auto").lower()
            if mode == "tab":
                from actions.supreme.screen_vision_ocr import ScreenVisionOCR
                ocr = ScreenVisionOCR()
                ok, msg = ocr.find_browser_tab(target)
            elif mode == "icon":
                from actions.supreme.screen_vision_ocr import ScreenVisionOCR
                ocr = ScreenVisionOCR()
                ok, msg = ocr.find_and_click_icon(target)
            else:
                from actions.vision.manager import vision_manager
                result = vision_manager.click_element(target, profile=params.get("profile", "fast"))
                ok = result.success
                msg = result.error or f"Clicked '{target}' using the unified vision pipeline."
            time.sleep(float(params.get("wait_after", 1.0)))
            if not ok:
                raise RuntimeError(f"Could not find/click '{target}': {msg}")
            return msg

        # ── Screen Scan / OCR / Read Screen ─────────────────────────────────
        elif tool in ("screen_scan", "screen_read", "ocr"):
            from actions.supreme.screen_vision_ocr import ScreenVisionOCR
            ocr      = ScreenVisionOCR()
            question = params.get("question", params.get("text",
                "Extract all visible text and describe what you see on screen."))
            region   = params.get("region", None)
            if region:
                ok, text = ocr.analyze_screen(question, region=tuple(region))
            else:
                ok, text = ocr.analyze_screen(question)
            return text if ok else f"Screen scan failed: {text}"

        elif tool == "advanced_vision":
            import json
            from actions.vision.manager import vision_manager
            capabilities = params.get("capabilities") or ["objects", "faces", "activities", "ocr"]
            result = vision_manager.analyze_advanced(capabilities=capabilities, calibration=params.get("calibration"))
            if not result.get("success"):
                raise RuntimeError(result.get("error", "Advanced vision failed"))
            summary = {"capabilities": result.get("capabilities", []), "screen_origin": result.get("screen_origin")}
            for key in ("objects", "faces", "activities", "text"):
                if key in result:
                    summary[key] = len(result[key])
            if "segmentation" in result:
                summary["segmentation"] = {k: v for k, v in result["segmentation"].items() if k != "mask"}
            if "depth" in result:
                summary["depth"] = {k: v for k, v in result["depth"].items() if k not in ("depth_map", "disparity")}
            return json.dumps(summary, default=str)

        # ── Screen Find & Click (find text + click) ──────────────────────────
        elif tool == "screen_find_click":
            from actions.vision.manager import vision_manager
            target = params.get("target", "")
            result = vision_manager.click_element(target, profile=params.get("profile", "fast"))
            ok, msg = result.success, (result.error or f"Clicked '{target}'.")
            time.sleep(float(params.get("wait_after", 1.0)))
            if not ok:
                raise RuntimeError(f"Could not find '{target}' on screen")
            return msg

        # ── Auto Scroll (timed) ──────────────────────────────────────────────
        elif tool == "auto_scroll":
            return self._auto_scroll(params, speak)

        # ── Wait / Sleep ─────────────────────────────────────────────────────
        elif tool == "wait":
            duration = float(params.get("duration", params.get("seconds", 2)))
            unit     = params.get("unit", "seconds").lower()
            if "minute" in unit or "min" in unit:
                duration *= 60
            elif "hour" in unit:
                duration *= 3600
            msg = f"Waiting {duration:.0f} seconds..."
            print(f"[Workflow] {msg}")
            # Sleep in small chunks so cancel works
            end = time.time() + duration
            while time.time() < end:
                if self._cancel.is_set():
                    return "Wait cancelled."
                time.sleep(min(1.0, end - time.time()))
            return f"Waited {duration:.0f} seconds."

        # ── File Operations ──────────────────────────────────────────────────
        elif tool == "file_controller":
            from actions.file_controller import file_controller
            # Context injection for content field
            content = params.get("content", "")
            if not content or content.startswith("{step_"):
                # Pull from most recent useful context
                for step_n in sorted(context.keys(), reverse=True):
                    val = context.get(step_n, "")
                    if val and len(val) > 30 and val not in ("Done.", ""):
                        params["content"] = val
                        break
            return file_controller(parameters=params, player=player) or "Done."

        # ── Save To Notepad (shortcut) ───────────────────────────────────────
        elif tool == "save_to_notepad":
            content  = params.get("content", "")
            filename = params.get("name", params.get("filename", "jarvis_notes.txt"))
            if not content:
                # Pull from last screen scan
                for step_n in sorted(context.keys(), reverse=True):
                    val = context.get(step_n, "")
                    if val and len(val) > 20:
                        content = val
                        break
            from actions.file_controller import file_controller
            result = file_controller(parameters={
                "action":  "write",
                "path":    "desktop",
                "name":    filename,
                "content": content,
            }, player=player)
            # Open in notepad
            import subprocess
            from pathlib import Path
            desktop = Path.home() / "Desktop" / filename
            try:
                subprocess.Popen(["notepad.exe", str(desktop)])
            except Exception:
                pass
            return f"Saved to Desktop/{filename} and opened in Notepad."

        # ── Computer Control (type, click, hotkey, scroll) ───────────────────
        elif tool == "computer_control":
            from actions.computer_control import computer_control
            return computer_control(parameters=params, player=player) or "Done."

        # ── PowerShell ───────────────────────────────────────────────────────
        elif tool == "powershell":
            from actions.supreme.powershell_engine import powershell_engine as ps
            script = params.get("script", params.get("command", ""))
            ok, out, err = ps.run(script)
            return ps.format_result(out) if ok else f"PS error: {err}"

        # ── YouTube ──────────────────────────────────────────────────────────
        elif tool == "youtube_video":
            from actions.youtube_video import youtube_video
            return youtube_video(parameters=params, player=player, speak=speak) or "Done."

        # ── Send Message ─────────────────────────────────────────────────────
        elif tool == "send_message":
            from actions.send_message import send_message
            return send_message(parameters=params, player=player) or "Done."

        # ── Web Search ───────────────────────────────────────────────────────
        elif tool == "web_search":
            from actions.web_search import web_search
            return web_search(parameters=params, player=player) or "Done."

        # ── Click Macro ──────────────────────────────────────────────────────
        elif tool == "click_macro":
            from actions.click_macro_recorder import click_macro_recorder
            return click_macro_recorder(parameters=params, player=player, speak=speak) or "Done."

        # ── Speak / Announce ─────────────────────────────────────────────────
        elif tool == "speak":
            text = params.get("text", "")
            if speak and text:
                speak(text)
            return text

        # ── Smart Route (fallback) ────────────────────────────────────────────
        else:
            from agent.executor import _call_tool
            return _call_tool(tool, params, speak) or "Done."

    def _auto_scroll(self, params: dict, speak: Callable | None) -> str:
        """
        Auto-scroll the current window for a specified duration.
        Supports: hours, minutes, seconds.
        """
        import pyautogui

        duration_raw = params.get("duration", params.get("time", "5"))
        direction    = params.get("direction", "down").lower()
        speed        = int(params.get("speed", 3))  # scroll clicks per interval

        # Parse duration
        dur_str = str(duration_raw).lower().strip()
        if "hour" in dur_str:
            num = float(re.search(r"[\d.]+", dur_str).group()) if re.search(r"[\d.]+", dur_str) else 1
            total_seconds = int(num * 3600)
        elif "minute" in dur_str or "min" in dur_str:
            num = float(re.search(r"[\d.]+", dur_str).group()) if re.search(r"[\d.]+", dur_str) else 5
            total_seconds = int(num * 60)
        elif "second" in dur_str or "sec" in dur_str or "s" in dur_str:
            num_match = re.search(r"[\d.]+", dur_str)
            total_seconds = int(float(num_match.group())) if num_match else 10
        else:
            try:
                num_match = re.search(r"[\d.]+", dur_str)
                total_seconds = int(float(num_match.group())) if num_match else 10
            except Exception:
                total_seconds = 10  # default 10s

        scroll_dir = -speed if direction == "down" else speed
        interval   = float(params.get("interval", 1.5))  # seconds between scrolls

        print(f"[Workflow] Auto-scroll {direction} for {total_seconds}s (speed={speed})")
        if speak:
            mins = total_seconds // 60
            hrs  = mins // 60
            time_str = f"{hrs} hour{'s' if hrs != 1 else ''}" if hrs > 0 else f"{mins} minute{'s' if mins != 1 else ''}"
            speak(f"Auto-scrolling {direction} for {time_str}, sir.")

        end_time = time.time() + total_seconds
        scrolled = 0

        while time.time() < end_time:
            if self._cancel.is_set():
                return f"Auto-scroll cancelled after {scrolled} scrolls."
            try:
                pyautogui.scroll(scroll_dir)
                scrolled += 1
            except Exception as e:
                print(f"[Workflow] Scroll error: {e}")
            time.sleep(interval)

        return f"Auto-scroll complete: scrolled {direction} for {total_seconds}s ({scrolled} scrolls)."


# Singleton
workflow_executor = WorkflowExecutor()
