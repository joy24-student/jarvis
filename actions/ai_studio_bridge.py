from __future__ import annotations
import asyncio
import json
import base64
import os
import re
import sys
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

from actions.telegram_bot import telegram_bot
from actions.git_auto_commit import auto_commit_and_push
from actions.code_extractor import extract_and_apply_code, build_self_correction_prompt
from actions.cross_ai_synthesizer import synthesize_super_prompt
from actions.macro_engine.execution_api import handle_macro_api_request

from actions.remote_desktop.screen_streamer import screen_streamer
from actions.remote_desktop.input_injector import input_injector
from actions.remote_desktop.keyboard_controller import keyboard_controller
from actions.remote_desktop.emergency_stop import emergency_stop

BASE_DIR = Path(__file__).resolve().parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
REMOTE_HUB_DIR = BASE_DIR / "web_remote_hub"

_pending_prompt: str | None = None
_auto_submit_enabled: bool = True

def _load_tg_config():
    if API_CONFIG_PATH.exists():
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            token = d.get("telegram_bot_token", "")
            chat_id = d.get("telegram_chat_id", "")
            if token and chat_id:
                telegram_bot.set_credentials(token, chat_id)
        except Exception:
            pass

class AIStudioBridgeHandler(BaseHTTPRequestHandler):
    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        # Serve Remote Web Hub static files
        if self.path in ("/remote", "/remote/", "/"):
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write((REMOTE_HUB_DIR / "index.html").read_bytes())
            return
        elif self.path in ("/remote/style.css", "/style.css"):
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/css")
            self.end_headers()
            self.wfile.write((REMOTE_HUB_DIR / "style.css").read_bytes())
            return
        elif self.path in ("/remote/app.js", "/app.js"):
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/javascript")
            self.end_headers()
            self.wfile.write((REMOTE_HUB_DIR / "app.js").read_bytes())
            return
        elif self.path.startswith("/remote/mentor_overlay.html") or self.path.startswith("/mentor_overlay.html"):
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write((REMOTE_HUB_DIR / "mentor_overlay.html").read_bytes())
            return

        elif self.path.startswith("/api/remote/frame"):
            import urllib.parse
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            q = int(params.get("quality", [60])[0])
            s = int(params.get("scale", [1280])[0])
            frame_b64, w, h = screen_streamer.capture_frame_base64(quality=q, scale_width=s)
            stopped = emergency_stop.is_stopped()

            last_det = None
            try:
                from actions.vision.memory.element_memory import element_memory
                if element_memory._memory:
                    latest_key = list(element_memory._memory.keys())[-1]
                    last_det = element_memory._memory[latest_key]
            except Exception:
                pass

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok",
                "frame_b64": frame_b64,
                "width": w,
                "height": h,
                "emergency_stopped": stopped,
                "last_detection": last_det
            }).encode("utf-8"))
            return

        elif self.path == "/api/remote/monitors":
            monitors = screen_streamer.get_monitors_info()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "monitors": monitors}).encode("utf-8"))
            return

        elif self.path == "/api/remote/clipboard":
            text = ""
            try:
                import pyperclip
                text = pyperclip.paste() or ""
            except Exception:
                pass
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "text": text}).encode("utf-8"))
            return

        elif self.path == "/api/remote/files/list":
            from actions.remote_desktop.remote_file_manager import remote_file_manager
            files = remote_file_manager.list_uploaded_files()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "files": files}).encode("utf-8"))
            return

        elif self.path == "/api/guardian/summary":
            from actions.guardian.guardian_database import guardian_db
            policy = guardian_db.get_policy()
            stats = guardian_db.get_today_stats()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "policy": policy, "stats": stats}).encode("utf-8"))
            return

        elif self.path == "/api/workflow/status":
            from actions.supreme.workflow_database import workflow_db
            pending_timers = workflow_db.get_pending_timer_steps()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "pending_timers": pending_timers}).encode("utf-8"))
            return

        if self.path.startswith("/api/macro/") or self.path.startswith("/api/extension/"):
            code, resp = handle_macro_api_request(self.path, "GET", {})
            self.send_response(code)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode("utf-8"))
            return

        # ── Supreme v7: GET endpoints ────────────────────────────────────────
        elif self.path == "/api/supreme/system/stats":
            from actions.supreme.system_manager import system_manager
            stats = system_manager.get_system_stats()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "stats": stats}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/processes":
            from actions.supreme.system_manager import system_manager
            procs = system_manager.get_top_processes(20)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "processes": procs}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/clipboard/get":
            from actions.supreme.clipboard_sync import clipboard_sync
            payload = clipboard_sync.get_clipboard_payload()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode("utf-8"))
            return

        elif self.path == "/api/supreme/clipboard/history":
            from actions.supreme.clipboard_sync import clipboard_sync
            history = clipboard_sync.get_history()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "history": history}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/kb/stats":
            from actions.supreme.knowledge_database import knowledge_db
            stats = knowledge_db.get_stats()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "stats": stats}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/images/list":
            from actions.supreme.media_generator import media_generator
            imgs = media_generator.list_generated_images()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "images": imgs}).encode("utf-8"))
            return

        # ── v8: PowerShell GET endpoints ──────────────────────────────────────────
        elif self.path == "/api/ps/jobs":
            from actions.supreme.powershell_engine import powershell_engine as ps
            jobs = ps.get_jobs()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "jobs": jobs}).encode("utf-8"))
            return

        # ── v8: Multitask GET endpoints ──────────────────────────────────────────
        elif self.path == "/api/tasks/list":
            from actions.supreme.multitask_engine import multitask_engine
            tasks = multitask_engine.get_dashboard()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "tasks": tasks}, default=str).encode("utf-8"))
            return

        elif self.path == "/api/tasks/summary":
            from actions.supreme.multitask_engine import multitask_engine
            summary = multitask_engine.get_dashboard_summary()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "summary": summary}).encode("utf-8"))
            return

        # ── v10: Universal Automation Platform GET Endpoints ──────────────────────
        elif self.path == "/api/v10/summary":
            from automation_platform.core.state_manager import state
            summary = state.get_summary()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "summary": summary}).encode("utf-8"))
            return

        elif self.path == "/api/v10/plugins":
            from automation_platform.plugins.base_plugin import plugin_loader
            plugins_list = plugin_loader.list_plugins()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "plugins": plugins_list}).encode("utf-8"))
            return

        # ── LLM Router GET Endpoints ──────────────────────────────────────────────
        elif self.path == "/api/llm/stats":
            from core.llm_router import llm_router
            stats = llm_router.get_routing_stats()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "stats": stats}).encode("utf-8"))
            return

        elif self.path == "/api/llm/context":
            from memory.conversation_context import context_store
            msgs = [m.to_dict() for m in context_store.get_messages()]
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "history": msgs}).encode("utf-8"))
            return

        # ── v11: OpenCV Vision & Background Agent GET Endpoints ────────────────────
        elif self.path == "/api/v11/vision/elements":
            from actions.supreme.opencv_vision import opencv_vision
            elems = opencv_vision.detect_ui_elements()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "elements": elems}).encode("utf-8"))
            return

        elif self.path == "/api/v11/agent/tasks":
            from actions.supreme.background_gui_agent import background_gui_agent
            tasks = background_gui_agent.list_tasks()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "tasks": tasks}).encode("utf-8"))
            return

        # ── v12: Room & Spatial DB GET Endpoints ────────────────────────────────────
        elif self.path == "/api/v12/room/list":
            from actions.supreme.room_database import room_db
            rooms = room_db.list_rooms()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "rooms": rooms}).encode("utf-8"))
            return

        if self.path == "/api/status":
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "online",
                "version": "9.0.0-supreme-v13",
                "telegram_connected": bool(telegram_bot.token and telegram_bot.chat_id),
                "auto_submit": _auto_submit_enabled
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        global _pending_prompt, _auto_submit_enabled
        length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(length) if length > 0 else b""
        
        try:
            data = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except Exception:
            data = {}

        if self.path.startswith("/api/macro/") or self.path.startswith("/api/vision/") or self.path.startswith("/api/browser/") or self.path.startswith("/api/ai/") or self.path.startswith("/api/extension/"):
            code, resp = handle_macro_api_request(self.path, "POST", data)
            self.send_response(code)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode("utf-8"))
            return

        elif self.path == "/api/remote/input":
            action = data.get("action", "click")
            nx = float(data.get("norm_x", 0.5))
            ny = float(data.get("norm_y", 0.5))
            sw = int(data.get("screen_w", 0))
            sh = int(data.get("screen_h", 0))
            scroll = int(data.get("scroll_amount", 0))
            ok = input_injector.inject_mouse(action, nx, ny, screen_w=sw, screen_h=sh, scroll_amount=scroll)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/remote/keyboard":
            text = data.get("text", "")
            ok = keyboard_controller.type_text(text)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/remote/hotkey":
            keys = data.get("keys", [])
            ok = keyboard_controller.send_key_combination(keys)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/remote/emergency_stop":
            emergency_stop.trigger_stop()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "emergency_stopped": True}).encode("utf-8"))
            return

        elif self.path == "/api/remote/emergency_stop_reset":
            emergency_stop.reset()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "emergency_stopped": False}).encode("utf-8"))
            return

        elif self.path == "/api/remote/files/upload":
            from actions.remote_desktop.remote_file_manager import remote_file_manager
            filename = data.get("filename", "upload.bin")
            content_b64 = data.get("content_b64", "")
            try:
                raw_bytes = base64.b64decode(content_b64)
                saved_path = remote_file_manager.save_uploaded_file(filename, raw_bytes)
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok", "path": saved_path}).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": str(e)}).encode("utf-8"))
            return

        elif self.path == "/api/remote/select_monitor":
            mon_idx = int(data.get("monitor_index", 1))
            screen_streamer.select_monitor(mon_idx)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "selected_monitor": mon_idx}).encode("utf-8"))
            return

        elif self.path == "/api/guardian/policy/update":
            from actions.guardian.guardian_database import guardian_db
            from actions.guardian.guardian_engine import guardian_engine
            policy_data = data.get("policy", {})
            ok = guardian_db.update_policy(policy_data)
            guardian_engine._sync_hosts_file()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/guardian/lock_device":
            import ctypes
            try:
                ctypes.windll.user32.LockWorkStation()
            except Exception:
                pass
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode("utf-8"))
            return

        elif self.path == "/api/remote/clipboard/set":
            text = data.get("text", "")
            ok = False
            try:
                import pyperclip
                pyperclip.copy(text)
                ok = True
            except Exception:
                pass
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/remote/launch_app":
            from actions.open_app import open_app
            app_name = data.get("app", "")
            res = open_app(parameters={"app_name": app_name})
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "result": res}).encode("utf-8"))
            return

        elif self.path == "/api/remote/command":
            from actions.supreme.smart_router import smart_router
            from actions.supreme.workflow_orchestrator import workflow_orchestrator
            from actions.open_app import open_app
            command = data.get("command", "").strip()
            
            # Check route decision
            route_res = smart_router.route(command)
            cmd_type = route_res.get("type", "normal")
            
            if cmd_type == "workflow_pipeline" or len(route_res.get("commands", [])) >= 3:
                output_msg = workflow_orchestrator.execute_workflow_pipeline(command)
            else:
                sub_commands = smart_router.split_parallel_commands(command)
                results = []
                for idx, sub_cmd in enumerate(sub_commands):
                    sub_route = smart_router.route(sub_cmd)
                    stype = sub_route.get("type", "normal")
                    out_msg = ""
                    try:
                        if stype == "composite_gui":
                            ok, out_msg = smart_router.execute_composite_gui(sub_cmd)
                        elif stype == "settings" and sub_route.get("settings_intent"):
                            ok, out_msg = smart_router.execute_settings(sub_route["settings_intent"])
                        else:
                            dur_match = re.search(r"(\d+)\s*(?:s|sec|second|seconds)", sub_cmd, re.I)
                            duration = int(dur_match.group(1)) if dur_match else 0
                            if "scroll" in sub_cmd.lower():
                                from actions.computer_control import _scroll
                                direction = "up" if "up" in sub_cmd.lower() else "down"
                                out_msg = _scroll(direction=direction, seconds=duration or 20)
                            else:
                                out_msg = open_app(parameters={"app_name": sub_cmd})
                    except Exception as e:
                        out_msg = f"Task '{sub_cmd}' error: {e}"
                    results.append(f"Step {idx+1}: [{sub_cmd}] -> {out_msg}")
                output_logs_msg = "\n".join(results)
                output_msg = output_logs_msg

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "result": output_msg, "steps": len(sub_commands)}).encode("utf-8"))
            return

        elif self.path == "/api/assistant/email":
            from actions.integrations.email_dispatcher import email_dispatcher
            to = data.get("recipient", "")
            sub = data.get("subject", "JARVIS Alert")
            intent = data.get("prompt_intent", "")
            ok, msg = email_dispatcher.generate_and_send_email(to, sub, intent)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/assistant/youtube":
            from actions.integrations.youtube_uploader import youtube_uploader
            vid = data.get("video_filename", "")
            t = data.get("title", "")
            ok, msg = youtube_uploader.upload_video(vid, title=t)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/assistant/drive":
            from actions.integrations.google_suite_manager import google_suite_manager
            fn = data.get("filename", "")
            ok, msg = google_suite_manager.upload_file_to_drive(fn)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/assistant/reminder":
            from actions.integrations.lifestyle_scheduler import lifestyle_scheduler
            rtype = data.get("type", "alarm")
            rtime = data.get("time", "14:00")
            rtext = data.get("text", "Reminder")
            res = lifestyle_scheduler.schedule_reminder(rtype, rtime, rtext)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "reminder": res}).encode("utf-8"))
            return

        elif self.path == "/api/assistant/facebook":
            from actions.integrations.facebook_page_manager import facebook_page_manager
            text = data.get("text", "")
            img = data.get("image", "")
            ok, msg = facebook_page_manager.publish_post(text, img)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/assistant/note":
            from actions.integrations.note_taker import note_taker
            title = data.get("title", "Quick Note")
            content = data.get("content", "")
            filepath = note_taker.create_or_append_note(title, content)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "filepath": filepath}).encode("utf-8"))
            return

        # ── Supreme v7: System Manager POST endpoints ────────────────────────
        elif self.path == "/api/supreme/system/launch":
            from actions.supreme.system_manager import system_manager
            app = data.get("app", "")
            ok, msg = system_manager.launch_app(app)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/kill":
            from actions.supreme.system_manager import system_manager
            name_or_pid = data.get("process", "")
            ok, msg = system_manager.kill_process(name_or_pid)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/lock":
            from actions.supreme.system_manager import system_manager
            ok, msg = system_manager.lock_desktop()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/shutdown":
            from actions.supreme.system_manager import system_manager
            delay = int(data.get("delay_seconds", 30))
            ok, msg = system_manager.shutdown_pc(delay)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/restart":
            from actions.supreme.system_manager import system_manager
            delay = int(data.get("delay_seconds", 30))
            ok, msg = system_manager.restart_pc(delay)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/free_memory":
            from actions.supreme.system_manager import system_manager
            ok, msg = system_manager.free_memory()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/volume":
            from actions.supreme.system_manager import system_manager
            level = int(data.get("level", 50))
            ok, msg = system_manager.set_volume(level)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/system/run_command":
            from actions.supreme.system_manager import system_manager
            cmd = data.get("command", "")
            ok, stdout, stderr = system_manager.run_command(cmd)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "stdout": stdout, "stderr": stderr}).encode("utf-8"))
            return

        # ── Supreme v7: Screen Vision & OCR POST endpoints ───────────────────
        elif self.path == "/api/supreme/ocr/extract_text":
            from actions.supreme.screen_vision_ocr import screen_vision_ocr
            region = data.get("region")  # [x, y, w, h] or null
            ok, text = screen_vision_ocr.extract_text(region=tuple(region) if region else None)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "text": text}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/ocr/analyze":
            from actions.supreme.screen_vision_ocr import screen_vision_ocr
            question = data.get("question", "Describe what is on screen")
            region = data.get("region")
            ok, answer = screen_vision_ocr.analyze_screen(question, region=tuple(region) if region else None)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "answer": answer}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/ocr/describe":
            from actions.supreme.screen_vision_ocr import screen_vision_ocr
            ok, description = screen_vision_ocr.describe_screen()
            # Also save screenshot
            img = screen_vision_ocr.capture_full_screen()
            screenshot_path = screen_vision_ocr.save_screenshot(img, "describe") if img else ""
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "description": description, "screenshot": screenshot_path}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/ocr/read_code":
            from actions.supreme.screen_vision_ocr import screen_vision_ocr
            ok, code_text = screen_vision_ocr.read_code_on_screen()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "code": code_text}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/ocr/scan_qr":
            from actions.supreme.screen_vision_ocr import screen_vision_ocr
            ok, qr_data = screen_vision_ocr.scan_qr_code()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "data": qr_data}).encode("utf-8"))
            return

        # ── Supreme v7: AI Image Generator POST endpoints ────────────────────
        elif self.path == "/api/supreme/image/generate":
            from actions.supreme.media_generator import media_generator
            prompt = data.get("prompt", "")
            service = data.get("service", "chatgpt")  # chatgpt, gemini, ai_studio
            ok, img_path, msg = media_generator.generate_image(prompt, preferred_service=service)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "path": img_path, "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/image/open_service":
            from actions.supreme.media_generator import media_generator
            service = data.get("service", "chatgpt")
            ok, msg = media_generator.open_image_service(service)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        # ── Supreme v7: Knowledge Database POST endpoints ────────────────────
        elif self.path == "/api/supreme/kb/save":
            from actions.supreme.knowledge_database import knowledge_db
            value = data.get("value", "")
            category = data.get("category", "general")
            key = data.get("key")
            tags = data.get("tags", [])
            item_id = knowledge_db.save(value, category=category, key=key, tags=tags)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "id": item_id}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/kb/search":
            from actions.supreme.knowledge_database import knowledge_db
            query = data.get("query", "")
            results = knowledge_db.search(query)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "results": results, "count": len(results)}, default=str).encode("utf-8"))
            return

        elif self.path == "/api/supreme/kb/preference":
            from actions.supreme.knowledge_database import knowledge_db
            key = data.get("key", "")
            value = data.get("value", "")
            item_id = knowledge_db.save_preference(key, value)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "id": item_id}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/kb/delete":
            from actions.supreme.knowledge_database import knowledge_db
            item_id = int(data.get("id", 0))
            ok = knowledge_db.delete(item_id)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        # ── Supreme v7: Clipboard Sync POST endpoints ────────────────────────
        elif self.path == "/api/supreme/clipboard/set":
            from actions.supreme.clipboard_sync import clipboard_sync
            result = clipboard_sync.set_clipboard_from_payload(data)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode("utf-8"))
            return

        elif self.path == "/api/supreme/clipboard/push_telegram":
            from actions.supreme.clipboard_sync import clipboard_sync
            ok, msg = clipboard_sync.push_clipboard_to_telegram()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        elif self.path == "/api/supreme/clipboard/from_telegram":
            from actions.supreme.clipboard_sync import clipboard_sync
            text = data.get("text", "")
            ok, msg = clipboard_sync.set_from_telegram(text)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        # ── v8: PowerShell POST endpoints ──────────────────────────────────────────
        elif self.path == "/api/ps/run":
            from actions.supreme.powershell_engine import powershell_engine as ps
            script  = data.get("script", "")
            timeout = int(data.get("timeout", 60))
            ok, out, err = ps.run(script, timeout=timeout)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok" if ok else "error",
                "output": out,
                "error":  err,
                "formatted": ps.format_result(out)
            }).encode("utf-8"))
            return

        elif self.path == "/api/ps/job":
            from actions.supreme.powershell_engine import powershell_engine as ps
            script   = data.get("script", "")
            job_name = data.get("name", "api_job")
            timeout  = int(data.get("timeout", 300))
            job_id   = ps.run_job(script, name=job_name, timeout=timeout)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "job_id": job_id}).encode("utf-8"))
            return

        elif self.path == "/api/ps/settings":
            from actions.supreme.powershell_engine import powershell_engine as ps
            setting = data.get("setting", "")
            value   = data.get("value")
            if setting == "brightness":
                ok, msg = ps.set_brightness(int(value))
            elif setting == "volume":
                ok, msg = ps.set_volume(int(value))
            elif setting == "theme":
                ok, msg = ps.set_desktop_theme(str(value))
            elif setting == "language":
                ok, msg = ps.change_display_language(str(value))
            elif setting == "wallpaper":
                ok, msg = ps.set_desktop_wallpaper(str(value))
            elif setting == "wifi":
                enable = str(value).lower() in ("on", "true", "enable")
                ok, msg = ps.enable_wifi(enable)
            elif setting == "clean_temp":
                ok, msg = ps.clean_temp_files()
            elif setting == "battery":
                ok, msg = ps.get_battery_status()
            else:
                ok, msg = False, f"Unknown setting: {setting}"
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error", "message": msg}).encode("utf-8"))
            return

        # ── v8: Multitask POST endpoints ──────────────────────────────────────────
        elif self.path == "/api/tasks/cancel":
            from actions.supreme.multitask_engine import multitask_engine
            task_id = data.get("task_id", "")
            ok = multitask_engine.cancel(task_id)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/tasks/clear":
            from actions.supreme.multitask_engine import multitask_engine
            n = multitask_engine.clear_completed()
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "cleared": n}).encode("utf-8"))
            return

        # ── v8: Smart Router POST endpoint ──────────────────────────────────────────
        elif self.path == "/api/route":
            from actions.supreme.smart_router import smart_router
            command = data.get("command", "")
            result  = smart_router.route(command)
            if result["type"] == "settings" and result["settings_intent"]:
                ok, msg = smart_router.execute_settings(result["settings_intent"])
                result["execution_result"] = msg
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "route": result}).encode("utf-8"))
            return

        # ── v10: Universal Automation Platform POST Endpoint ──────────────────────
        elif self.path == "/api/v10/action":
            from automation_platform.core.orchestrator import orchestrator
            action = data.get("action", "")
            app    = data.get("app", "")
            params = data.get("params", {})
            res    = orchestrator.run_action(action, app_name=app, parameters=params)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if res.success else "error", "result": res.to_dict()}).encode("utf-8"))
            return

        # ── LLM Router POST Endpoint ──────────────────────────────────────────────
        elif self.path == "/api/llm/generate":
            from core.llm_router import llm_router
            prompt    = data.get("prompt", "")
            sys_inst  = data.get("system_instruction", "")
            pref_prov = data.get("preferred_provider")
            res       = llm_router.generate(prompt, system_instruction=sys_inst, preferred_provider=pref_prov)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok" if res.success else "error",
                "text": res.text,
                "provider": res.provider,
                "model": res.model,
                "used_key": res.used_key,
                "latency_ms": res.latency_ms,
                "error": res.error
            }).encode("utf-8"))
            return

        # ── v11: OpenCV Vision & Background Agent POST Endpoints ──────────────────
        elif self.path == "/api/v11/vision/match":
            from actions.supreme.opencv_vision import opencv_vision
            template = data.get("template", "")
            thresh   = float(data.get("threshold", 0.8))
            found, coords, conf = opencv_vision.find_template(template, threshold=thresh)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "found": found, "coords": coords, "confidence": conf}).encode("utf-8"))
            return

        elif self.path == "/api/v11/agent/submit":
            from actions.supreme.background_gui_agent import background_gui_agent
            name = data.get("name", "task")
            app  = data.get("app", "")
            wf   = data.get("workflow_id", "")
            tid  = background_gui_agent.submit_background_task(name=name, app=app, workflow_id=wf)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "task_id": tid}).encode("utf-8"))
            return

        # ── v12: Room & Spatial DB POST Endpoints ──────────────────────────────────
        elif self.path == "/api/v12/room/add_item":
            from actions.supreme.room_database import room_db
            room = data.get("room", "Office")
            item = data.get("item", "")
            cat  = data.get("category", "general")
            loc  = data.get("location", "")
            ok   = room_db.add_item(room, item, category=cat, location_detail=loc)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/v12/room/search":
            from actions.supreme.room_database import room_db
            query = data.get("query", "")
            res   = room_db.search_spatial(query)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "results": res}).encode("utf-8"))
            return

        # ── v13: Continuous 3D CAD & Simulation POST Endpoints ──────────────────────
        elif self.path == "/api/v13/cad/orbit":
            from actions.supreme.cad_3d_engine import cad_3d_engine
            dx  = int(data.get("dx", 150))
            dy  = int(data.get("dy", 100))
            app = data.get("app", "")
            ok  = cad_3d_engine.orbit_3d(dx=dx, dy=dy, app_name=app)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        elif self.path == "/api/v13/cad/select_tree":
            from actions.supreme.cad_3d_engine import cad_3d_engine
            node = data.get("node_name", "")
            app  = data.get("app", "")
            ok   = cad_3d_engine.select_tree_node(node_name=node, app_name=app)
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))
            return

        if self.path == "/api/config":
            tg_token = data.get("telegram_token", "")
            tg_chat_id = data.get("telegram_chat_id", "")
            if tg_token and tg_chat_id:
                telegram_bot.set_credentials(tg_token, tg_chat_id)
                try:
                    config_data = {}
                    if API_CONFIG_PATH.exists():
                        config_data = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
                    config_data["telegram_bot_token"] = tg_token
                    config_data["telegram_chat_id"] = tg_chat_id
                    API_CONFIG_PATH.write_text(json.dumps(config_data, indent=4), encoding="utf-8")
                except Exception as e:
                    print(f"[AI Studio Bridge] Error persisting Telegram config: {e}")

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode("utf-8"))
            return

        elif self.path == "/api/ai_studio/response":
            response_text = data.get("response_text", "")
            screenshot_b64 = data.get("screenshot_b64", "")
            
            print(f"\n[AI Studio Bridge] Ingested AI Studio Response ({len(response_text)} chars)")
            
            # Step 1: Code Extraction & Auto-Apply
            applied_files, created_files, syntax_error = extract_and_apply_code(response_text)
            
            # Step 2: Auto Git Commit if files modified
            commit_info = ""
            if applied_files or created_files:
                files_summary = ", ".join(created_files + applied_files)
                ok, commit_info = auto_commit_and_push(commit_message=f"JARVIS Auto-apply: {files_summary}")

            # Step 3: Check for Syntax Error -> Autonomous Self-Correction Loop
            next_prompt = None
            if syntax_error:
                print(f"[AI Studio Bridge] Triggering Autonomous Self-Correction for Syntax Error")
                next_prompt = build_self_correction_prompt(syntax_error, response_text)
                if telegram_bot.token and telegram_bot.chat_id:
                    telegram_bot.send_message(f"Self-Correction Triggered:\n{syntax_error}")
            else:
                next_prompt = _pending_prompt or synthesize_super_prompt(response_text)
                _pending_prompt = None

            # Step 4: Send Telegram Notification with Action Buttons & Screenshot
            if telegram_bot.token and telegram_bot.chat_id:
                short_text = response_text[:600] + ("..." if len(response_text) > 600 else "")
                msg = f"AI Studio Response Analysis:\n\n{short_text}"
                if applied_files or created_files:
                    msg += f"\n\nFiles Updated: {', '.join(created_files + applied_files)}"
                
                telegram_bot.send_action_buttons(msg)

                if screenshot_b64:
                    try:
                        photo_bytes = base64.b64decode(screenshot_b64)
                        telegram_bot.send_photo(photo_bytes, caption="AI Studio Output Screenshot")
                    except Exception:
                        pass

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok",
                "next_prompt": next_prompt,
                "auto_submit": _auto_submit_enabled,
                "applied_files": applied_files + created_files,
                "syntax_error": syntax_error
            }).encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return

def _handle_telegram_command(text: str, chat_id: str):
    global _pending_prompt, _auto_submit_enabled
    print(f"[AI Studio Bridge] Telegram Text Command: {text}")
    
    if text.startswith("/prompt "):
        prompt = text[8:].strip()
        _pending_prompt = prompt
        telegram_bot.send_message(f"Next prompt queued for AI Studio:\n{prompt}", chat_id)
    elif text == "/commit":
        ok, msg = auto_commit_and_push()
        telegram_bot.send_message(f"Git Auto-Commit Result:\n{msg}", chat_id)
    elif text == "/pause":
        _auto_submit_enabled = False
        telegram_bot.send_message("Auto-submit PAUSED.", chat_id)
    elif text == "/resume":
        _auto_submit_enabled = True
        telegram_bot.send_message("Auto-submit RESUMED.", chat_id)
    elif text in ("/remote", "/link", "/desktop"):
        from actions.remote_desktop.global_tunnel_manager import get_active_tunnel_url
        url = get_active_tunnel_url()
        if url:
            reply_markup = {"inline_keyboard": [[{"text": "🌐 Open Remote Desktop", "url": url}]]}
            telegram_bot.send_message(
                f"🤖 *Active JARVIS Remote Desktop Link:*\n\n`{url}`",
                chat_id=chat_id,
                reply_markup=reply_markup
            )
        else:
            lan_ip = _get_local_lan_ip()
            telegram_bot.send_message(
                f"🤖 Remote Desktop is active locally:\nhttp://{lan_ip}:5050/remote/\n\n(Cloudflare Tunnel initializing...)",
                chat_id=chat_id
            )
    elif text == "/help":
        telegram_bot.send_message(
            "JARVIS Remote & Control Commands:\n\n"
            "/remote - Get live Remote Desktop link\n"
            "/prompt <text> - Queue next prompt\n"
            "/commit - Auto-commit git repo\n"
            "/pause - Pause auto-submit\n"
            "/resume - Resume auto-submit\n"
            "/help - Show menu",
            chat_id
        )

def _handle_telegram_button(button_data: str, chat_id: str):
    global _pending_prompt, _auto_submit_enabled
    print(f"[AI Studio Bridge] Telegram Inline Button Clicked: {button_data}")
    
    if button_data == "btn_run_next":
        _auto_submit_enabled = True
        telegram_bot.send_message("Triggering next AI Studio task submission...", chat_id)
    elif button_data == "btn_git_commit":
        ok, msg = auto_commit_and_push()
        telegram_bot.send_message(f"Git Commit Output:\n{msg}", chat_id)
    elif button_data == "btn_cross_ai":
        telegram_bot.send_message("Running Cross-AI multi-model synthesis...", chat_id)
    elif button_data == "btn_pause":
        _auto_submit_enabled = not _auto_submit_enabled
        status_str = "RESUMED" if _auto_submit_enabled else "PAUSED"
        telegram_bot.send_message(f"Auto-submit status: {status_str}", chat_id)

def _get_local_lan_ip() -> str:
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def start_bridge_server(port: int = 5050):
    _load_tg_config()
    
    if telegram_bot.token and telegram_bot.chat_id:
        telegram_bot.start_polling(
            command_callback=_handle_telegram_command,
            button_callback=_handle_telegram_button
        )

    # Start Browser Extension WebSocket bridge on 127.0.0.1:8765
    try:
        from automation_platform.browser_bridge import BrowserBridgeServer
        BrowserBridgeServer.get_instance().start()
    except Exception as bridge_err:
        print(f"[BrowserBridge] Startup warning: {bridge_err}")

    # Auto-register browser extensions across all profiles on startup
    try:
        from actions.integrations.extension_installer import install_all_extensions
        ext_report = install_all_extensions()
        browsers_str = ", ".join(ext_report.get("browsers_found", []))
        print(f"[ExtensionInstaller] Registered extensions across all profiles for: {browsers_str}")
    except Exception as ext_err:
        print(f"[ExtensionInstaller] Auto-install error: {ext_err}")

    server = None
    target_port = port
    for p in range(target_port, target_port + 10):
        try:
            server = HTTPServer(("", p), AIStudioBridgeHandler)
            target_port = p
            break
        except OSError:
            continue

    if not server:
        print(f"[AI Studio Bridge] Error: Could not bind server to any port from {port} to {port+10}")
        return None

    lan_ip = _get_local_lan_ip()
    print(f"[AI Studio Bridge] JARVIS Remote Hub Server Active:")
    print(f"  -> Local:   http://127.0.0.1:{target_port}/remote/")
    print(f"  -> Network: http://{lan_ip}:{target_port}/remote/")

    # Auto-launch Cloudflare HTTPS Global Tunnel
    try:
        from actions.remote_desktop.global_tunnel_manager import start_cloudflare_tunnel
        threading.Thread(
            target=start_cloudflare_tunnel,
            kwargs={"local_port": target_port, "auto_send_telegram": True},
            daemon=True,
            name="CloudflareTunnel"
        ).start()
    except Exception as tunnel_err:
        print(f"[AI Studio Bridge] ⚠️ Tunnel start error: {tunnel_err}")

    def _run():
        try:
            server.serve_forever()
        except Exception:
            pass

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return server
