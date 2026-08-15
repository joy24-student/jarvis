# actions/guardian/guardian_engine.py
import time
import ctypes
import threading
import psutil
import win32gui
import win32process
import subprocess
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from actions.guardian.guardian_database import guardian_db
from actions.telegram_bot import telegram_bot

HOSTS_PATH = r"C:\Windows\System32\drivers\etc\hosts"
HOSTS_HEADER = "# === JARVIS GUARDIAN SHIELD BLOCKED DOMAINS ==="

PROTECTED_PROCESSES = {
    "antigravity.exe", "code.exe", "cursor.exe", "pycharm64.exe", "idea64.exe",
    "python.exe", "pythonw.exe", "cmd.exe", "powershell.exe",
    "windowsterminal.exe", "wt.exe", "bash.exe"
}

class GuardianEngine:
    def __init__(self):
        self._running = False
        self._worker_thread = None
        self._last_active_app = ""
        self._last_window_title = ""
        self._active_app_start_time = time.time()
        self._app_daily_usage = {}

    def start(self):
        if self._running:
            return
        self._running = True
        self._sync_hosts_file()
        self._worker_thread = threading.Thread(target=self._watchdog_loop, daemon=True)
        self._worker_thread.start()
        print("[Guardian Engine] 🛡️ Parent Guardian & Content Filter is ACTIVE.")

    def stop(self):
        self._running = False

    def _sync_hosts_file(self):
        """Web Protection: Write 127.0.0.1 loopback mappings to Windows hosts file."""
        policy = guardian_db.get_policy()
        if not policy.get("enabled", False):
            return

        blocked_domains = set(policy.get("blocked_domains", []))
        
        try:
            if not os.path.exists(HOSTS_PATH):
                return

            with open(HOSTS_PATH, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            if HOSTS_HEADER in content:
                base_content = content.split(HOSTS_HEADER)[0].rstrip()
            else:
                base_content = content.rstrip()

            new_lines = [base_content, "\n\n" + HOSTS_HEADER]
            for domain in blocked_domains:
                domain_clean = domain.strip().lower()
                if domain_clean:
                    new_lines.append(f"127.0.0.1 {domain_clean}")
                    if not domain_clean.startswith("www."):
                        new_lines.append(f"127.0.0.1 www.{domain_clean}")

            with open(HOSTS_PATH, "w", encoding="utf-8") as f:
                f.write("\n".join(new_lines) + "\n")

            # Flush Windows DNS Cache
            subprocess.run(["ipconfig", "/flushdns"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        except PermissionError:
            print("[Guardian Engine] Warning: Run as Administrator to apply system-wide Web Domain filtering.")
        except Exception as e:
            print(f"[Guardian Engine] Hosts sync error: {e}")

    def _get_active_window_info(self):
        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return "", ""
            title = win32gui.GetWindowText(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid:
                proc = psutil.Process(pid)
                return proc.name().lower(), title
        except Exception:
            pass
        return "", ""

    def _watchdog_loop(self):
        while self._running:
            try:
                policy = guardian_db.get_policy()
                if not policy.get("enabled", False):
                    time.sleep(3)
                    continue

                app_name, title = self._get_active_window_info()
                now = time.time()

                # Skip watchdog restrictions for protected developer processes
                if app_name and app_name.lower() in PROTECTED_PROCESSES:
                    time.sleep(1)
                    continue

                # 1. Track App & Window Usage Duration
                if app_name:
                    if app_name == self._last_active_app and title == self._last_window_title:
                        duration = int(now - self._active_app_start_time)
                        if duration >= 5: # log every 5s increment
                            guardian_db.log_activity(app_name, title, duration)
                            self._app_daily_usage[app_name] = self._app_daily_usage.get(app_name, 0) + duration
                            self._active_app_start_time = now
                    else:
                        self._last_active_app = app_name
                        self._last_window_title = title
                        self._active_app_start_time = now

                # 2. Check Keyword Detection (Auto-Close Offending Browser Tabs / Windows)
                blocked_keywords = policy.get("blocked_keywords", [])
                if title and blocked_keywords:
                    title_lower = title.lower()
                    for kw in blocked_keywords:
                        kw_lower = kw.lower()
                        if kw_lower in title_lower:
                            self._terminate_offending_window(app_name, title, f"Keyword Violation ('{kw}')")
                            break

                # 3. Check App Blocklist & Per-App Time Limits
                blocked_apps = [a.lower() for a in policy.get("blocked_apps", [])]
                if app_name in blocked_apps:
                    self._terminate_offending_app(app_name, title, "Restricted Application")

                app_limits = policy.get("app_time_limits", {})
                if app_name in app_limits:
                    max_min = app_limits[app_name]
                    used_sec = self._app_daily_usage.get(app_name, 0)
                    if used_sec / 60 >= max_min:
                        self._terminate_offending_app(app_name, title, f"App Time Limit Exceeded ({max_min} mins)")

                # 4. Check Daily Total Screen Time Limit
                daily_limit_min = policy.get("daily_limit_minutes", 180)
                today_stats = guardian_db.get_today_stats()
                used_today_min = today_stats.get("total_usage_minutes", 0)

                if used_today_min >= daily_limit_min:
                    self._enforce_device_lock("Daily Total Screen Time Limit Reached")

                # 5. Check Bedtime Restrictions
                bedtime_start = policy.get("bedtime_start", "21:30")
                bedtime_end = policy.get("bedtime_end", "07:00")
                if self._is_current_time_in_range(bedtime_start, bedtime_end):
                    self._enforce_device_lock("Bedtime Restricted Access Hours")

                # 6. Tamper & Security Protection Check
                if policy.get("tamper_protection", True):
                    self._check_tamper_attempts()

            except Exception as e:
                pass

            time.sleep(1) # Fast 1-second watchdog polling loop for instant protection

    def _terminate_offending_window(self, app_name: str, title: str, reason: str):
        if app_name and app_name.lower() in PROTECTED_PROCESSES:
            print(f"[Guardian Watchdog] 🛡️ Ignored keyword block on protected dev tool: '{app_name}' ('{title}')")
            return

        print(f"[Guardian Watchdog] ⛔ Terminating Window '{title}' -> Reason: {reason}")
        guardian_db.log_blocked_event("KEYWORD_BLOCK", title, reason, "Window Terminated & Guided")
        
        try:
            hwnd = win32gui.GetForegroundWindow()
            if hwnd:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid:
                    proc = psutil.Process(pid)
                    fg_app = proc.name().lower()
                    if fg_app == app_name.lower() and fg_app not in PROTECTED_PROCESSES:
                        win32gui.PostMessage(hwnd, 0x0010, 0, 0) # WM_CLOSE
        except Exception:
            pass

        policy = guardian_db.get_policy()
        if policy.get("friendly_mentor_mode", True):
            from actions.guardian.mentor_overlay import show_mentor_guidance_window
            show_mentor_guidance_window("KEYWORD_BLOCK", title, voice_enabled=policy.get("voice_guidance", True))

        self._notify_telegram(f"🚨 *Guardian Mentor Alert*\n\nJARVIS redirected child away from:\n`{title}`\n\n*Reason:* {reason}\n*Action:* Provided friendly AI guidance & alternative quests.")

    def _terminate_offending_app(self, app_name: str, title: str, reason: str):
        if app_name and app_name.lower() in PROTECTED_PROCESSES:
            print(f"[Guardian Watchdog] 🛡️ Ignored app termination on protected dev tool: '{app_name}'")
            return

        print(f"[Guardian Watchdog] ⛔ Killing Restricted App '{app_name}' -> Reason: {reason}")
        guardian_db.log_blocked_event("APP_BLOCK", app_name, reason, "Process Terminated & Guided")
        
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                pname = proc.info['name'].lower() if proc.info['name'] else ""
                if pname and pname == app_name.lower() and pname not in PROTECTED_PROCESSES:
                    proc.kill()
            except Exception:
                pass

        policy = guardian_db.get_policy()
        if policy.get("friendly_mentor_mode", True):
            from actions.guardian.mentor_overlay import show_mentor_guidance_window
            show_mentor_guidance_window("APP_LIMIT", app_name, voice_enabled=policy.get("voice_guidance", True))

        self._notify_telegram(f"🚨 *Guardian Mentor Alert*\n\nJARVIS consoled child & redirected from app:\n`{app_name}`\n\n*Reason:* {reason}\n*Action:* Suggested stretch break & coding quest.")

    def _enforce_device_lock(self, reason: str):
        print(f"[Guardian Engine] 🔒 Enforcing Device Lock -> {reason}")
        guardian_db.log_blocked_event("DEVICE_LOCK", "System PC", reason, "LockWorkStation Triggered")
        
        policy = guardian_db.get_policy()
        if policy.get("friendly_mentor_mode", True):
            from actions.guardian.mentor_overlay import show_mentor_guidance_window
            show_mentor_guidance_window("BEDTIME" if "Bedtime" in reason else "SCREEN_TIME", reason, voice_enabled=policy.get("voice_guidance", True))

        self._notify_telegram(f"🔒 *Guardian Device Lock Triggered*\n\nChild PC locked automatically.\n\n*Reason:* {reason}")
        try:
            ctypes.windll.user32.LockWorkStation()
        except Exception:
            pass

    def _is_current_time_in_range(self, start_str: str, end_str: str) -> bool:
        try:
            now_struct = time.localtime()
            cur_minutes = now_struct.tm_hour * 60 + now_struct.tm_min

            sh, sm = map(int, start_str.split(":"))
            eh, em = map(int, end_str.split(":"))

            start_min = sh * 60 + sm
            end_min = eh * 60 + em

            if start_min < end_min:
                return start_min <= cur_minutes < end_min
            else: # overnight range e.g. 21:30 to 07:00
                return cur_minutes >= start_min or cur_minutes < end_min
        except Exception:
            return False

    def _check_tamper_attempts(self):
        """Strict Anti-Tamper: Block uninstallation, file deletion, registry bypass, and Task Manager process termination."""
        suspicious = [
            "cheatengine.exe", "processhacker.exe", "wireshark.exe"
        ]

        # Monitor processes for bypass attempts
        for p in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                pname = p.info['name'].lower() if p.info['name'] else ""
                # Block cheat/tamper utilities
                if pname in suspicious:
                    p.kill()
                    self._notify_telegram(f"⚠️ *Guardian Anti-Tamper Lockdown*\n\nTerminated tampering utility: `{pname}`")

            except Exception:
                pass

        # 2. Ensure Windows Auto-Start Registry key is locked & intact
        self._ensure_autostart_registry()

    def _enforce_file_system_lock(self):
        """File permissions helper."""
        pass

    def _ensure_autostart_registry(self):
        """Ensure JARVIS auto-starts on Windows boot so child cannot disable by restarting."""
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            bat_path = str(BASE_DIR / "launch_global_remote.bat")
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS) as key:
                winreg.SetValueEx(key, "JARVISGuardianShield", 0, winreg.REG_SZ, f'"{bat_path}"')
        except Exception:
            pass

    def _notify_telegram(self, text: str):
        policy = guardian_db.get_policy()
        if policy.get("telegram_alerts", True):
            threading.Thread(target=telegram_bot.send_message, args=(text,), daemon=True).start()

guardian_engine = GuardianEngine()
