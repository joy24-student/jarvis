"""
JARVIS Supreme Orchestrator v7 - Universal Cross-Device Clipboard Sync
======================================================================
Real-time synchronization of system clipboard with Telegram Bot and
the Mobile Remote Web Hub. Supports text and image content.

Features:
- Monitor local clipboard and push changes to Telegram
- Receive text from Telegram and paste it to local clipboard
- Sync clipboard to/from Mobile Remote Hub via REST
- Clipboard history with last 50 entries

Usage:
    clipboard_sync.push_clipboard_to_telegram()  -> Push current clipboard to Telegram
    clipboard_sync.set_from_telegram(text)        -> Set local clipboard from Telegram message
    clipboard_sync.start_auto_sync(interval=3)    -> Start background clipboard watcher
    clipboard_sync.stop_auto_sync()               -> Stop the watcher
    clipboard_sync.get_history()                  -> List last 50 clipboard entries
"""
from __future__ import annotations
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
CLIPBOARD_HISTORY_PATH = BASE_DIR / "config" / "clipboard_history.json"
MAX_HISTORY = 50


class ClipboardSync:
    """Cross-device clipboard synchronization engine."""

    def __init__(self):
        self._last_clipboard_text: str = ""
        self._history: list[dict] = self._load_history()
        self._sync_thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._on_change_callbacks: list[Callable[[str], None]] = []

    def _log(self, msg: str):
        print(f"[ClipboardSync] {msg}")

    def _load_history(self) -> list[dict]:
        try:
            if CLIPBOARD_HISTORY_PATH.exists():
                return json.loads(CLIPBOARD_HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
        return []

    def _save_history(self):
        try:
            CLIPBOARD_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
            CLIPBOARD_HISTORY_PATH.write_text(
                json.dumps(self._history[-MAX_HISTORY:], indent=2),
                encoding="utf-8"
            )
        except Exception:
            pass

    def _add_to_history(self, text: str, source: str = "local"):
        """Add entry to clipboard history."""
        entry = {
            "text": text[:2000],  # Cap at 2000 chars
            "source": source,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "length": len(text),
        }
        self._history.append(entry)
        if len(self._history) > MAX_HISTORY:
            self._history = self._history[-MAX_HISTORY:]
        self._save_history()

    # ── System Clipboard Read/Write ─────────────────────────────────────────────
    def get_clipboard_text(self) -> str:
        """Read current system clipboard text."""
        # Method 1: pyperclip
        try:
            import pyperclip
            return pyperclip.paste() or ""
        except ImportError:
            pass

        # Method 2: tkinter (Windows)
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            text = root.clipboard_get()
            root.destroy()
            return text or ""
        except Exception:
            pass

        # Method 3: Windows ctypes
        try:
            import ctypes
            CF_UNICODETEXT = 13
            if not ctypes.windll.user32.OpenClipboard(0):
                return ""
            try:
                handle = ctypes.windll.user32.GetClipboardData(CF_UNICODETEXT)
                if not handle:
                    return ""
                ptr = ctypes.windll.kernel32.GlobalLock(handle)
                text = ctypes.wstring_at(ptr)
                ctypes.windll.kernel32.GlobalUnlock(handle)
                return text or ""
            finally:
                ctypes.windll.user32.CloseClipboard()
        except Exception:
            pass

        return ""

    def set_clipboard_text(self, text: str) -> bool:
        """Set system clipboard text."""
        self._log(f"Setting clipboard: '{text[:50]}...' ({len(text)} chars)")

        # Method 1: pyperclip
        try:
            import pyperclip
            pyperclip.copy(text)
            return True
        except ImportError:
            pass

        # Method 2: tkinter
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            root.clipboard_clear()
            root.clipboard_append(text)
            root.update()
            root.destroy()
            return True
        except Exception:
            pass

        # Method 3: Windows ctypes
        try:
            import ctypes
            CF_UNICODETEXT = 13
            GMEM_MOVEABLE = 0x0002
            text_bytes = (text + "\0").encode("utf-16-le")
            h = ctypes.windll.kernel32.GlobalAlloc(GMEM_MOVEABLE, len(text_bytes))
            ptr = ctypes.windll.kernel32.GlobalLock(h)
            ctypes.memmove(ptr, text_bytes, len(text_bytes))
            ctypes.windll.kernel32.GlobalUnlock(h)
            if ctypes.windll.user32.OpenClipboard(0):
                ctypes.windll.user32.EmptyClipboard()
                ctypes.windll.user32.SetClipboardData(CF_UNICODETEXT, h)
                ctypes.windll.user32.CloseClipboard()
                return True
        except Exception as e:
            self._log(f"Clipboard set error: {e}")

        return False

    # ── Telegram Integration ────────────────────────────────────────────────────
    def _get_telegram_bot(self):
        try:
            from actions.telegram_bot import telegram_bot
            return telegram_bot
        except Exception:
            return None

    def push_clipboard_to_telegram(self) -> tuple[bool, str]:
        """Read current clipboard and send it to Telegram."""
        text = self.get_clipboard_text()
        if not text:
            return False, "Clipboard is empty."

        bot = self._get_telegram_bot()
        if not bot or not (bot.token and bot.chat_id):
            return False, "Telegram bot not configured."

        self._log(f"Pushing clipboard to Telegram ({len(text)} chars)")
        preview = text[:300] + ("..." if len(text) > 300 else "")
        msg = f"[Clipboard Sync] Content ({len(text)} chars):\n\n{preview}"
        ok = bot.send_message(msg)
        if ok:
            self._add_to_history(text, source="pushed_to_telegram")
        return ok, "Clipboard pushed to Telegram." if ok else "Telegram send failed."

    def set_from_telegram(self, text: str) -> tuple[bool, str]:
        """Set local clipboard from a Telegram message."""
        self._log(f"Setting clipboard from Telegram: '{text[:50]}'")
        ok = self.set_clipboard_text(text)
        if ok:
            self._add_to_history(text, source="from_telegram")
            # Notify via Telegram
            bot = self._get_telegram_bot()
            if bot and bot.token and bot.chat_id:
                bot.send_message(f"[Clipboard Sync] Set clipboard from Telegram: '{text[:80]}'")
        return ok, "Clipboard set from Telegram." if ok else "Failed to set clipboard."

    # ── REST API Payloads (for Mobile Hub) ─────────────────────────────────────
    def get_clipboard_payload(self) -> dict:
        """Return clipboard content as a REST-safe JSON payload."""
        text = self.get_clipboard_text()
        return {
            "status": "ok",
            "text": text,
            "length": len(text),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def set_clipboard_from_payload(self, payload: dict) -> dict:
        """Set clipboard from a REST payload dict containing 'text'."""
        text = payload.get("text", "")
        ok = self.set_clipboard_text(text)
        if ok:
            self._add_to_history(text, source="mobile_hub")
        return {"status": "ok" if ok else "error", "text_length": len(text)}

    # ── History ─────────────────────────────────────────────────────────────────
    def get_history(self) -> list[dict]:
        """Return last N clipboard history entries."""
        return self._history[-MAX_HISTORY:]

    def clear_history(self) -> bool:
        """Clear clipboard history."""
        self._history = []
        self._save_history()
        return True

    def search_history(self, query: str) -> list[dict]:
        """Search clipboard history for a keyword."""
        q = query.lower()
        return [e for e in self._history if q in e.get("text", "").lower()]

    # ── Auto-Sync Background Watcher ────────────────────────────────────────────
    def register_change_callback(self, callback: Callable[[str], None]):
        """Register a callback to be called whenever the clipboard changes."""
        self._on_change_callbacks.append(callback)

    def start_auto_sync(self, interval_seconds: float = 3.0, push_to_telegram: bool = False):
        """
        Start background clipboard watcher.
        Detects changes and optionally pushes to Telegram automatically.
        """
        if self._running:
            self._log("Auto-sync already running.")
            return

        self._running = True
        self._last_clipboard_text = self.get_clipboard_text()

        def _watcher():
            self._log(f"Auto-sync started (interval={interval_seconds}s)")
            while self._running:
                try:
                    current = self.get_clipboard_text()
                    if current and current != self._last_clipboard_text:
                        self._log(f"Clipboard changed: '{current[:60]}...'")
                        self._last_clipboard_text = current
                        self._add_to_history(current, source="local_change")
                        for cb in self._on_change_callbacks:
                            try:
                                cb(current)
                            except Exception:
                                pass
                        if push_to_telegram:
                            self.push_clipboard_to_telegram()
                except Exception as e:
                    self._log(f"Watcher error: {e}")
                time.sleep(interval_seconds)

        self._sync_thread = threading.Thread(target=_watcher, daemon=True, name="ClipboardSyncWatcher")
        self._sync_thread.start()

    def stop_auto_sync(self):
        """Stop the background clipboard watcher."""
        self._running = False
        self._log("Auto-sync stopped.")

    @property
    def is_running(self) -> bool:
        """Check if auto-sync is active."""
        return self._running

    # ── Quick Utilities ─────────────────────────────────────────────────────────
    def copy_file_content(self, file_path: str) -> tuple[bool, str]:
        """Read a file and copy its content to clipboard."""
        try:
            text = Path(file_path).read_text(encoding="utf-8")
            ok = self.set_clipboard_text(text)
            return ok, f"File content ({len(text)} chars) copied to clipboard." if ok else "Failed."
        except Exception as e:
            return False, f"Error reading file: {e}"

    def paste_to_file(self, file_path: str, append: bool = False) -> tuple[bool, str]:
        """Paste current clipboard content to a file."""
        try:
            text = self.get_clipboard_text()
            p = Path(file_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            mode = "a" if append else "w"
            with open(str(p), mode, encoding="utf-8") as f:
                f.write(text)
            return True, f"Clipboard pasted to {file_path} ({len(text)} chars)."
        except Exception as e:
            return False, f"Error writing file: {e}"

    def get_status(self) -> dict:
        """Return sync engine status."""
        text = self.get_clipboard_text()
        return {
            "running": self._running,
            "history_count": len(self._history),
            "current_clipboard_length": len(text),
            "current_clipboard_preview": text[:100] if text else "",
        }


# Singleton
clipboard_sync = ClipboardSync()
