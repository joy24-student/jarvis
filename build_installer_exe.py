"""
build_installer_exe.py
======================
Builds a standalone executable or installer package for JARVIS MARK XXXIX using PyInstaller.
"""
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

def build_exe():
    print("[JARVIS Builder] Checking PyInstaller...")
    try:
        import PyInstaller
    except ImportError:
        print("[JARVIS Builder] Installing PyInstaller...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)

    print("[JARVIS Builder] Compiling JARVIS MARK XXXIX into standalone Windows EXE...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--onedir",
        "--windowed",
        "--name=JARVIS_AI_Assistant",
        "--add-data=config;config",
        "--add-data=actions;actions",
        "--add-data=agent;agent",
        "--add-data=core;core",
        "main.py"
    ]
    subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    print("\n✅ Build complete! Executable located in dist/JARVIS_AI_Assistant/JARVIS_AI_Assistant.exe")

if __name__ == "__main__":
    build_exe()
