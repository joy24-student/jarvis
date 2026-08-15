"""
NodeExecutor — executes individual workflow nodes with real implementations.
All nodes update VariableContext so downstream nodes can access results.
"""
from __future__ import annotations
import json
import os
import time
import tempfile
from typing import Any, Dict, Tuple

from models.node import WorkflowNode
from .variable_context import VariableContext
from .condition_watcher import WatcherRegistry


class NodeExecutor:
    """Executes a single workflow node. Returns (success, out_port, output_data)."""

    @classmethod
    def execute(cls, node: WorkflowNode, ctx: VariableContext) -> Tuple[bool, str, Any]:
        ntype = node.node_type
        cfg   = node.config

        try:
            # ── Logic ─────────────────────────────────────────────────
            if ntype == "set_variable":
                val = ctx.eval_expr(cfg.get("expression", ""))
                ctx.set(cfg.get("var_name", "var"), val)
                return True, "out", val

            elif ntype == "create_variable":
                raw  = ctx.render_template(cfg.get("var_value", ""))
                vtype = cfg.get("var_type", "string")
                val  = cls._coerce(raw, vtype)
                ctx.set(cfg.get("var_name", "var"), val)
                return True, "out", val

            elif ntype == "condition_if":
                res = bool(ctx.eval_expr(cfg.get("expression", "")))
                return True, "true" if res else "false", res

            elif ntype == "wait_fixed":
                secs = float(cfg.get("seconds", 2.0))
                time.sleep(secs)
                return True, "out", secs

            elif ntype == "smart_wait":
                watcher_name = cfg.get("watcher", "chatgpt")
                timeout      = float(cfg.get("timeout", 30))
                w = WatcherRegistry.get(watcher_name)
                if w:
                    ok = w.wait_until_met(cfg, timeout=timeout)
                    return ok, "out", ok
                time.sleep(min(timeout, 15))
                return True, "out", True

            elif ntype == "loop":
                # Execution engine handles loop routing; executor just signals "loop"
                return True, "loop", None

            elif ntype == "form_load_waiter":
                timeout = float(cfg.get("timeout", 15))
                w = WatcherRegistry.get("form_submit")
                ok = w.wait_until_met(cfg, timeout=timeout) if w else True
                return True, "out", ok

            # ── Automation ────────────────────────────────────────────
            elif ntype == "mouse_click":
                x  = int(cfg.get("x", 500))
                y  = int(cfg.get("y", 500))
                bt = cfg.get("button", "left")
                ct = cfg.get("click_type", "single")
                try:
                    import pyautogui
                    pyautogui.moveTo(x, y, duration=0.05)
                    if ct == "double":
                        pyautogui.doubleClick(x, y, button=bt)
                    else:
                        pyautogui.click(x, y, button=bt)
                except Exception as ex:
                    return False, "out", str(ex)
                return True, "out", (x, y)

            elif ntype == "vision_click":
                target = ctx.render_template(cfg.get("target", ""))
                mode   = cfg.get("mode", "auto").lower()
                try:
                    from actions.supreme.screen_vision_ocr import screen_vision_ocr
                    if mode == "tab":
                        ok, msg = screen_vision_ocr.find_browser_tab(target)
                    elif mode == "icon":
                        ok, msg = screen_vision_ocr.find_and_click_icon(target)
                    else:
                        ok, msg = screen_vision_ocr.find_and_click_text(target)
                        if not ok:
                            ok, msg = screen_vision_ocr.find_and_click_icon(target)
                    wait_after = float(cfg.get("wait_after", 1.0))
                    time.sleep(wait_after)
                    if not ok:
                        return False, "out", f"Could not find/click '{target}': {msg}"
                    return True, "out", msg
                except Exception as ex:
                    return False, "out", str(ex)

            elif ntype == "type_text":
                text = ctx.render_template(cfg.get("text", ""))
                mode = cfg.get("mode", "paste")
                try:
                    if mode == "paste":
                        import pyperclip, pyautogui
                        pyperclip.copy(text)
                        pyautogui.hotkey("ctrl", "v")
                    else:
                        import pyautogui
                        pyautogui.typewrite(text, interval=0.03)
                except Exception as ex:
                    return False, "out", str(ex)
                return True, "out", text

            elif ntype == "screen_capture":
                region    = cfg.get("region")
                save_var  = cfg.get("save_var", "captured_image")
                img_path  = cls._capture_screen(region)
                ctx.set(save_var, img_path)
                return True, "out", img_path

            elif ntype == "screen_region_picker":
                region   = cfg.get("region")
                out_var  = cfg.get("output_var", "selected_region")
                ctx.set(out_var, region)
                return True, "out", region

            elif ntype == "macro_run":
                return cls._run_macro(cfg, ctx)

            elif ntype == "browser_reader":
                return cls._browser_read(cfg, ctx)

            elif ntype == "browser_open_tab":
                url = ctx.render_template(cfg.get("url", "https://google.com"))
                from .browser_bridge import BrowserBridgeServer
                res = BrowserBridgeServer.get_instance().open_tab(url)
                return res.get("success", False), "out", res.get("message", f"Opened {url}")

            elif ntype == "browser_close_tab":
                from .browser_bridge import BrowserBridgeServer
                res = BrowserBridgeServer.get_instance().close_tab()
                return res.get("success", False), "out", res.get("message", "Closed tab")

            elif ntype == "browser_switch_tab":
                match_str = ctx.render_template(cfg.get("match", ""))
                from .browser_bridge import BrowserBridgeServer
                res = BrowserBridgeServer.get_instance().switch_tab(match_str)
                return res.get("success", False), "out", res.get("message", f"Switched tab to {match_str}")

            elif ntype == "browser_list_tabs":
                out_var = cfg.get("output_var", "open_tabs")
                from .browser_bridge import BrowserBridgeServer
                res = BrowserBridgeServer.get_instance().list_tabs()
                tabs = res.get("tabs", [])
                ctx.set(out_var, tabs)
                return res.get("success", False), "out", tabs


            elif ntype == "ai_action_executor":
                return cls._execute_ai_action(cfg, ctx)

            # ── AI & Intelligence ─────────────────────────────────────
            elif ntype == "ai_vision":
                return cls._ai_vision(cfg, ctx)

            elif ntype == "ai_text":
                return cls._ai_text(cfg, ctx)

            elif ntype == "user_response_collector":
                return cls._collect_user_response(cfg, ctx)

            elif ntype == "ai_action_receiver":
                return cls._receive_ai_action(cfg, ctx)

            elif ntype == "trigger_clipboard":
                return cls._trigger_clipboard(cfg, ctx)

            # ── File System ───────────────────────────────────────────
            elif ntype == "file_read":
                fpath   = ctx.render_template(cfg.get("file_path", ""))
                out_var = cfg.get("output_var", "file_content")
                if not os.path.exists(fpath):
                    return False, "out", f"File not found: {fpath}"
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    data = f.read()
                ctx.set(out_var, data)
                return True, "out", data

            elif ntype == "file_write":
                fpath   = ctx.render_template(cfg.get("file_path", ""))
                content = ctx.render_template(cfg.get("content", ""))
                append  = bool(cfg.get("append", False))
                os.makedirs(os.path.dirname(fpath) or ".", exist_ok=True)
                with open(fpath, "a" if append else "w", encoding="utf-8") as f:
                    f.write(content)
                return True, "out", fpath

            # ── Network ───────────────────────────────────────────────
            elif ntype == "http_request":
                return cls._http_request(cfg, ctx)

            elif ntype == "notify_telegram":
                return cls._notify_telegram(cfg, ctx)

            # ── Data ──────────────────────────────────────────────────
            elif ntype == "json_parse":
                return cls._json_parse(cfg, ctx)

            # ── Triggers (no-op at execution time) ────────────────────
            elif ntype in ("trigger_timer", "trigger_hotkey", "trigger_screen",
                           "trigger_ai_screen"):
                return True, "out", None

            else:
                # Unknown node — pass through
                return True, "out", None

        except Exception as ex:
            return False, "out", str(ex)

    # ──────────────────────────────────────────────────────────────────
    # AI nodes
    # ──────────────────────────────────────────────────────────────────
    @classmethod
    def _ai_text(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        prompt  = ctx.render_template(cfg.get("prompt", ""))
        out_var = cfg.get("output_var", "ai_response")
        try:
            result = cls._call_gemini_text(prompt)
            ctx.set(out_var, result)
            return True, "out", result
        except Exception as ex:
            return False, "out", str(ex)

    @classmethod
    def _ai_vision(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        prompt  = ctx.render_template(cfg.get("prompt", "Describe this screen."))
        region  = cfg.get("region")
        out_var = cfg.get("output_var", "vision_result")
        img_path = cls._capture_screen(region)
        try:
            result = cls._call_gemini_vision(prompt, img_path)
            if not result or result.startswith("[Vision] No API key") or result.startswith("[Vision Error]"):
                from actions.supreme.screen_vision_ocr import screen_vision_ocr
                ok, ocr_res = screen_vision_ocr.analyze_screen(prompt)
                if ok:
                    result = ocr_res
            ctx.set(out_var, result)
            return True, "out", result
        except Exception as ex:
            return False, "out", str(ex)

    @classmethod
    def _call_gemini_text(cls, prompt: str) -> str:
        """Send text prompt to Gemini API."""
        try:
            from google import genai
            from pathlib import Path
            import json as _json
            cfg_file = Path("config/api_keys.json") if Path("config/api_keys.json").exists() else Path("config/config.json")
            api_key = ""
            if cfg_file.exists():
                data = _json.loads(cfg_file.read_text("utf-8"))
                api_key = data.get("gemini_api_key", "")
            if not api_key:
                return f"[AI] No API key. Prompt was: {prompt[:80]}"
            client = genai.Client(api_key=api_key)
            resp = client.models.generate_content(model="gemini-3.6-flash", contents=prompt)
            return resp.text.strip() if resp and resp.text else ""
        except Exception as ex:
            return f"[AI Error] {ex}"

    @classmethod
    def _call_gemini_vision(cls, prompt: str, image_path: str) -> str:
        """Send image + prompt to Gemini Vision API."""
        try:
            from google import genai
            from pathlib import Path
            import json as _json
            cfg_file = Path("config/api_keys.json") if Path("config/api_keys.json").exists() else Path("config/config.json")
            api_key = ""
            if cfg_file.exists():
                data = _json.loads(cfg_file.read_text("utf-8"))
                api_key = data.get("gemini_api_key", "")
            if not api_key:
                return f"[Vision] No API key."
            client = genai.Client(api_key=api_key)
            import PIL.Image
            img = PIL.Image.open(image_path)
            resp = client.models.generate_content(model="gemini-3.6-flash", contents=[prompt, img])
            return resp.text.strip() if resp and resp.text else ""
        except Exception as ex:
            return f"[Vision Error] {ex}"

    @classmethod
    def _collect_user_response(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        prompt  = cfg.get("prompt", "Enter response:")
        out_var = cfg.get("output_var", "user_response")
        try:
            from PyQt6.QtWidgets import QApplication, QInputDialog
            app = QApplication.instance()
            if app:
                text, ok = QInputDialog.getMultiLineText(None, "User Input", prompt, "")
                if ok:
                    ctx.set(out_var, text)
                    return True, "out", text
                return False, "out", "User cancelled"
            return False, "out", "No Qt app"
        except Exception as ex:
            return False, "out", str(ex)

    @classmethod
    def _receive_ai_action(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        out_var   = cfg.get("output_var", "received_action")
        ai_resp   = ctx.get("ai_response", "{}")
        try:
            if isinstance(ai_resp, str):
                import re
                m = re.search(r"\{.*\}", ai_resp, re.DOTALL)
                if m:
                    action = json.loads(m.group())
                else:
                    action = {"action": "type", "text": ai_resp}
            else:
                action = ai_resp
            ctx.set(out_var, action)
            return True, "out", action
        except Exception:
            ctx.set(out_var, {"action": "noop"})
            return True, "out", {"action": "noop"}

    @classmethod
    def _trigger_clipboard(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        out_var = cfg.get("output_var", "clipboard_result")
        prompt  = ctx.render_template(cfg.get("prompt", "{{clipboard}}"))
        try:
            import pyperclip
            clipboard_text = pyperclip.paste()
            ctx.set("clipboard", clipboard_text)
            full_prompt = ctx.render_template(cfg.get("prompt", "{{clipboard}}"))
            result = cls._call_gemini_text(full_prompt)
            ctx.set(out_var, result)
            return True, "out", result
        except Exception as ex:
            return False, "out", str(ex)

    # ──────────────────────────────────────────────────────────────────
    # Automation helpers
    # ──────────────────────────────────────────────────────────────────
    @classmethod
    def _capture_screen(cls, region=None) -> str:
        img = None
        try:
            from actions.vision.perception.capture import screen_capture
            if isinstance(region, (list, tuple)) and len(region) == 4:
                x, y, w, h = [int(v) for v in region]
                img = screen_capture.capture_region(x, y, w, h)
            else:
                img = screen_capture.capture_full_screen()
        except Exception:
            pass

        if img is None:
            try:
                from PIL import ImageGrab
                if isinstance(region, (list, tuple)) and len(region) == 4:
                    x, y, w, h = [int(v) for v in region]
                    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
                else:
                    img = ImageGrab.grab()
            except Exception:
                pass

        if img is None:
            return ""

        try:
            path = os.path.join(tempfile.gettempdir(), f"jarvis_cap_{int(time.time())}.png")
            img.save(path, "PNG")
            return path
        except Exception as ex:
            return ""

    @classmethod
    def _execute_ai_action(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        action_var = cfg.get("action_var", "received_action")
        act = ctx.get(action_var, {})
        if not isinstance(act, dict):
            return False, "out", "Invalid action format"
        try:
            import pyautogui
            action_type = act.get("action", "noop").lower()
            if action_type == "click":
                pyautogui.click(int(act.get("x", 0)), int(act.get("y", 0)))
            elif action_type == "type":
                text = str(act.get("text", ""))
                import pyperclip
                pyperclip.copy(text)
                pyautogui.hotkey("ctrl", "v")
            elif action_type == "key":
                pyautogui.hotkey(*act.get("keys", ["enter"]))
            elif action_type == "scroll":
                pyautogui.scroll(int(act.get("amount", 3)))
            elif action_type == "move":
                pyautogui.moveTo(int(act.get("x", 0)), int(act.get("y", 0)))
            return True, "out", f"Executed {action_type}"
        except Exception as ex:
            return False, "out", str(ex)

    @classmethod
    def _run_macro(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        macro_name = cfg.get("macro_name", "")
        speed      = float(cfg.get("speed", 1.0))
        try:
            from pathlib import Path
            import json as _json
            mfile = Path("config/macros.json")
            if not mfile.exists():
                return False, "out", "macros.json not found"
            macros = _json.loads(mfile.read_text("utf-8")).get("macros", {})
            if macro_name not in macros:
                return False, "out", f"Macro '{macro_name}' not found"
            steps = macros[macro_name].get("steps", [])
            import pyautogui
            delay = max(0.01, 0.1 / speed)
            for step in steps:
                t = step.get("type", "")
                if t == "click":
                    pyautogui.click(step["x"], step["y"])
                elif t == "type":
                    pyperclip_text = step.get("text", "")
                    import pyperclip
                    pyperclip.copy(pyperclip_text)
                    pyautogui.hotkey("ctrl", "v")
                elif t == "key":
                    pyautogui.hotkey(*step.get("keys", []))
                elif t == "scroll":
                    pyautogui.scroll(step.get("amount", 3))
                elif t == "wait":
                    time.sleep(step.get("seconds", 0.5))
                time.sleep(delay)
            return True, "out", f"Macro '{macro_name}' complete ({len(steps)} steps)"
        except Exception as ex:
            return False, "out", str(ex)

    @classmethod
    def _browser_read(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        """Read browser content via Chrome Extension WebSocket bridge or fallback."""
        selector = cfg.get("target_element", "body")
        out_var  = cfg.get("output_var", "browser_data")

        # Strategy 1: Try Chrome Extension WebSocket bridge
        try:
            from .browser_bridge import BrowserBridgeServer
            bridge = BrowserBridgeServer.get_instance()
            if bridge.is_connected:
                res = bridge.read_dom(selector=selector, mode="text", timeout=5.0)
                if res.get("success"):
                    data = str(res.get("content", ""))
                    ctx.set(out_var, data)
                    return True, "out", data
        except Exception:
            pass

        # Strategy 2: Fallback to clipboard selection copy
        try:
            import pyautogui, pyperclip, time
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.2)
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.3)
            data = pyperclip.paste()
            ctx.set(out_var, data)
            return True, "out", data
        except Exception as ex:
            return False, "out", str(ex)


    # ──────────────────────────────────────────────────────────────────
    # Network helpers
    # ──────────────────────────────────────────────────────────────────
    @classmethod
    def _http_request(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        url     = ctx.render_template(cfg.get("url", ""))
        method  = cfg.get("method", "GET").upper()
        body    = ctx.render_template(cfg.get("body", ""))
        headers_raw = ctx.render_template(cfg.get("headers", ""))
        out_var = cfg.get("output_var", "http_response")
        try:
            import requests
            headers = {}
            if headers_raw.strip():
                try:
                    headers = json.loads(headers_raw)
                except Exception:
                    pass
            if not headers.get("Content-Type") and body:
                headers["Content-Type"] = "application/json"

            if method == "GET":
                resp = requests.get(url, headers=headers, timeout=20)
            elif method == "POST":
                resp = requests.post(url, data=body, headers=headers, timeout=20)
            elif method == "PUT":
                resp = requests.put(url, data=body, headers=headers, timeout=20)
            elif method == "DELETE":
                resp = requests.delete(url, headers=headers, timeout=20)
            elif method == "PATCH":
                resp = requests.patch(url, data=body, headers=headers, timeout=20)
            else:
                return False, "out", f"Unknown method: {method}"

            try:
                data = resp.json()
            except Exception:
                data = resp.text

            ctx.set(out_var, data)
            ctx.set(f"{out_var}_status", resp.status_code)
            return True, "out", data
        except Exception as ex:
            return False, "out", str(ex)

    @classmethod
    def _notify_telegram(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        msg = ctx.render_template(cfg.get("message", ""))
        try:
            from pathlib import Path
            import json as _json, requests
            cfg_file = Path("config/config.json")
            if not cfg_file.exists():
                return False, "out", "config.json missing"
            data     = _json.loads(cfg_file.read_text("utf-8"))
            token    = data.get("telegram_bot_token", "")
            chat_id  = data.get("telegram_chat_id", "")
            if not token or not chat_id:
                return False, "out", "Telegram token/chat_id not configured"
            url  = f"https://api.telegram.org/bot{token}/sendMessage"
            resp = requests.post(url, json={"chat_id": chat_id, "text": msg}, timeout=10)
            return resp.ok, "out", resp.text
        except Exception as ex:
            return False, "out", str(ex)

    # ──────────────────────────────────────────────────────────────────
    # Data helpers
    # ──────────────────────────────────────────────────────────────────
    @classmethod
    def _json_parse(cls, cfg: dict, ctx: VariableContext) -> Tuple[bool, str, Any]:
        in_var  = cfg.get("input_var", "http_response")
        path    = cfg.get("json_path", "")
        out_var = cfg.get("output_var", "parsed_value")
        raw = ctx.get(in_var, {})
        try:
            if isinstance(raw, str):
                raw = json.loads(raw)
            # Traverse dot-path
            val = raw
            for key in path.split("."):
                if key.isdigit():
                    val = val[int(key)]
                else:
                    val = val[key]
            ctx.set(out_var, val)
            return True, "out", val
        except Exception as ex:
            return False, "out", str(ex)

    # ──────────────────────────────────────────────────────────────────
    # Utility
    # ──────────────────────────────────────────────────────────────────
    @staticmethod
    def _coerce(val: str, vtype: str) -> Any:
        try:
            if vtype == "int":   return int(val)
            if vtype == "float": return float(val)
            if vtype == "bool":  return val.lower() in ("true", "1", "yes")
            if vtype == "list":  return json.loads(val) if val.strip().startswith("[") else [val]
            if vtype == "dict":  return json.loads(val) if val.strip().startswith("{") else {}
        except Exception:
            pass
        return val
