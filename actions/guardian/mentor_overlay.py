# actions/guardian/mentor_overlay.py
import urllib.parse
import webbrowser
import threading
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

def speak_text_async(text: str):
    def _speak():
        try:
            cmd = f'PowerShell -Command "Add-Type –AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak(\'{text.replace("\'", "")}\')"'
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        except Exception:
            pass
    threading.Thread(target=_speak, daemon=True).start()

def show_mentor_guidance_window(trigger_type: str, details: str, voice_enabled: bool = True):
    """
    Launch animated, colorful, interactive JARVIS AI Mentor overlay window with micro-interactions & alternative choices.
    """
    query = urllib.parse.urlencode({
        "trigger": trigger_type,
        "details": details
    })
    
    # URL to local animated HTML overlay
    url = f"http://localhost:5050/remote/mentor_overlay.html?{query}"
    
    def _launch():
        try:
            # Launch in app mode via Chrome/Edge for borderless animated overlay window, or fallback to default browser
            cmd = f'start msedge --app="{url}" || start chrome --app="{url}" || start {url}'
            subprocess.run(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            webbrowser.open(url)

    threading.Thread(target=_launch, daemon=True).start()

if __name__ == "__main__":
    show_mentor_guidance_window("APP_LIMIT", "Roblox (Limit: 60 mins)", True)
