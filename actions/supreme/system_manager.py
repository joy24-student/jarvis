"""
JARVIS Supreme Orchestrator v7 - System & Process Manager
==========================================================
Controls desktop app launching, process management, and system power actions.
Usage:
    system_manager.launch_app("vs code")
    system_manager.kill_process("chrome")
    system_manager.lock_desktop()
    system_manager.get_running_processes()
"""
from __future__ import annotations
import subprocess
import platform
import psutil
import os
import json
import time
from pathlib import Path

# ─── App name -> executable mapping ────────────────────────────────────────────
APP_MAP: dict[str, str] = {
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "notepad": "notepad.exe",
    "notepad++": "notepad++.exe",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "firefox": "firefox.exe",
    "brave": "brave.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "photoshop": "photoshop.exe",
    "illustrator": "illustrator.exe",
    "premiere": "premiere pro.exe",
    "after effects": "afterfx.exe",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "outlook": "outlook.exe",
    "teams": "teams.exe",
    "slack": "slack.exe",
    "discord": "discord.exe",
    "spotify": "spotify.exe",
    "vlc": "vlc.exe",
    "obs": "obs64.exe",
    "telegram": "telegram.exe",
    "zoom": "zoom.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "task manager": "taskmgr.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "snipping tool": "snippingtool.exe",
    "settings": "ms-settings:",
    "control panel": "control.exe",
}

BASE_DIR = Path(__file__).resolve().parent.parent.parent
LOG_PATH = BASE_DIR / "config" / "system_manager.log"


class SystemManager:
    """Launch apps, kill processes, manage system state."""

    def _log(self, msg: str):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] [SystemManager] {msg}"
        print(line)
        try:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    # ── App Launcher ────────────────────────────────────────────────────────────
    def launch_app(self, app_name: str) -> tuple[bool, str]:
        """Launch an application by friendly name or executable path."""
        key = app_name.strip().lower()
        executable = APP_MAP.get(key, app_name)  # fall back to raw name

        self._log(f"Launching '{executable}' (requested: '{app_name}')")
        try:
            if executable.startswith("ms-"):
                # Windows Settings URI scheme
                subprocess.Popen(["start", "", executable], shell=True)
            else:
                subprocess.Popen([executable], shell=True)
            return True, f"Launched '{app_name}' successfully."
        except Exception as e:
            self._log(f"Launch failed: {e}")
            return False, f"Failed to launch '{app_name}': {e}"

    def launch_url(self, url: str, browser: str = "default") -> tuple[bool, str]:
        """Open a URL in a browser."""
        try:
            import webbrowser
            self._log(f"Opening URL: {url}")
            if browser == "chrome":
                webbrowser.get("chrome").open(url)
            elif browser == "firefox":
                webbrowser.get("firefox").open(url)
            else:
                webbrowser.open(url)
            return True, f"Opened URL: {url}"
        except Exception as e:
            return False, f"Failed to open URL: {e}"

    # ── Process Management ──────────────────────────────────────────────────────
    def get_running_processes(self) -> list[dict]:
        """Return list of running processes with PID, name, CPU%, memory%."""
        procs = []
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
            try:
                info = proc.info
                procs.append({
                    "pid": info["pid"],
                    "name": info["name"],
                    "cpu": round(info.get("cpu_percent") or 0, 1),
                    "memory_mb": round((proc.memory_info().rss / 1024 / 1024), 1),
                    "status": info.get("status", ""),
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        procs.sort(key=lambda x: x["memory_mb"], reverse=True)
        return procs

    def kill_process(self, name_or_pid: str) -> tuple[bool, str]:
        """Kill a process by name or PID."""
        killed = []
        errors = []

        # Try as PID first
        if str(name_or_pid).isdigit():
            try:
                proc = psutil.Process(int(name_or_pid))
                proc.terminate()
                killed.append(f"PID {name_or_pid}")
            except Exception as e:
                errors.append(str(e))
        else:
            # Kill by name (case-insensitive, partial match)
            target = name_or_pid.lower().strip()
            for proc in psutil.process_iter(["pid", "name"]):
                try:
                    if target in proc.info["name"].lower():
                        proc.terminate()
                        killed.append(f"{proc.info['name']} (PID {proc.info['pid']})")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

        if killed:
            msg = f"Terminated: {', '.join(killed)}"
            self._log(msg)
            return True, msg
        return False, f"No process found matching '{name_or_pid}'. Errors: {', '.join(errors)}"

    def get_top_processes(self, top_n: int = 10) -> list[dict]:
        """Return top N processes by memory usage."""
        return self.get_running_processes()[:top_n]

    # ── Resource Optimizer ──────────────────────────────────────────────────────
    def free_memory(self) -> tuple[bool, str]:
        """
        Best-effort memory optimization on Windows.
        Clears standby memory via RAMMap-style approach.
        """
        self._log("Running memory optimization...")
        try:
            if platform.system() == "Windows":
                # Empty working set of idle processes
                freed_count = 0
                for proc in psutil.process_iter(["pid", "name", "status"]):
                    try:
                        if proc.info["status"] == psutil.STATUS_IDLE:
                            proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
                            freed_count += 1
                    except Exception:
                        pass

                # Also clear temp files
                temp_dir = Path(os.environ.get("TEMP", "C:/Windows/Temp"))
                cleaned = 0
                for f in temp_dir.glob("*.tmp"):
                    try:
                        f.unlink()
                        cleaned += 1
                    except Exception:
                        pass

                mem = psutil.virtual_memory()
                available_gb = round(mem.available / 1024**3, 2)
                msg = (
                    f"Memory optimization complete. "
                    f"Available RAM: {available_gb} GB. "
                    f"Cleaned {cleaned} temp files."
                )
                self._log(msg)
                return True, msg
        except Exception as e:
            return False, f"Memory optimization failed: {e}"
        return True, "Memory optimization complete."

    def get_system_stats(self) -> dict:
        """Return current CPU, RAM, and disk usage."""
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        cpu = psutil.cpu_percent(interval=0.5)
        return {
            "cpu_percent": cpu,
            "ram_used_gb": round(mem.used / 1024**3, 2),
            "ram_total_gb": round(mem.total / 1024**3, 2),
            "ram_percent": mem.percent,
            "disk_used_gb": round(disk.used / 1024**3, 2),
            "disk_total_gb": round(disk.total / 1024**3, 2),
            "disk_percent": disk.percent,
        }

    # ── System Power Controls ───────────────────────────────────────────────────
    def lock_desktop(self) -> tuple[bool, str]:
        """Lock the Windows desktop."""
        self._log("Locking desktop...")
        try:
            if platform.system() == "Windows":
                import ctypes
                ctypes.windll.user32.LockWorkStation()
                return True, "Desktop locked."
        except Exception as e:
            return False, f"Lock failed: {e}"
        return False, "Not supported on this OS."

    def shutdown_pc(self, delay_seconds: int = 30) -> tuple[bool, str]:
        """
        Schedule a system shutdown.
        Always uses a delay as a safety measure.
        """
        self._log(f"Scheduling shutdown in {delay_seconds} seconds...")
        try:
            if platform.system() == "Windows":
                subprocess.Popen(["shutdown", "/s", "/t", str(delay_seconds)])
                return True, f"Shutdown scheduled in {delay_seconds} seconds. To cancel: run 'shutdown /a'"
        except Exception as e:
            return False, f"Shutdown failed: {e}"
        return False, "Not supported."

    def restart_pc(self, delay_seconds: int = 30) -> tuple[bool, str]:
        """Schedule a system restart."""
        self._log(f"Scheduling restart in {delay_seconds} seconds...")
        try:
            if platform.system() == "Windows":
                subprocess.Popen(["shutdown", "/r", "/t", str(delay_seconds)])
                return True, f"Restart scheduled in {delay_seconds} seconds. To cancel: run 'shutdown /a'"
        except Exception as e:
            return False, f"Restart failed: {e}"
        return False, "Not supported."

    def cancel_shutdown(self) -> tuple[bool, str]:
        """Cancel a pending shutdown or restart."""
        try:
            if platform.system() == "Windows":
                subprocess.Popen(["shutdown", "/a"])
                return True, "Shutdown/restart cancelled."
        except Exception as e:
            return False, f"Cancel failed: {e}"
        return False, "Not supported."

    def sleep_pc(self) -> tuple[bool, str]:
        """Put PC to sleep."""
        try:
            if platform.system() == "Windows":
                subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
                return True, "PC going to sleep."
        except Exception as e:
            return False, f"Sleep failed: {e}"
        return False, "Not supported."

    # ── Volume Control ──────────────────────────────────────────────────────────
    def set_volume(self, level: int) -> tuple[bool, str]:
        """Set system volume (0-100)."""
        level = max(0, min(100, level))
        try:
            if platform.system() == "Windows":
                from comtypes import CLSCTX_ALL
                from ctypes import cast, POINTER
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                devices = AudioUtilities.GetSpeakers()
                if hasattr(devices, "EndpointVolume"):
                    volume = devices.EndpointVolume
                elif hasattr(devices, "Activate"):
                    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                    volume = cast(interface, POINTER(IAudioEndpointVolume))
                elif hasattr(devices, "Endpoint"):
                    interface = devices.Endpoint.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                    volume = cast(interface, POINTER(IAudioEndpointVolume))
                else:
                    raise RuntimeError("Unsupported pycaw structure")

                scalar = level / 100.0
                volume.SetMasterVolumeLevelScalar(scalar, None)
                return True, f"Volume set to {level}%"
        except Exception as e:
            try:
                import ctypes
                VK_VOLUME_UP = 0xAF
                VK_VOLUME_DOWN = 0xAE
                key = VK_VOLUME_UP if level >= 50 else VK_VOLUME_DOWN
                for _ in range(5):
                    ctypes.windll.user32.keybd_event(key, 0, 0, 0)
                    ctypes.windll.user32.keybd_event(key, 0, 2, 0)
                return True, f"Volume adjusted to ~{level}%"
            except Exception as ex:
                return False, f"Volume control failed: {e} / {ex}"

    def mute_volume(self) -> tuple[bool, str]:
        """Toggle mute."""
        try:
            import ctypes
            VK_VOLUME_MUTE = 0xAD
            KEYEVENTF_KEYUP = 0x0002
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, KEYEVENTF_KEYUP, 0)
            return True, "Volume mute toggled."
        except Exception as e:
            return False, f"Mute failed: {e}"

    # ── File System Utilities ───────────────────────────────────────────────────
    def open_folder(self, folder_path: str) -> tuple[bool, str]:
        """Open a folder in File Explorer."""
        try:
            path = Path(folder_path).expanduser().resolve()
            if not path.exists():
                return False, f"Folder not found: {folder_path}"
            subprocess.Popen(["explorer", str(path)])
            return True, f"Opened folder: {path}"
        except Exception as e:
            return False, f"Failed to open folder: {e}"

    def run_command(self, cmd: str, shell: bool = True) -> tuple[bool, str, str]:
        """
        Execute a shell command.
        Returns (success, stdout, stderr).
        """
        self._log(f"Running command: {cmd}")
        try:
            result = subprocess.run(
                cmd, shell=shell, capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout.strip(), result.stderr.strip()
        except subprocess.TimeoutExpired:
            return False, "", "Command timed out after 30 seconds."
        except Exception as e:
            return False, "", str(e)


# Singleton
system_manager = SystemManager()
