# launch_remote_hub.py
import sys
import time
import threading
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from actions.ai_studio_bridge import start_bridge_server, _get_local_lan_ip
from actions.remote_desktop.global_tunnel_manager import start_cloudflare_tunnel

if __name__ == "__main__":
    port = 5050
    auto_tunnel = "--no-tunnel" not in sys.argv

    print("=========================================================")
    print("      JARVIS Remote Desktop Control Hub Launcher          ")
    print("=========================================================")
    
    server = start_bridge_server(port=port)
    if not server:
        print("[Launcher] Error starting remote server.")
        sys.exit(1)

    lan_ip = _get_local_lan_ip()
    local_url = f"http://localhost:{port}/remote/"
    network_url = f"http://{lan_ip}:{port}/remote/"

    print("\n[OK] Remote Desktop Server is running!")
    print(f"    🏠 Local PC URL:      {local_url}")
    print(f"    📱 Same Wi-Fi URL:    {network_url}")
    print("=========================================================")

    if auto_tunnel:
        print("[Launcher] Auto-starting Cloudflare Global Tunnel & Telegram Dispatcher...\n")
        tunnel_thread = threading.Thread(
            target=start_cloudflare_tunnel,
            kwargs={"local_port": port, "auto_send_telegram": True},
            daemon=True
        )
        tunnel_thread.start()

    # Automatically open local browser
    try:
        webbrowser.open(local_url)
    except Exception:
        pass

    print("\nPress Ctrl+C to stop the remote desktop server.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[!] Remote Desktop Server stopped.")
