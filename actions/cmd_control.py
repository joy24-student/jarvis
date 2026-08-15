# actions/cmd_control.py
"""
JARVIS Command Line / Terminal Control Action Module
Executes shell and command-line commands safely.
"""

import os
import sys
import subprocess
from pathlib import Path


def cmd_control(parameters: dict, player=None) -> str:
    """
    Executes a system shell command or script.

    Parameters:
        parameters (dict): Expected to contain:
            - 'command' or 'cmd' or 'script': The command line string to run.
            - 'action' (optional): Action type (default: "run" / "exec")
            - 'timeout' (optional): Execution timeout in seconds (default: 60)
            - 'shell' (optional): Whether to use shell execution (default: True)
            - 'cwd' (optional): Directory to run the command in
        player (optional): UI player instance for logging

    Returns:
        str: Output result of the command execution or error message.
    """
    if not isinstance(parameters, dict):
        return "Command control error: Parameters must be a dictionary."

    # Extract command string from common parameter keys
    cmd_str = (
        parameters.get("command")
        or parameters.get("cmd")
        or parameters.get("script")
        or parameters.get("action_input")
        or ""
    )

    if not cmd_str and "action" in parameters:
        act = str(parameters["action"]).strip()
        if act not in ("run", "exec", "execute", "cmd"):
            cmd_str = act

    if not cmd_str:
        return "Command control error: No command specified in parameters."

    timeout = parameters.get("timeout", 60)
    try:
        timeout = float(timeout)
    except (ValueError, TypeError):
        timeout = 60.0

    cwd = parameters.get("cwd") or parameters.get("working_dir")
    if cwd:
        cwd_path = Path(cwd).expanduser().resolve()
        if cwd_path.exists() and cwd_path.is_dir():
            cwd = str(cwd_path)
        else:
            cwd = None
    else:
        cwd = None

    use_shell = bool(parameters.get("shell", True))

    if player and hasattr(player, "write_log"):
        try:
            player.write_log(f"[cmd_control] Executing: {cmd_str[:60]}")
        except Exception:
            pass

    try:
        result = subprocess.run(
            cmd_str,
            shell=use_shell,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd,
            errors="replace"
        )

        stdout = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()

        output_parts = []
        if stdout:
            output_parts.append(stdout)
        if stderr:
            output_parts.append(f"[stderr]\n{stderr}")

        output = "\n".join(output_parts) if output_parts else "Command executed successfully with no output."

        if result.returncode != 0:
            output = f"[Exit Code {result.returncode}]\n{output}"

        if player and hasattr(player, "write_log"):
            try:
                player.write_log(f"[cmd_control] Result: {output[:60]}")
            except Exception:
                pass

        return output

    except subprocess.TimeoutExpired:
        msg = f"Command control error: Command timed out after {timeout} seconds."
        if player and hasattr(player, "write_log"):
            try:
                player.write_log(f"[cmd_control] {msg}")
            except Exception:
                pass
        return msg

    except Exception as e:
        msg = f"Command control error: {e}"
        if player and hasattr(player, "write_log"):
            try:
                player.write_log(f"[cmd_control] {msg}")
            except Exception:
                pass
        return msg
