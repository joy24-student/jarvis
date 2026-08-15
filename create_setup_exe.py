"""
create_setup_exe.py
===================
JARVIS Windows Setup Installer Generator
Builds a single-file Windows setup installer executable (JARVIS_Setup_v6.0.0.exe)
that installs JARVIS directly on any Windows PC as standard desktop software.
"""

import sys
import os
import subprocess
import shutil
from pathlib import Path

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
BUILD_DIR = BASE_DIR / "build"
OUTPUT_EXE = BASE_DIR / "JARVIS_Setup_v6.0.0.exe"


def install_build_tools():
    print("[JARVIS Installer Builder] Verifying build dependencies...")
    try:
        import PyInstaller
    except ImportError:
        print("[JARVIS Installer Builder] Installing PyInstaller...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)


def build_pyinstaller_bundle():
    print("\n[JARVIS Installer Builder] Compiling JARVIS core application bundle...")
    
    spec_content = f"""# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=['{str(BASE_DIR).replace('\\', '/')}'],
    binaries=[],
    datas=[
        ('config', 'config'),
        ('actions', 'actions'),
        ('agent', 'agent'),
        ('core', 'core'),
        ('memory', 'memory'),
        ('requirements.txt', '.'),
        ('ui.py', '.'),
        ('or_client.py', '.'),
    ],
    hiddenimports=[
        'PyQt6', 'PyQt6.QtCore', 'PyQt6.QtGui', 'PyQt6.QtWidgets',
        'google.genai', 'google.generativeai', 'requests', 'pyautogui',
        'pynput', 'pynput.keyboard', 'pynput.mouse', 'yt_dlp', 'pytesseract',
        'mss', 'psutil', 'comtypes', 'pycaw', 'win10toast', 'send2trash',
        'youtube_transcript_api', 'pywinauto', 'pyaudio', 'pyperclip',
        'urllib3', 'sqlite3', 'asyncio', 'websockets'
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=['tkinter'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JARVIS_AI_Assistant',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['{str(BASE_DIR / "config" / "jarvis_icon.ico").replace("\\", "/")}'],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JARVIS_AI_Assistant',
)
"""
    spec_path = BASE_DIR / "JARVIS_AI_Assistant.spec"
    spec_path.write_text(spec_content, encoding="utf-8")

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", str(spec_path)]
    subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    print("[OK] PyInstaller bundle compiled successfully!")


def generate_inno_setup_script():
    iss_content = f"""; Inno Setup Script for JARVIS MARK XXXIX
#define MyAppName "JARVIS AI Assistant"
#define MyAppVersion "6.0.0"
#define MyAppPublisher "FatihMakes / Stark Industries"
#define MyAppURL "https://github.com/FatihMakes/Mark-XXXIX-OR"
#define MyAppExeName "JARVIS_AI_Assistant.exe"

[Setup]
AppId={{{{C5E87D82-209B-4D1E-9C80-55B1C2A544F3}}}}
AppName={{#MyAppName}}
AppVersion={{#MyAppVersion}}
AppPublisher={{#MyAppPublisher}}
AppPublisherURL={{#MyAppURL}}
AppSupportURL={{#MyAppURL}}
AppUpdatesURL={{#MyAppURL}}
DefaultDirName={{autopf}}\\{{#MyAppName}}
DisableProgramGroupPage=yes
OutputBaseFilename=JARVIS_Setup_v6.0.0
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{{string:CreateDesktopIcon}}"; GroupDescription: "{{string:AdditionalIcons}}"; Flags: unchecked

[Files]
Source: "{str(DIST_DIR / 'JARVIS_AI_Assistant').replace('\\', '\\\\')}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{autoprograms}}\\{{#MyAppName}}"; Filename: "{{app}}\\{{#MyAppExeName}}"
Name: "{{autodesktop}}\\{{#MyAppName}}"; Filename: "{{app}}\\{{#MyAppExeName}}"; Tasks: desktopicon

[Run]
Filename: "{{app}}\\{{#MyAppExeName}}"; Description: "{{string:LaunchProgram,JARVIS AI Assistant}}"; Flags: nowait postinstall skipifsilent
"""
    iss_path = BASE_DIR / "jarvis_installer.iss"
    iss_path.write_text(iss_content, encoding="utf-8")
    print(f"[OK] Generated Inno Setup Script: {iss_path}")
    return iss_path


def build_self_extracting_exe_installer():
    """
    Creates a single-file executable setup installer (JARVIS_Setup_v6.0.0.exe)
    that installs JARVIS directly into standard Program Files / AppData directory.
    """
    print("\n[JARVIS Installer Builder] Creating Single-File Setup Executable (JARVIS_Setup_v6.0.0.exe)...")
    
    inno_paths = [
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
    ]
    iscc_exe = next((p for p in inno_paths if os.path.exists(p)), None)
    
    if iscc_exe:
        iss_file = generate_inno_setup_script()
        print(f"[JARVIS Installer Builder] Found Inno Setup Compiler at: {iscc_exe}")
        subprocess.run([iscc_exe, str(iss_file)], check=True)
        setup_exe = DIST_DIR / "JARVIS_Setup_v6.0.0.exe"
        if setup_exe.exists():
            shutil.copy(setup_exe, OUTPUT_EXE)
            print(f"\n======================================================================")
            print(f"[SUCCESS] Professional Windows Installer created: {OUTPUT_EXE}")
            print(f"======================================================================")
            return

    # Fallback: create standalone one-file EXE setup bootstrapper via PyInstaller
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--name=JARVIS_Setup_v6.0.0",
        "--icon=config/jarvis_icon.ico",
        "--add-data=config;config",
        "--add-data=actions;actions",
        "--add-data=agent;agent",
        "--add-data=core;core",
        "--add-data=memory;memory",
        "--add-data=requirements.txt;.",
        "--add-data=ui.py;.",
        "--add-data=main.py;.",
        "--add-data=or_client.py;.",
        "--add-data=installer.ps1;.",
        "--add-data=install.bat;.",
        "main.py"
    ]
    subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    
    dist_exe = DIST_DIR / "JARVIS_Setup_v6.0.0.exe"
    if dist_exe.exists():
        shutil.copy(dist_exe, OUTPUT_EXE)
        print(f"\n======================================================================")
        print(f"[SUCCESS] Windows Installer Executable created: {OUTPUT_EXE}")
        print(f"======================================================================")


if __name__ == "__main__":
    install_build_tools()
    build_pyinstaller_bundle()
    build_self_extracting_exe_installer()
