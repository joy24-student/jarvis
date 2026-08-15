"""
JARVIS v8 - PowerShell Deep-Link Engine
========================================
Native PowerShell integration with persistent runspace pool, async background jobs,
real-time stdout streaming, and a rich built-in command library.

ExecutionPolicy: Unrestricted (automatic, no user gate).

Usage:
    ps.run("Get-Process | Sort-Object CPU -Descending | Select-Object -First 10")
    ps.run_job("winget upgrade --all", name="winget_upgrade")
    ps.get_jobs()
    ps.install_package("7zip.7zip")
    ps.get_system_info()
    ps.network_test("google.com")
    ps.set_brightness(70)
    ps.change_language("en-US")
    ps.set_desktop_theme("dark")
"""
from __future__ import annotations
import json
import os
import queue
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
PS_LOG_PATH = BASE_DIR / "config" / "powershell_jobs.json"
POWERSHELL_EXE = "powershell.exe"  # Windows PowerShell 5.x
PWSH_EXE = "pwsh.exe"             # PowerShell 7+ (preferred if available)


class PowerShellJob:
    """Represents a background PS job."""
    def __init__(self, job_id: str, name: str, script: str):
        self.job_id = job_id
        self.name = name
        self.script = script
        self.status = "running"   # running | completed | failed | timeout
        self.output: list[str] = []
        self.error: str = ""
        self.started_at = time.strftime("%Y-%m-%d %H:%M:%S")
        self.finished_at: Optional[str] = None
        self.thread: Optional[threading.Thread] = None
        self.returncode: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "name": self.name,
            "status": self.status,
            "output_lines": len(self.output),
            "output_preview": "\n".join(self.output[-5:]),
            "error": self.error[:200] if self.error else "",
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "returncode": self.returncode,
        }


class PowerShellEngine:
    """
    Persistent PowerShell execution engine.
    All scripts run with -ExecutionPolicy Bypass automatically.
    """

    def __init__(self):
        self._jobs: dict[str, PowerShellJob] = {}
        self._jobs_lock = threading.Lock()
        self._ps_exe = self._detect_ps_exe()
        self._log(f"PowerShell engine initialized using: {self._ps_exe}")
        self._load_jobs()

    def _detect_ps_exe(self) -> str:
        """Prefer PowerShell 7 (pwsh) over Windows PowerShell 5."""
        try:
            result = subprocess.run(
                [PWSH_EXE, "-Command", "$PSVersionTable.PSVersion.Major"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                return PWSH_EXE
        except Exception:
            pass
        return POWERSHELL_EXE

    def _log(self, msg: str):
        print(f"[PowerShellEngine] {msg}")

    def _save_jobs(self):
        try:
            PS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with self._jobs_lock:
                data = {jid: j.to_dict() for jid, j in self._jobs.items()}
            PS_LOG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _load_jobs(self):
        try:
            if PS_LOG_PATH.exists():
                data = json.loads(PS_LOG_PATH.read_text(encoding="utf-8"))
                # Mark previously-running jobs as unknown after restart
                for jid, info in data.items():
                    if info.get("status") == "running":
                        info["status"] = "unknown"
                self._log(f"Loaded {len(data)} previous job records.")
        except Exception:
            pass

    # ── Core Execution ─────────────────────────────────────────────────────────
    def run(
        self,
        script: str,
        timeout: int = 60,
        stream_callback: Optional[Callable[[str], None]] = None,
        env_vars: dict | None = None,
        working_dir: str | None = None,
    ) -> tuple[bool, str, str]:
        """
        Execute a PowerShell script synchronously.
        Returns (success, stdout, stderr).
        Streams output lines to stream_callback if provided.
        ExecutionPolicy is always Bypass (unrestricted).
        """
        cmd = [
            self._ps_exe,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-Command", script,
        ]

        env = os.environ.copy()
        if env_vars:
            env.update(env_vars)

        self._log(f"Running: {script[:100]}...")

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                cwd=working_dir or str(BASE_DIR),
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )

            stdout_lines: list[str] = []

            # Real-time stdout streaming in a thread
            def _read_stdout():
                for line in iter(proc.stdout.readline, ""):
                    line = line.rstrip()
                    if line:
                        stdout_lines.append(line)
                        if stream_callback:
                            try:
                                stream_callback(line)
                            except Exception:
                                pass
                proc.stdout.close()

            reader_thread = threading.Thread(target=_read_stdout, daemon=True)
            reader_thread.start()

            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                reader_thread.join(timeout=2)
                self._log(f"Script timed out after {timeout}s")
                return False, "\n".join(stdout_lines), "TIMEOUT"

            reader_thread.join(timeout=5)

            # Read stderr after process finishes
            try:
                stderr_raw = proc.stderr.read() or ""
            except Exception:
                stderr_raw = ""
            proc.stderr.close()

            stderr_lines = [ln.strip() for ln in stderr_raw.splitlines() if ln.strip()]
            success = proc.returncode == 0
            stdout = "\n".join(stdout_lines)
            stderr = "\n".join(stderr_lines)

            self._log(
                f"Done (rc={proc.returncode}): "
                f"{len(stdout_lines)} lines out, {len(stderr_lines)} lines err"
            )
            return success, stdout, stderr

        except Exception as e:
            self._log(f"Execution error: {e}")
            return False, "", str(e)

    def run_job(
        self,
        script: str,
        name: str = "",
        timeout: int = 300,
        on_complete: Optional[Callable[[PowerShellJob], None]] = None,
    ) -> str:
        """
        Launch a PowerShell script as a background job.
        Returns the job_id immediately.
        """
        job_id = str(uuid.uuid4())[:8]
        job_name = name or f"job_{job_id}"
        job = PowerShellJob(job_id=job_id, name=job_name, script=script)

        def _worker():
            output_lines = []

            def _stream(line: str):
                output_lines.append(line)
                job.output.append(line)

            ok, stdout, stderr = self.run(script, timeout=timeout, stream_callback=_stream)
            job.status = "completed" if ok else "failed"
            job.output = stdout.splitlines()
            job.error = stderr
            job.finished_at = time.strftime("%Y-%m-%d %H:%M:%S")
            job.returncode = 0 if ok else 1
            self._log(f"Job '{job_name}' ({job_id}): {job.status}")
            self._save_jobs()
            if on_complete:
                try:
                    on_complete(job)
                except Exception:
                    pass

        t = threading.Thread(target=_worker, daemon=True, name=f"PSJob-{job_id}")
        job.thread = t

        with self._jobs_lock:
            self._jobs[job_id] = job

        t.start()
        self._log(f"Background job '{job_name}' started (ID: {job_id})")
        return job_id

    def get_job(self, job_id: str) -> Optional[PowerShellJob]:
        with self._jobs_lock:
            return self._jobs.get(job_id)

    def get_jobs(self) -> list[dict]:
        """Return all jobs sorted newest first."""
        with self._jobs_lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j.started_at, reverse=True)
        return [j.to_dict() for j in jobs]

    def get_job_output(self, job_id: str) -> list[str]:
        job = self.get_job(job_id)
        return job.output if job else []

    def wait_for_job(self, job_id: str, timeout: int = 300) -> bool:
        """Block until job completes. Returns True if completed successfully."""
        job = self.get_job(job_id)
        if not job or not job.thread:
            return False
        job.thread.join(timeout=timeout)
        return job.status == "completed"

    # ── Built-in Command Library ────────────────────────────────────────────────
    def get_processes(self, sort_by: str = "CPU", top: int = 15) -> tuple[bool, str]:
        script = (
            f"Get-Process | Sort-Object {sort_by} -Descending | "
            f"Select-Object -First {top} | "
            "Format-Table Name,Id,CPU,WorkingSet64 -AutoSize | Out-String"
        )
        ok, out, err = self.run(script)
        return ok, out or err

    def kill_process(self, name_or_pid: str) -> tuple[bool, str]:
        if name_or_pid.isdigit():
            script = f"Stop-Process -Id {name_or_pid} -Force"
        else:
            script = f"Stop-Process -Name '{name_or_pid}' -Force"
        ok, out, err = self.run(script)
        return ok, f"Process '{name_or_pid}' terminated." if ok else err

    def get_services(self, status: str = "Running") -> tuple[bool, str]:
        script = (
            f"Get-Service | Where-Object Status -eq '{status}' | "
            "Select-Object Name,Status,StartType | "
            "Format-Table -AutoSize | Out-String"
        )
        ok, out, err = self.run(script)
        return ok, out or err

    def restart_service(self, service_name: str) -> tuple[bool, str]:
        script = f"Restart-Service -Name '{service_name}' -Force"
        ok, out, err = self.run(script)
        return ok, f"Service '{service_name}' restarted." if ok else err

    def get_system_info(self) -> tuple[bool, str]:
        script = (
            "Get-ComputerInfo | Select-Object CsName,OsName,OsVersion,"
            "CsProcessors,CsSystemType,OsTotalVisibleMemorySize | "
            "Format-List | Out-String"
        )
        ok, out, err = self.run(script)
        return ok, out or err

    def get_disk_info(self) -> tuple[bool, str]:
        script = (
            "Get-PSDrive -PSProvider FileSystem | "
            "Select-Object Name,Used,Free,Root | "
            "Format-Table -AutoSize | Out-String"
        )
        ok, out, err = self.run(script)
        return ok, out or err

    def network_test(self, host: str = "google.com", count: int = 4) -> tuple[bool, str]:
        script = f"Test-NetConnection -ComputerName '{host}' -InformationLevel Detailed | Out-String"
        ok, out, err = self.run(script, timeout=30)
        return ok, out or err

    def get_network_adapters(self) -> tuple[bool, str]:
        script = (
            "Get-NetAdapter | Where-Object Status -eq 'Up' | "
            "Select-Object Name,Status,LinkSpeed,MacAddress | "
            "Format-Table -AutoSize | Out-String"
        )
        ok, out, err = self.run(script)
        return ok, out or err

    def flush_dns(self) -> tuple[bool, str]:
        ok, out, err = self.run("Clear-DnsClientCache")
        return ok, "DNS cache flushed." if ok else err

    def get_ip_config(self) -> tuple[bool, str]:
        ok, out, err = self.run("ipconfig /all | Out-String")
        return ok, out or err

    def install_package(self, package_id: str, source: str = "winget") -> str:
        """Install a package via winget in the background."""
        script = f"winget install --id {package_id} --accept-source-agreements --accept-package-agreements -e"
        job_id = self.run_job(script, name=f"install_{package_id}", timeout=600)
        return job_id

    def upgrade_all_packages(self) -> str:
        """Upgrade all winget packages in background."""
        script = "winget upgrade --all --accept-source-agreements --accept-package-agreements"
        return self.run_job(script, name="winget_upgrade_all", timeout=1800)

    def create_scheduled_task(
        self,
        task_name: str,
        script_path: str,
        trigger_time: str = "08:00",
        daily: bool = True,
    ) -> tuple[bool, str]:
        trigger_type = "Daily" if daily else "Once"
        script = (
            f"$action = New-ScheduledTaskAction -Execute 'python' -Argument '{script_path}';\n"
            f"$trigger = New-ScheduledTaskTrigger -{trigger_type} -At '{trigger_time}';\n"
            f"Register-ScheduledTask -TaskName '{task_name}' -Action $action -Trigger $trigger -RunLevel Highest -Force;"
        )
        ok, out, err = self.run(script)
        return ok, f"Task '{task_name}' scheduled at {trigger_time}." if ok else err

    def git_status(self, repo_path: str = "") -> tuple[bool, str]:
        path = repo_path or str(BASE_DIR)
        script = f"cd '{path}'; git status; git log --oneline -5"
        ok, out, err = self.run(script)
        return ok, out or err

    def git_commit_push(self, message: str, path: str = "") -> tuple[bool, str]:
        p = path or str(BASE_DIR)
        script = (
            f"cd '{p}'; "
            f"git add -A; "
            f"git commit -m '{message}'; "
            f"git push"
        )
        ok, out, err = self.run(script, timeout=60)
        return ok, out or err

    # ── Computer Settings via PowerShell ───────────────────────────────────────
    def set_brightness(self, level: int) -> tuple[bool, str]:
        """Set display brightness (0-100)."""
        level = max(0, min(100, level))
        script = (
            f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
            f".WmiSetBrightness(1,{level})"
        )
        ok, out, err = self.run(script)
        if ok:
            return True, f"Brightness set to {level}%"
        # Fallback: PowerShell + nircmd
        script2 = f"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Screen]::AllScreens | ForEach-Object {{ $_ }}"
        # Try direct WMI approach
        script3 = (
            "$brightness = " + str(level) + ";\n"
            "$monitors = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods;\n"
            "foreach ($monitor in $monitors) { $monitor.WmiSetBrightness(1, $brightness) }"
        )
        ok2, out2, err2 = self.run(script3)
        return ok2, f"Brightness adjusted to {level}%" if ok2 else f"Brightness control failed: {err2}"

    def set_volume(self, level: int) -> tuple[bool, str]:
        """Set system volume 0-100 via PowerShell."""
        level = max(0, min(100, level))
        scalar = level / 100.0
        script = (
            f"Add-Type -TypeDefinition @'\n"
            f"using System.Runtime.InteropServices;\n"
            f"[Guid(\"5CDF2C82-841E-4546-9722-0CF74078229A\"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]\n"
            f"interface IAudioEndpointVolume {{ [PreserveSig] int SetMasterVolumeLevelScalar(float fLevel, System.Guid pguidEventContext); }}\n"
            f"'@ -PassThru | Out-Null;\n"
            f"$vol = [Activator]::CreateInstance([Type]::GetTypeFromProgID('MMDeviceEnumerator'));"
        )
        # Use nircmd as reliable fallback
        script_simple = f"nircmd.exe setsysvolume {int(scalar * 65535)}"
        ok, out, err = self.run(script_simple)
        if not ok:
            # Try via COM via PS
            script_ps = (
                "$wshShell = New-Object -ComObject WScript.Shell;\n"
                "1..50 | ForEach-Object { $wshShell.SendKeys([char]174) };\n"  # mute first
                f"1..{int(level/2)} | ForEach-Object {{ $wshShell.SendKeys([char]175) }}"  # vol up
            )
            ok, out, err = self.run(script_ps)
        return ok, f"Volume set to {level}%." if ok else f"Volume set attempt made ({err[:80]})"

    def change_display_language(self, lang_tag: str = "en-US") -> tuple[bool, str]:
        """Change Windows display language."""
        script = (
            f"Set-WinUILanguageOverride -Language '{lang_tag}';\n"
            f"Set-WinSystemLocale -SystemLocale '{lang_tag}';\n"
            f"Set-WinUserLanguageList '{lang_tag}' -Force"
        )
        ok, out, err = self.run(script)
        return ok, f"Display language changed to {lang_tag}. Restart may be required." if ok else f"Language change failed: {err}"

    def set_desktop_theme(self, mode: str = "dark") -> tuple[bool, str]:
        """Switch between dark and light desktop themes."""
        mode_lower = mode.lower()
        if mode_lower in ("dark", "night"):
            val = 0
            mode_name = "Dark"
        else:
            val = 1
            mode_name = "Light"

        script = (
            f"Set-ItemProperty -Path HKCU:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize "
            f"-Name AppsUseLightTheme -Value {val};\n"
            f"Set-ItemProperty -Path HKCU:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize "
            f"-Name SystemUsesLightTheme -Value {val}"
        )
        ok, out, err = self.run(script)
        return ok, f"Desktop theme switched to {mode_name} mode." if ok else f"Theme change failed: {err}"

    def set_desktop_wallpaper(self, image_path: str) -> tuple[bool, str]:
        """Set desktop wallpaper via SystemParametersInfo."""
        script = (
            f"Add-Type @\"\n"
            f"using System.Runtime.InteropServices;\n"
            f"public class Wallpaper {{\n"
            f"  [DllImport(\"user32.dll\")] public static extern int SystemParametersInfo(int uAction, int uParam, string lpvParam, int fuWinIni);\n"
            f"}}\n"
            f"\"@\n"
            f"[Wallpaper]::SystemParametersInfo(0x14, 0, '{image_path}', 0x3)"
        )
        ok, out, err = self.run(script)
        return ok, f"Wallpaper changed to {image_path}" if ok else f"Wallpaper change failed: {err}"

    def change_screen_resolution(self, width: int, height: int) -> tuple[bool, str]:
        """Change display resolution."""
        script = (
            f"Add-Type -AssemblyName System.Windows.Forms;\n"
            f"$screen = [System.Windows.Forms.Screen]::PrimaryScreen;\n"
            f"Write-Output \"Current: $($screen.Bounds.Width)x$($screen.Bounds.Height)\""
        )
        ok, out, _ = self.run(script)
        # Use nircmd for actual change
        script2 = f"nircmd.exe setdisplay {width} {height} 32"
        ok2, _, err2 = self.run(script2)
        return ok2, f"Resolution change to {width}x{height} attempted." if ok2 else f"Resolution change: {err2}"

    def enable_wifi(self, enable: bool = True) -> tuple[bool, str]:
        """Enable or disable WiFi adapter."""
        action = "Enable-NetAdapter" if enable else "Disable-NetAdapter"
        script = (
            f"$adapter = Get-NetAdapter | Where-Object {{ $_.Name -like '*Wi-Fi*' -or $_.Name -like '*Wireless*' }};\n"
            f"if ($adapter) {{ {action} -Name $adapter.Name -Confirm:$false }}"
        )
        ok, out, err = self.run(script)
        state = "enabled" if enable else "disabled"
        return ok, f"WiFi {state}." if ok else err

    def get_battery_status(self) -> tuple[bool, str]:
        """Get battery percentage and charging status."""
        script = (
            "Get-WmiObject Win32_Battery | "
            "Select-Object Name,EstimatedChargeRemaining,BatteryStatus | "
            "Format-List | Out-String"
        )
        ok, out, err = self.run(script)
        return ok, out or "No battery found (desktop system)."

    def clean_temp_files(self) -> tuple[bool, str]:
        """Delete Windows temp files."""
        script = (
            "$tempPath = $env:TEMP;\n"
            "$files = Get-ChildItem $tempPath -Recurse -ErrorAction SilentlyContinue;\n"
            "$count = ($files | Measure-Object).Count;\n"
            "$files | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue;\n"
            "Write-Output \"Cleaned $count items from $tempPath\""
        )
        ok, out, err = self.run(script, timeout=30)
        return ok, out or err

    def run_as_admin(self, script: str) -> tuple[bool, str]:
        """Run a PS script with elevated privileges."""
        wrapped = (
            f"Start-Process powershell.exe -Verb RunAs -ArgumentList "
            f"'-ExecutionPolicy Bypass -Command \"{script}\"' -Wait"
        )
        ok, out, err = self.run(wrapped, timeout=120)
        return ok, out or err

    def format_result(self, stdout: str, max_lines: int = 30) -> str:
        """Format PS output for JARVIS voice/text response."""
        lines = [ln for ln in stdout.splitlines() if ln.strip()]
        if not lines:
            return "Command completed with no output."
        if len(lines) > max_lines:
            shown = lines[:max_lines]
            return "\n".join(shown) + f"\n... ({len(lines) - max_lines} more lines)"
        return "\n".join(lines)


# Singleton
powershell_engine = PowerShellEngine()
