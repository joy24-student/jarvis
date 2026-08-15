# actions/remote_desktop/global_tunnel_manager.py
import subprocess
import re
import sys
import time
import json
import threading
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from actions.telegram_bot import telegram_bot

API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
_active_tunnel_url: str | None = None

def _load_tg_config():
    if API_CONFIG_PATH.exists():
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            token = d.get("telegram_bot_token", "")
            chat_id = d.get("telegram_chat_id", "")
            if token and chat_id:
                telegram_bot.set_credentials(token, chat_id)
                return True
        except Exception as e:
            print(f"[Tunnel Manager] Error loading TG config: {e}")
    return False

def get_active_tunnel_url() -> str | None:
    global _active_tunnel_url
    return _active_tunnel_url

def send_telegram_remote_url(url: str):
    _load_tg_config()
    if not telegram_bot.token or not telegram_bot.chat_id:
        print("\n[Telegram] Note: Set 'telegram_bot_token' and 'telegram_chat_id' in config/api_keys.json to receive automatic URL alerts on Telegram.")
        return False

    message = (
        "🤖 *JARVIS Remote Desktop Control Hub Active!*\n\n"
        "🌐 *Global Access HTTPS URL:*\n"
        f"`{url}`\n\n"
        "📱 Open this link on your smartphone or tablet browser anywhere in the world."
    )
    
    reply_markup = {
        "inline_keyboard": [
            [{"text": "🌐 Open Remote Control", "url": url}]
        ]
    }

    print(f"\n[Telegram] Sending Global Access URL to Telegram (Chat ID: {telegram_bot.chat_id})...")
    success = telegram_bot.send_message(message, reply_markup=reply_markup)
    if success:
        print("[Telegram] ✅ Notification sent successfully to Telegram!")
    else:
        print("[Telegram] ❌ Failed to send Telegram message. Please check token & chat ID.")
    return success

def _find_cloudflared_exe() -> str | None:
    import shutil
    p = shutil.which("cloudflared")
    if p:
        return p
    appdata = Path.home() / "AppData" / "Local" / "npm-cache" / "_npx"
    if appdata.exists():
        for ex in appdata.glob("**/cloudflared.exe"):
            if ex.is_file():
                return str(ex)
    return None


def start_cloudflare_tunnel(local_port: int = 5050, auto_send_telegram: bool = True):
    global _active_tunnel_url
    print(f"\n[Tunnel Manager] Requesting Cloudflare HTTPS Tunnel for localhost:{local_port}...")
    
    exe = _find_cloudflared_exe()
    if exe:
        cmd = [exe, "tunnel", "--url", f"http://localhost:{local_port}"]
    else:
        npx_bin = "npx.cmd" if sys.platform == "win32" else "npx"
        cmd = [npx_bin, "-y", "cloudflared", "tunnel", "--url", f"http://localhost:{local_port}"]
    
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True,
            shell=(sys.platform == "win32" and not exe)
        )

        url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")

        while True:
            line = proc.stdout.readline()
            if not line:
                if proc.poll() is not None:
                    break
                time.sleep(0.1)
                continue
            print(line, end="", flush=True)
            match = url_pattern.search(line)
            if match and not _active_tunnel_url:
                _active_tunnel_url = match.group(0)
                print(f"\n=========================================================", flush=True)
                print(f"[Tunnel Manager] GLOBAL HTTPS URL GENERATED SUCCESSFULLY:", flush=True)
                print(f"  -> URL: {_active_tunnel_url}", flush=True)
                print(f"=========================================================\n", flush=True)
                
                if auto_send_telegram:
                    threading.Thread(target=send_telegram_remote_url, args=(_active_tunnel_url,), daemon=True).start()

    except Exception as e:
        print(f"[Tunnel Manager] Error running Cloudflare Tunnel: {e}")

if __name__ == "__main__":
    start_cloudflare_tunnel(local_port=5050 if len(sys.argv) < 2 else int(sys.argv[1]))
