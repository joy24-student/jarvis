from __future__ import annotations
import asyncio
import json
import logging
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

logger = logging.getLogger(__name__)

class TelegramBot:
    def __init__(self, token: str = "", chat_id: str = ""):
        self.token = token.strip()
        self.chat_id = chat_id.strip()
        self._running = False
        self._last_update_id = 0
        self._command_callback = None
        self._button_callback = None

    def set_credentials(self, token: str, chat_id: str):
        self.token = token.strip()
        self.chat_id = chat_id.strip()
        print(f"[Telegram Bot] Credentials updated: Chat ID={self.chat_id}")

    def send_message(self, text: str, chat_id: str | None = None, reply_markup: dict | None = None) -> bool:
        cid = (chat_id or self.chat_id).strip()
        if not self.token or not cid:
            print("[Telegram Bot] Cannot send message: Token or Chat ID missing.")
            return False

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload_data = {"chat_id": cid, "text": text}
        if reply_markup:
            payload_data["reply_markup"] = reply_markup

        payload = json.dumps(payload_data).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})

        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("ok", False)
        except Exception as e:
            print(f"[Telegram Bot] Send Error: {e}")
            return False

    def send_workflow_completion_buttons(self, summary_text: str, chat_id: str | None = None) -> bool:
        """Sends an interactive Telegram completion alert with next step buttons."""
        buttons = {
            "inline_keyboard": [
                [
                    {"text": "🚀 Speak Next Task", "callback_data": "btn_next_task"},
                    {"text": "📸 Take Screenshot", "callback_data": "btn_take_screenshot"}
                ],
                [
                    {"text": "📊 View Pipeline Status", "callback_data": "btn_workflow_status"},
                    {"text": "🔒 Lock Child PC", "callback_data": "btn_lock_pc"}
                ]
            ]
        }
        text = f"🤖 *JARVIS Industrial AI Follow-up Call*\n\n{summary_text}\n\n*What is your next task, sir? Select below or reply with voice/text!*"
        return self.send_message(text, chat_id=chat_id, reply_markup=buttons)

    def send_action_buttons(self, text: str, chat_id: str | None = None) -> bool:
        """Sends a message with interactive inline buttons."""
        buttons = {
            "inline_keyboard": [
                [
                    {"text": "Run Next Task", "callback_data": "btn_run_next"},
                    {"text": "Commit to Git", "callback_data": "btn_git_commit"}
                ],
                [
                    {"text": "Cross-AI Synthesize", "callback_data": "btn_cross_ai"},
                    {"text": "Pause Loop", "callback_data": "btn_pause"}
                ]
            ]
        }
        return self.send_message(text, chat_id=chat_id, reply_markup=buttons)

    def send_photo(self, photo_bytes: bytes, caption: str = "", chat_id: str | None = None) -> bool:
        cid = (chat_id or self.chat_id).strip()
        if not self.token or not cid or not photo_bytes:
            return False

        url = f"https://api.telegram.org/bot{self.token}/sendPhoto"
        boundary = "----JARVISFormBoundary7MA4YWxkTrZu0gW"
        
        body = []
        body.append(f"--{boundary}".encode("utf-8"))
        body.append(f'Content-Disposition: form-data; name="chat_id"'.encode("utf-8"))
        body.append(b"")
        body.append(cid.encode("utf-8"))

        if caption:
            body.append(f"--{boundary}".encode("utf-8"))
            body.append(f'Content-Disposition: form-data; name="caption"'.encode("utf-8"))
            body.append(b"")
            body.append(caption.encode("utf-8"))

        body.append(f"--{boundary}".encode("utf-8"))
        body.append(f'Content-Disposition: form-data; name="photo"; filename="screenshot.png"'.encode("utf-8"))
        body.append(b"Content-Type: image/png")
        body.append(b"")
        body.append(photo_bytes)
        body.append(f"--{boundary}--".encode("utf-8"))

        payload = b"\r\n".join(body)
        headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
        req = urllib.request.Request(url, data=payload, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("ok", False)
        except Exception as e:
            print(f"[Telegram Bot] Send Photo Error: {e}")
            return False

    def answer_callback_query(self, callback_query_id: str, text: str = "Received"):
        url = f"https://api.telegram.org/bot{self.token}/answerCallbackQuery"
        payload = json.dumps({"callback_query_id": callback_query_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                pass
        except Exception:
            pass

    def start_polling(self, command_callback, button_callback=None):
        self._command_callback = command_callback
        self._button_callback = button_callback
        self._running = True
        asyncio.create_task(self._poll_loop())
        print("[Telegram Bot] Polling loop started with button & voice support.")

    def stop_polling(self):
        self._running = False

    async def _poll_loop(self):
        while self._running:
            if not self.token:
                await asyncio.sleep(5)
                continue

            url = f"https://api.telegram.org/bot{self.token}/getUpdates?offset={self._last_update_id + 1}&timeout=10"
            try:
                loop = asyncio.get_event_loop()
                req = urllib.request.Request(url)
                
                def _fetch():
                    try:
                        with urllib.request.urlopen(req, timeout=12) as resp:
                            return json.loads(resp.read().decode("utf-8"))
                    except Exception:
                        return None

                data = await loop.run_in_executor(None, _fetch)
                if data and data.get("ok") and data.get("result"):
                    for update in data["result"]:
                        self._last_update_id = max(self._last_update_id, update["update_id"])
                        
                        # Handle Callback Query (Buttons)
                        if "callback_query" in update:
                            cb = update["callback_query"]
                            cb_id = cb["id"]
                            cb_data = cb.get("data", "")
                            chat_id = str(cb["message"]["chat"]["id"])
                            self.answer_callback_query(cb_id, text=f"Processing {cb_data}")
                            if self._button_callback:
                                if asyncio.iscoroutinefunction(self._button_callback):
                                    await self._button_callback(cb_data, chat_id)
                                else:
                                    self._button_callback(cb_data, chat_id)
                            continue

                        # Handle Message (Text / Voice)
                        msg = update.get("message")
                        if msg:
                            chat_id = str(msg["chat"]["id"])
                            if "text" in msg:
                                text = msg["text"].strip()
                                print(f"[Telegram Bot] Received text command from Telegram ({chat_id}): {text}")
                                if self._command_callback:
                                    if asyncio.iscoroutinefunction(self._command_callback):
                                        await self._command_callback(text, chat_id)
                                    else:
                                        self._command_callback(text, chat_id)

            except Exception:
                pass
            await asyncio.sleep(2)

telegram_bot = TelegramBot()
