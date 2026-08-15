# actions/open_app.py
# MARK XXV — Cross-Platform App Launcher

import os
import time
import subprocess
import platform
import shutil

try:
    import psutil
    _PSUTIL = True
except ImportError:
    _PSUTIL = False

_APP_ALIASES = {
    "whatsapp":           {"Windows": "WhatsApp",               "Darwin": "WhatsApp",            "Linux": "whatsapp"},
    "chrome":             {"Windows": "chrome",                 "Darwin": "Google Chrome",       "Linux": "google-chrome"},
    "google chrome":      {"Windows": "chrome",                 "Darwin": "Google Chrome",       "Linux": "google-chrome"},
    "firefox":            {"Windows": "firefox",                "Darwin": "Firefox",             "Linux": "firefox"},
    "spotify":            {"Windows": "Spotify",                "Darwin": "Spotify",             "Linux": "spotify"},
    "vscode":             {"Windows": "code",                   "Darwin": "Visual Studio Code",  "Linux": "code"},
    "visual studio code": {"Windows": "code",                   "Darwin": "Visual Studio Code",  "Linux": "code"},
    "discord":            {"Windows": "Discord",                "Darwin": "Discord",             "Linux": "discord"},
    "telegram":           {"Windows": "Telegram",               "Darwin": "Telegram",            "Linux": "telegram"},
    "instagram":          {"Windows": "Instagram",              "Darwin": "Instagram",           "Linux": "instagram"},
    "tiktok":             {"Windows": "TikTok",                 "Darwin": "TikTok",              "Linux": "tiktok"},
    "notepad":            {"Windows": "notepad.exe",            "Darwin": "TextEdit",            "Linux": "gedit"},
    "calculator":         {"Windows": "calc.exe",               "Darwin": "Calculator",          "Linux": "gnome-calculator"},
    "terminal":           {"Windows": "cmd.exe",                "Darwin": "Terminal",            "Linux": "gnome-terminal"},
    "cmd":                {"Windows": "cmd.exe",                "Darwin": "Terminal",            "Linux": "bash"},
    "explorer":           {"Windows": "explorer.exe",           "Darwin": "Finder",              "Linux": "nautilus"},
    "file explorer":      {"Windows": "explorer.exe",           "Darwin": "Finder",              "Linux": "nautilus"},
    "paint":              {"Windows": "mspaint.exe",            "Darwin": "Preview",             "Linux": "gimp"},
    "word":               {"Windows": "winword",                "Darwin": "Microsoft Word",      "Linux": "libreoffice --writer"},
    "excel":              {"Windows": "excel",                  "Darwin": "Microsoft Excel",     "Linux": "libreoffice --calc"},
    "powerpoint":         {"Windows": "powerpnt",               "Darwin": "Microsoft PowerPoint","Linux": "libreoffice --impress"},
    "vlc":                {"Windows": "vlc",                    "Darwin": "VLC",                 "Linux": "vlc"},
    "zoom":               {"Windows": "Zoom",                   "Darwin": "zoom.us",             "Linux": "zoom"},
    "slack":              {"Windows": "Slack",                  "Darwin": "Slack",               "Linux": "slack"},
    "steam":              {"Windows": "steam",                  "Darwin": "Steam",               "Linux": "steam"},
    "task manager":       {"Windows": "taskmgr.exe",            "Darwin": "Activity Monitor",    "Linux": "gnome-system-monitor"},
    "settings":           {"Windows": "ms-settings:",           "Darwin": "System Preferences",  "Linux": "gnome-control-center"},
    "powershell":         {"Windows": "powershell.exe",         "Darwin": "Terminal",            "Linux": "bash"},
    "edge":               {"Windows": "msedge",                 "Darwin": "Microsoft Edge",      "Linux": "microsoft-edge"},
    "brave":              {"Windows": "brave",                  "Darwin": "Brave Browser",       "Linux": "brave-browser"},
    "obsidian":           {"Windows": "Obsidian",               "Darwin": "Obsidian",            "Linux": "obsidian"},
    "notion":             {"Windows": "Notion",                 "Darwin": "Notion",              "Linux": "notion"},
    "blender":            {"Windows": "blender",                "Darwin": "Blender",             "Linux": "blender"},
    "capcut":             {"Windows": "CapCut",                 "Darwin": "CapCut",              "Linux": "capcut"},
    "postman":            {"Windows": "Postman",                "Darwin": "Postman",             "Linux": "postman"},
    "figma":              {"Windows": "Figma",                  "Darwin": "Figma",               "Linux": "figma"},
}


def _normalize(raw: str) -> str:
    system = platform.system()
    key    = raw.lower().strip()
    if key in _APP_ALIASES:
        return _APP_ALIASES[key].get(system, raw)
    for alias_key, os_map in _APP_ALIASES.items():
        if alias_key in key or key in alias_key:
            return os_map.get(system, raw)
    return raw


def _is_running(app_name: str) -> bool:
    if not _PSUTIL:
        return True
    app_lower = app_name.lower().replace(" ", "").replace(".exe", "")
    try:
        for proc in psutil.process_iter(["name"]):
            try:
                proc_name = proc.info["name"].lower().replace(" ", "").replace(".exe", "")
                if app_lower in proc_name or proc_name in app_lower:
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
    except Exception:
        pass
    return False


def _launch_windows(app_name: str) -> bool:
    try:
        import pyautogui
        pyautogui.PAUSE = 0.1
        pyautogui.press("win")
        time.sleep(0.6)
        pyautogui.write(app_name, interval=0.05)
        time.sleep(0.8)
        pyautogui.press("enter")
        time.sleep(3.0)
        return True
    except Exception as e:
        print(f"[open_app] ⚠️ Windows launch failed: {e}")
        return False

def _launch_macos(app_name: str) -> bool:
    try:
        result = subprocess.run(["open", "-a", app_name], capture_output=True, timeout=8)
        if result.returncode == 0:
            time.sleep(1.0)
            return True
    except Exception:
        pass

    try:
        result = subprocess.run(["open", "-a", f"{app_name}.app"], capture_output=True, timeout=8)
        if result.returncode == 0:
            time.sleep(1.0)
            return True
    except Exception:
        pass

    try:
        import pyautogui
        pyautogui.hotkey("command", "space")
        time.sleep(0.6)
        pyautogui.write(app_name, interval=0.05)
        time.sleep(0.8)
        pyautogui.press("enter")
        time.sleep(1.5)
        return True
    except Exception as e:
        print(f"[open_app] ⚠️ macOS Spotlight failed: {e}")
        return False



def _launch_linux(app_name: str) -> bool:
    binary = (
        shutil.which(app_name) or
        shutil.which(app_name.lower()) or
        shutil.which(app_name.lower().replace(" ", "-"))
    )
    if binary:
        try:
            subprocess.Popen([binary], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.0)
            return True
        except Exception:
            pass

    try:
        subprocess.run(["xdg-open", app_name], capture_output=True, timeout=5)
        return True
    except Exception:
        pass

    try:
        desktop_name = app_name.lower().replace(" ", "-")
        subprocess.run(["gtk-launch", desktop_name], capture_output=True, timeout=5)
        return True
    except Exception:
        pass

    return False


_OS_LAUNCHERS = {
    "Windows": _launch_windows,
    "Darwin":  _launch_macos,
    "Linux":   _launch_linux,
}


def _find_chrome_profile_directory(target_name: str) -> str | None:
    if not target_name:
        return None
    try:
        import os, json
        local_state_path = os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\User Data\Local State')
        if not os.path.exists(local_state_path):
            return target_name
        with open(local_state_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        cache = data.get('profile', {}).get('info_cache', {})
        t_low = target_name.lower().replace("profile", "").replace("tab", "").replace("manager", "").strip()
        t_words = t_low.split()
        if not t_words:
            return target_name

        best_dir = None
        best_score = -1

        for dir_name, info in cache.items():
            disp_name = str(info.get('name', '')).lower().strip()
            disp_words = disp_name.split()
            if t_low == disp_name or dir_name.lower() == t_low:
                print(f"[open_app] Exact matched Chrome profile '{target_name}' -> '{dir_name}' ({disp_name})")
                return dir_name

            score = 0
            for idx, w in enumerate(t_words):
                if w in disp_words or w == disp_name:
                    score += 50 if idx == 0 else 20

            if score > best_score and score > 0:
                best_score = score
                best_dir = dir_name

        if best_dir:
            print(f"[open_app] Score matched Chrome profile '{target_name}' -> '{best_dir}' (score={best_score})")
            return best_dir

    except Exception as e:
        print(f"[open_app] Profile directory search error: {e}")

    return target_name


def _find_browser_exe(app_name: str) -> str:
    if platform.system() != "Windows":
        return app_name
    app_low = app_name.lower()
    if "chrome" in app_low or "browser" in app_low:
        paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for p in paths:
            if os.path.exists(p):
                return p
    elif "edge" in app_low:
        paths = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for p in paths:
            if os.path.exists(p):
                return p
    return shutil.which(app_name) or app_name


def open_app(
    parameters=None,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    params   = parameters or {}
    app_name = params.get("app_name", "").strip()
    url      = params.get("url", "").strip()
    profile  = params.get("profile", "").strip()

    if not app_name:
        if url:
            import webbrowser
            webbrowser.open(url)
            return f"Opened URL in default browser: {url}"
        return "Please specify which application to open, sir."

    system   = platform.system()
    launcher = _OS_LAUNCHERS.get(system)

    if launcher is None:
        return f"Unsupported OS: {system}"

    normalized = _normalize(app_name)
    print(f"[open_app] Launching: {app_name} -> {normalized} (url='{url}', profile='{profile}')")

    if player:
        player.write_log(f"[open_app] {app_name}")

    try:
        from actions.file_opener import resolve_and_open_path

        file_keywords = {
            "file", "the file", "image", "the image", "images", "the images",
            "downloaded file", "downloaded image", "downloaded images", "downloaded folder",
            "last download", "recent download", "download", "folder", "the folder"
        }
        has_file_extension = any(app_name.lower().endswith(ext) for ext in [
            ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".ico",
            ".pdf", ".txt", ".docx", ".doc", ".xlsx", ".csv", ".mp4", ".mp3",
            ".zip", ".rar", ".py", ".json", ".html"
        ]) or "/" in app_name or "\\" in app_name

        if app_name.lower() in file_keywords or has_file_extension:
            ok_file, msg_file = resolve_and_open_path(app_name)
            if ok_file:
                return msg_file

        ok_file, msg_file = resolve_and_open_path(app_name)
        if ok_file:
            return msg_file
        # Check if launching browser with URL / profile directly via CLI
        if "chrome" in normalized.lower() or "edge" in normalized.lower() or "browser" in app_name.lower():
            browser_exe = _find_browser_exe(normalized)
            cmd = [browser_exe]
            if profile:
                profile_dir = _find_chrome_profile_directory(profile) or profile
                cmd.append(f'--profile-directory={profile_dir}')
            elif "chrome" in normalized.lower():
                profile_dir = _find_chrome_profile_directory("bijoy") or "Default"
                cmd.append(f'--profile-directory={profile_dir}')

            try:
                from actions.integrations.extension_installer import get_extension_paths
                ext_paths = get_extension_paths()
                if ext_paths:
                    cmd.append('--enable-developer-mode')
                    cmd.append(f'--load-extension={",".join(ext_paths)}')
            except Exception as e:
                print(f"[open_app] Extension flag inject error: {e}")

            if url:
                cmd.append(url)
            try:
                print(f"[open_app] CLI Executing: {cmd}")
                subprocess.Popen(cmd)
                time.sleep(0.8)
                msg = f"Opened {app_name}"
                if profile: msg += f" (Profile: {profile})"
                if url: msg += f" -> {url}"
                return f"{msg} successfully, sir."
            except Exception as e:
                print(f"[open_app] CLI Launch failed: {e}")

        success = launcher(normalized)

        if success and url:
            import webbrowser
            time.sleep(1.0)
            webbrowser.open(url)
            return f"Opened {app_name} and navigated to {url}, sir."

        if success:
            return f"Opened {app_name} successfully, sir."

        if normalized != app_name:
            success = launcher(app_name)
            if success:
                if url:
                    import webbrowser
                    webbrowser.open(url)
                return f"Opened {app_name} successfully, sir."

        return (
            f"I tried to open {app_name}, sir, but couldn't confirm it launched. "
            f"It may still be loading or might not be installed."
        )

    except Exception as e:
        print(f"[open_app] Error: {e}")
        return f"Failed to open {app_name}, sir: {e}"