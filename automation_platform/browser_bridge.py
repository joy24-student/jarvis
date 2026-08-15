"""
BrowserBridgeServer — Async WebSocket Server on 127.0.0.1:8765.
Connects Chrome Extension directly to JARVIS automation platform.
"""
from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from typing import Any, Callable, Dict, Optional, List


class BrowserBridgeServer:
    """Manages WebSocket connection with JARVIS Chrome Extension."""
    _instance: Optional["BrowserBridgeServer"] = None

    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        BrowserBridgeServer._instance = self
        self.host = host
        self.port = port
        self.clients = set()
        self.is_connected = False

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None

        # Event queues & response waiters
        self._pending_commands: Dict[str, asyncio.Future] = {}
        self._last_ai_stream: Dict[str, Any] = {}
        self._last_page_load: Dict[str, Any] = {}
        self._last_form_submit: Dict[str, Any] = {}

        # Event callbacks: {event_type: [callbacks]}
        self._listeners: Dict[str, List[Callable[[dict], None]]] = {}

    @classmethod
    def get_instance(cls) -> "BrowserBridgeServer":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ──────────────────────────────────────────────────────────────────────────
    # SERVER LIFECYCLE
    # ──────────────────────────────────────────────────────────────────────────
    def start(self):
        """Starts the WebSocket server in a background daemon thread."""
        if self._thread and self._thread.is_alive():
            return

        def _run_server():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)

            async def _main():
                import websockets
                async with websockets.serve(self._handle_client, self.host, self.port):
                    print(f"[BrowserBridge] WebSocket server running on ws://{self.host}:{self.port}")
                    await asyncio.Future()  # keep running

            try:
                self._loop.run_until_complete(_main())
            except Exception as e:
                print(f"[BrowserBridge Error] Could not start WebSocket server: {e}")

        self._thread = threading.Thread(target=_run_server, daemon=True)
        self._thread.start()


    async def _handle_client(self, websocket, path=None):
        was_connected = self.is_connected
        self.clients.add(websocket)
        self.is_connected = True
        if not was_connected:
            print(f"[BrowserBridge] Extension connected from {websocket.remote_address}")

        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    self._on_message_received(data, websocket)
                except Exception as e:
                    print(f"[BrowserBridge] Error handling message: {e}")
        except Exception:
            pass
        finally:
            self.clients.remove(websocket)
            self.is_connected = len(self.clients) > 0
            if not self.is_connected:
                print("[BrowserBridge] Extension disconnected")

    def _on_message_received(self, data: dict, websocket):
        mtype = data.get("type", "")

        if mtype == "PING":
            return

        elif mtype == "REGISTER_EXTENSION":
            pass  # Silent registration

        elif mtype == "COMMAND_RESPONSE":
            cmd_id = data.get("command_id")
            if cmd_id and cmd_id in self._pending_commands:
                fut = self._pending_commands.pop(cmd_id)
                if not fut.done():
                    fut.set_result(data)

        elif mtype == "AI_STREAM_COMPLETE":
            print(f"[BrowserBridge] AI Stream Complete from {data.get('platform')}: {len(data.get('text', ''))} chars")
            self._last_ai_stream = data
            self._emit_event("AI_STREAM_COMPLETE", data)

        elif mtype == "PAGE_LOADED":
            self._last_page_load = data
            self._emit_event("PAGE_LOADED", data)

        elif mtype == "HISTORY_RECORDED":
            url = data.get("url", "")
            title = data.get("title", "")
            if url:
                self._log_history_to_db(url, title)

        elif mtype == "SAFETY_BLOCKED":
            url = data.get("url", "")
            reason = data.get("reason", "")
            print(f"[JARVIS Safety Shield] Blocked access to {url} ({reason})")
            self._emit_event("SAFETY_BLOCKED", data)

        elif mtype == "AUTONOMOUS_PATTERN_LOGGED":
            self._log_autonomous_pattern(data)
            self._emit_event("AUTONOMOUS_PATTERN_LOGGED", data)

        elif mtype == "NOTIFICATION_READ":
            title = data.get("title", "")
            body = data.get("body", "")
            print(f"[JARVIS Notification Reader] 🔔 {title}: {body[:60]}")
            self._emit_event("NOTIFICATION_READ", data)

        elif mtype == "NETWORK_API_SNIFFED":
            self._emit_event("NETWORK_API_SNIFFED", data)

        elif mtype == "MEDIA_EXTRACTED":
            if data.get("user_requested"):
                imgs = len(data.get("images", []))
                vids = len(data.get("videos", []))
                print(f"[JARVIS Media Extractor] 🎬 Found {imgs} images, {vids} videos")
            self._emit_event("MEDIA_EXTRACTED", data)

        elif mtype == "VISION_CROP_CAPTURED":
            region = data.get("region")
            print(f"[JARVIS Vision Crop] 👁️ Captured region: {region}")
            self._handle_vision_crop(data)
            self._emit_event("VISION_CROP_CAPTURED", data)

        elif mtype == "PAGE_SCANNED_SUMMARY":
            self._emit_event("PAGE_SCANNED_SUMMARY", data)

        # Notify general listeners
        self._emit_event(mtype, data)

    def _handle_vision_crop(self, data: dict):
        """Processes a cropped region sent by the Chrome extension using Gemini Vision OCR."""
        def _process():
            try:
                import base64
                import io
                from PIL import Image

                screenshot_url = data.get("screenshot_data_url", "")
                if not screenshot_url:
                    print("[JARVIS Vision Crop] ⚠️ No screenshot data URL received in payload.")
                    return

                if "," in screenshot_url:
                    _, b64_data = screenshot_url.split(",", 1)
                else:
                    b64_data = screenshot_url

                img_bytes = base64.b64decode(b64_data)
                img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

                region = data.get("region")  # [x, y, w, h]
                viewport = data.get("viewport", {})
                dpr = float(viewport.get("devicePixelRatio", 1.0) or 1.0)

                img_w, img_h = img.size
                vw = float(viewport.get("width", 0) or 0)
                vh = float(viewport.get("height", 0) or 0)

                if vw > 0 and vh > 0:
                    scale_x = img_w / vw
                    scale_y = img_h / vh
                else:
                    scale_x = dpr
                    scale_y = dpr

                if region and len(region) == 4:
                    x, y, w, h = region
                    x1 = max(0, int(x * scale_x))
                    y1 = max(0, int(y * scale_y))
                    x2 = min(img_w, int((x + w) * scale_x))
                    y2 = min(img_h, int((y + h) * scale_y))

                    if x2 > x1 + 5 and y2 > y1 + 5:
                        img = img.crop((x1, y1, x2, y2))

                # Analyze crop using ScreenVisionOCR
                from actions.supreme.screen_vision_ocr import ScreenVisionOCR
                ocr = ScreenVisionOCR()
                
                url = data.get("url", "")
                title = data.get("tabTitle", "")
                prompt = (
                    f"Analyze this cropped image region captured from web page '{title}' ({url}). "
                    f"Describe what is displayed, read any visible text, data, code, or equations, and summarize key technical details concisely. "
                    f"Be direct, smart, and helpful like Iron Man's JARVIS AI. Address the user as 'sir'."
                )
                
                print("[JARVIS Vision Crop] 🧠 Analyzing cropped region with Gemini Vision...")
                ok, response = ocr.analyze_screen(prompt, img=img)
                if not ok or not response:
                    response = "Sir, I was unable to analyze the cropped image region."

                clean_resp = response.strip()
                print(f"[JARVIS Vision Crop Result] 💬 {clean_resp}")

                # Save cropped screenshot locally for reference
                try:
                    from pathlib import Path
                    crop_dir = Path("config/screenshots")
                    crop_dir.mkdir(parents=True, exist_ok=True)
                    crop_path = crop_dir / f"crop_{int(time.time())}.jpg"
                    img.save(crop_path, quality=85)
                    print(f"[JARVIS Vision Crop] 💾 Saved crop artifact to: {crop_path}")
                except Exception:
                    pass

                # Broadcast result back to browser extension for Chrome Notifications
                self.broadcast({
                    "type": "VISION_CROP_RESULT",
                    "action": "VISION_CROP_RESULT",
                    "result": clean_resp,
                    "url": url,
                    "title": title
                })

                # Notify Python UI / voice player callback if registered
                if hasattr(self, "on_crop_result") and callable(self.on_crop_result):
                    try:
                        self.on_crop_result(clean_resp, data)
                    except Exception as cb_err:
                        print(f"[JARVIS Vision Crop] Callback error: {cb_err}")

            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[JARVIS Vision Crop Error] ❌ Failed to analyze crop: {e}")

        threading.Thread(target=_process, daemon=True, name="VisionCropProcessor").start()

    def broadcast(self, payload: dict):
        """Broadcasts a JSON message to all connected Chrome extension clients."""
        if not self.clients or not self._loop:
            return
        msg_str = json.dumps(payload)
        asyncio.run_coroutine_threadsafe(
            asyncio.gather(*[client.send(msg_str) for client in self.clients], return_exceptions=True),
            self._loop
        )

    def download_page_media(self, timeout: float = 10.0) -> dict:
        """Commands Chrome extension to scan and download all high-res page media."""
        return self.send_command_sync("EXTRACT_MEDIA", timeout=timeout)

    def trigger_vision_crop(self, timeout: float = 5.0) -> dict:
        """Triggers interactive vision crop overlay in active browser tab."""
        return self.send_command_sync("TRIGGER_VISION_CROP", timeout=timeout)

    def get_browser_history(self, query: str = "", limit: int = 50, timeout: float = 5.0) -> dict:
        """Fetches browser history via Chrome Extension API, falling back to local SQLite storage."""
        if self.is_connected:
            res = self.send_command_sync("GET_HISTORY", {"query": query, "limit": limit}, timeout=timeout)
            if res.get("success") and "history" in res:
                return res
        # Fallback to local SQLite history DB or Chrome profile History file
        db_items = self.get_history_from_db(query=query, limit=limit)
        if not db_items:
            try:
                from actions.integrations.browser_history_inspector import browser_history_inspector
                domains = browser_history_inspector.get_top_history_domains(limit=limit)
                db_items = [{"title": domain, "url": f"https://{domain}", "visitCount": count} for domain, count in domains]
            except Exception:
                pass
        return {"success": True, "history": db_items, "source": "local_storage"}

    def get_history_from_db(self, query: str = "", limit: int = 50) -> list[dict]:
        """Queries recorded browsing history from local SQLite DB."""
        try:
            import sqlite3
            from pathlib import Path
            db_path = Path("config/jarvis_browser_history.db")
            if not db_path.exists():
                return []
            with sqlite3.connect(db_path) as conn:
                conn.row_factory = sqlite3.Row
                if query.strip():
                    q = f"%{query.strip()}%"
                    rows = conn.execute(
                        "SELECT url, title, visited_at FROM history WHERE url LIKE ? OR title LIKE ? ORDER BY id DESC LIMIT ?",
                        (q, q, limit)
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT url, title, visited_at FROM history ORDER BY id DESC LIMIT ?",
                        (limit,)
                    ).fetchall()
                return [dict(r) for r in rows]
        except Exception as e:
            print(f"[BrowserBridge] DB history error: {e}")
            return []


    def _log_history_to_db(self, url: str, title: str):
        """Saves visited page to JARVIS history storage."""
        try:
            from pathlib import Path
            import sqlite3
            db_path = Path("config/jarvis_browser_history.db")
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(db_path) as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT, visited_at TEXT)"
                )
                conn.execute(
                    "INSERT INTO history (url, title, visited_at) VALUES (?, ?, datetime('now'))",
                    (url, title)
                )
        except Exception:
            pass

    def _log_autonomous_pattern(self, data: dict):
        """Ingests learned user web sequence into AI Training Engine & SQLite pattern store."""
        def _process():
            try:
                domain = data.get("domain", "")
                seq = data.get("sequence", [])
                if not domain or not seq:
                    return

                # Ingest pattern into AI Training Engine Knowledge Base
                from actions.macro_engine.ai_training_engine import ai_training_engine
                ai_training_engine.train_from_macro_session({
                    "steps": [
                        {
                            "url": data.get("url", f"https://{domain}"),
                            "type": step.get("action"),
                            "selectors": [step.get("selector")],
                            "text": step.get("text", ""),
                            "reason_description": f"User {step.get('action')} on '{step.get('text', step.get('selector'))}'"
                        }
                        for step in seq
                    ]
                })

                # Store sequence transaction in SQLite DB
                import sqlite3
                from pathlib import Path
                db_path = Path("config/jarvis_learned_patterns.db")
                db_path.parent.mkdir(parents=True, exist_ok=True)
                with sqlite3.connect(db_path) as conn:
                    conn.execute(
                        "CREATE TABLE IF NOT EXISTS patterns (id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT, url TEXT, sequence_json TEXT, timestamp TEXT)"
                    )
                    conn.execute(
                        "INSERT INTO patterns (domain, url, sequence_json, timestamp) VALUES (?, ?, ?, datetime('now'))",
                        (domain, data.get("url", ""), json.dumps(seq))
                    )
            except Exception:
                pass

        threading.Thread(target=_process, daemon=True, name="PatternIngestor").start()

    def open_url(self, url: str, timeout: float = 5.0) -> dict:
        """Tells Chrome extension to open any URL in a new browser tab."""
        return self.send_command_sync("OPEN_TAB", {"url": url, "active": True}, timeout=timeout)

    def open_tab(self, url: str, active: bool = True, timeout: float = 5.0) -> dict:
        """Opens a new tab with specified URL."""
        return self.send_command_sync("OPEN_TAB", {"url": url, "active": active}, timeout=timeout)

    def close_tab(self, timeout: float = 5.0) -> dict:
        """Closes the currently active browser tab."""
        return self.send_command_sync("CLOSE_TAB", timeout=timeout)

    def switch_tab(self, match_title_or_url: str, timeout: float = 5.0) -> dict:
        """Switches focus to tab matching URL or title keyword."""
        return self.send_command_sync("SWITCH_TAB", {"match": match_title_or_url}, timeout=timeout)

    def smart_switch_or_open(self, match_query: str, timeout: float = 5.0) -> dict:
        """
        Smart Tab Switcher & Navigator:
        1. Tries switching to active open tab matching match_query (including Chrome history fallback).
        2. If extension is offline, queries local SQLite history DB and opens top match.
        3. If no history match, opens URL in browser.
        """
        if self.is_connected:
            res = self.send_command_sync("SWITCH_TAB", {"match": match_query}, timeout=timeout)
            if res.get("success"):
                return res

        # Check local DB history fallback
        hist = self.get_history_from_db(query=match_query, limit=5)
        if hist:
            top_url = hist[0].get("url")
            top_title = hist[0].get("title", top_url)
            from actions.browser_control import _navigate_active_browser
            nav_msg = _navigate_active_browser(top_url)
            return {"success": True, "message": f"Opened from history: {top_title} ({nav_msg})"}

        from actions.browser_control import _navigate_active_browser
        url = match_query if match_query.startswith("http") else f"https://www.google.com/search?q={match_query}"
        nav_msg = _navigate_active_browser(url)
        return {"success": True, "message": nav_msg}

    def reopen_last_tab(self, timeout: float = 5.0) -> dict:
        """Reopens the most recently visited page from history."""
        if self.is_connected:
            res = self.send_command_sync("REOPEN_LAST_TAB", timeout=timeout)
            if res.get("success"):
                return res

        hist = self.get_history_from_db(query="", limit=5)
        if hist:
            top_url = hist[0].get("url")
            top_title = hist[0].get("title", top_url)
            from actions.browser_control import _navigate_active_browser
            nav_msg = _navigate_active_browser(top_url)
            return {"success": True, "message": f"Reopened from history DB: {top_title} ({nav_msg})"}

        return {"success": False, "error": "No browser history found to reopen"}

    def list_tabs(self, timeout: float = 5.0) -> dict:
        """Lists all open tabs in current browser window."""
        return self.send_command_sync("LIST_TABS", timeout=timeout)

    def reload_tab(self, bypass_cache: bool = False, timeout: float = 5.0) -> dict:
        """Reloads active tab."""
        return self.send_command_sync("RELOAD_TAB", {"bypassCache": bypass_cache}, timeout=timeout)

    def duplicate_tab(self, timeout: float = 5.0) -> dict:
        """Duplicates active tab."""
        return self.send_command_sync("DUPLICATE_TAB", timeout=timeout)

    def maximize_window(self, timeout: float = 5.0) -> dict:
        """Maximize and focus the browser window through the extension API."""
        return self.send_command_sync("MAXIMIZE_WINDOW", timeout=timeout)



    def _emit_event(self, event_type: str, data: dict):
        for cb in self._listeners.get(event_type, []):
            try:
                cb(data)
            except Exception:
                pass

    def add_listener(self, event_type: str, callback: Callable[[dict], None]):
        self._listeners.setdefault(event_type, []).append(callback)

    # ──────────────────────────────────────────────────────────────────────────
    # COMMAND DISPATCHERS (Callable from Python code)
    # ──────────────────────────────────────────────────────────────────────────
    def send_command_sync(self, action: str, params: dict = None, timeout: float = 10.0) -> dict:
        """Sends a command synchronously from any thread and waits for response."""
        if not self.is_connected or not self._loop:
            return {"success": False, "error": "Extension not connected"}

        cmd_id = f"cmd_{uuid.uuid4().hex[:8]}"
        payload = {"id": cmd_id, "action": action, **(params or {})}

        fut = asyncio.run_coroutine_threadsafe(self._send_command_async(cmd_id, payload, timeout), self._loop)
        try:
            return fut.result(timeout=timeout + 1.0)
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_command_async(self, cmd_id: str, payload: dict, timeout: float) -> dict:
        if not self.clients:
            return {"success": False, "error": "No connected extension client"}

        fut = self._loop.create_future()
        self._pending_commands[cmd_id] = fut

        msg_str = json.dumps(payload)
        # Send to all connected extension clients
        await asyncio.gather(*[client.send(msg_str) for client in self.clients], return_exceptions=True)

        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending_commands.pop(cmd_id, None)
            return {"success": False, "error": "Extension command timeout"}

    # ──────────────────────────────────────────────────────────────────────────
    # HIGH-LEVEL HELPER API
    # ──────────────────────────────────────────────────────────────────────────
    def wait_for_ai_complete(self, timeout: float = 60.0, poll_interval: float = 0.5) -> Optional[dict]:
        """Polls until extension emits AI_STREAM_COMPLETE or timeout expires."""
        start_t = time.time()
        initial_timestamp = self._last_ai_stream.get("timestamp", 0)

        while time.time() - start_t < timeout:
            latest = self._last_ai_stream
            if latest and latest.get("timestamp", 0) > initial_timestamp:
                return latest
            time.sleep(poll_interval)
        return None

    def read_dom(self, selector: str = "body", mode: str = "text", timeout: float = 10.0) -> dict:
        """Requests text or HTML content of a CSS selector from extension."""
        return self.send_command_sync("READ_DOM", {"selector": selector, "mode": mode}, timeout=timeout)

    def click_element(self, selector: str, timeout: float = 10.0) -> dict:
        """Triggers click event on CSS selector inside browser tab."""
        return self.send_command_sync("CLICK_ELEMENT", {"selector": selector}, timeout=timeout)

    def locate_semantic(self, target: str, timeout: float = 5.0) -> dict:
        """Locate a visible interactive DOM node from a natural-language target."""
        return self.send_command_sync("LOCATE_SEMANTIC", {"target": target}, timeout=timeout)

    def click_semantic(self, target: str, timeout: float = 5.0) -> dict:
        """Click a natural-language browser target using DOM geometry and semantics."""
        return self.send_command_sync("CLICK_SEMANTIC", {"target": target}, timeout=timeout)

    def list_interactive(self, limit: int = 200, timeout: float = 5.0) -> dict:
        return self.send_command_sync("LIST_INTERACTIVE", {"limit": limit}, timeout=timeout)

    def type_text(self, selector: str, text: str, timeout: float = 10.0) -> dict:
        """Inputs text into CSS selector inside browser tab."""
        return self.send_command_sync("TYPE_TEXT", {"selector": selector, "text": text}, timeout=timeout)

    def ping(self) -> dict:
        """Pings extension tab."""
        return self.send_command_sync("PING", timeout=3.0)
