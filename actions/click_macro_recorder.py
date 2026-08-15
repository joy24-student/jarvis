"""
click_macro_recorder.py
JARVIS Full Workflow Macro Recorder & Scheduler
================================================
Records complete user workflows including:
  - Mouse clicks (left, right, double-click)
  - Scroll events (up, down, wheel)
  - Drag & Drop sequences
  - Text input / keyboard strokes
  - Full multi-step workflow sequences

Then replays the recorded workflow:
  - N times (repeat count)
  - Every X seconds/minutes (interval schedule)
  - Or both (repeat N times every X interval)

Actions:
  record_start   -- Begin recording all input events
  record_stop    -- Stop recording and save macro
  play           -- Play a saved macro once
  start          -- Start scheduled/repeated playback
  stop           -- Stop all running schedules
  list           -- List all saved macros
  info           -- Show macro details (events)
  clear          -- Delete a macro
  clear_all      -- Delete all macros
"""
from __future__ import annotations

import json
import time
import threading
import sys
from pathlib import Path
from datetime import datetime
from typing import Any

try:
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False

BASE_DIR   = Path(__file__).resolve().parent.parent
MACRO_PATH = BASE_DIR / "config" / "workflow_macros.json"

# Global state
_active_schedules: dict[str, dict] = {}
_recording_state: dict[str, Any] = {
    "active": False,
    "name": None,
    "events": [],
    "start_time": None,
    "listeners": [],
}
_state_lock = threading.Lock()


# ── Persistence ──────────────────────────────────────────────────────────────

def _load_macros() -> dict:
    try:
        if MACRO_PATH.exists():
            return json.loads(MACRO_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_macros(macros: dict) -> None:
    try:
        MACRO_PATH.parent.mkdir(parents=True, exist_ok=True)
        MACRO_PATH.write_text(json.dumps(macros, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"[MacroRecorder] Save error: {e}")


# ── Playback Engine ──────────────────────────────────────────────────────────

def _play_macro_events(events: list[dict], speed: float = 1.0) -> tuple[bool, str]:
    """Replay recorded macro events in strict chronological order with ultra-fast execution."""
    if not _PYAUTOGUI:
        return False, "PyAutoGUI not available."
    if not events:
        return False, "No events in macro."

    print(f"[MacroRecorder] ⚡ Playing {len(events)} events (Strict Order) at max speed...")

    for i, ev in enumerate(events):
        ev_type = ev.get("type", "")
        # High speed execution: cap idle pauses at 0.08s max
        raw_delay = ev.get("delay", 0.0) / speed
        delay = min(raw_delay, 0.08)
        if delay > 0.01:
            time.sleep(delay)

        try:
            if ev_type == "click":
                btn   = ev.get("button", "left")
                x, y  = int(ev.get("x", 0)), int(ev.get("y", 0))
                n     = int(ev.get("n", 1))
                pyautogui.click(x, y, button=btn, clicks=n, interval=0.01)
                time.sleep(0.02)
                print(f"[MacroRecorder]   Step {i+1}/{len(events)}: click({x},{y}) [{btn}]")

            elif ev_type == "scroll":
                x, y = int(ev.get("x", 0)), int(ev.get("y", 0))
                dx   = ev.get("dx", 0)
                dy   = ev.get("dy", 0)
                if dy != 0:
                    pyautogui.scroll(int(dy), x=x, y=y)
                print(f"[MacroRecorder]   Step {i+1}/{len(events)}: scroll({x},{y}) dy={dy}")

            elif ev_type == "drag":
                x1, y1 = int(ev.get("x1", 0)), int(ev.get("y1", 0))
                x2, y2 = int(ev.get("x2", 0)), int(ev.get("y2", 0))
                dur    = min(ev.get("duration", 0.1), 0.15)
                pyautogui.moveTo(x1, y1)
                pyautogui.dragTo(x2, y2, duration=dur, button="left")
                print(f"[MacroRecorder]   Step {i+1}/{len(events)}: drag({x1},{y1})->({x2},{y2})")

            elif ev_type == "move":
                x, y = int(ev.get("x", 0)), int(ev.get("y", 0))
                pyautogui.moveTo(x, y)

            elif ev_type == "key":
                key  = ev.get("key", "")
                mods = ev.get("modifiers", [])
                if key:
                    if mods:
                        pyautogui.hotkey(*mods, key)
                    else:
                        pyautogui.press(key)
                    print(f"[MacroRecorder]   Step {i+1}/{len(events)}: key({mods}+{key})")

            elif ev_type == "type":
                text = ev.get("text", "")
                if text:
                    if _PYPERCLIP_OK:
                        import pyperclip
                        pyperclip.copy(text)
                        pyautogui.hotkey("ctrl", "v")
                    else:
                        pyautogui.write(text, interval=0.005)
                    time.sleep(0.03)
                    print(f"[MacroRecorder]   Step {i+1}/{len(events)}: type('{text[:30]}...')")

            elif ev_type == "hotkey":
                keys = ev.get("keys", [])
                if keys:
                    pyautogui.hotkey(*keys)
                    print(f"[MacroRecorder]   Step {i+1}/{len(events)}: hotkey({'+'.join(keys)})")

            elif ev_type == "wait":
                wait_dur = min(float(ev.get("duration", 0.5)), 1.0)
                time.sleep(wait_dur / speed)
                print(f"[MacroRecorder]   Step {i+1}/{len(events)}: wait({wait_dur}s)")

        except Exception as e:
            print(f"[MacroRecorder] Step {i+1} error: {e}")

    return True, f"Played {len(events)} steps successfully."


try:
    import pyperclip as _pc
    _PYPERCLIP_OK = True
except ImportError:
    _PYPERCLIP_OK = False


# ── pynput Recording Engine ──────────────────────────────────────────────────

def _start_pynput_recording(name: str, speak=None) -> tuple[bool, str]:
    """Start recording all mouse and keyboard events using pynput."""
    from pynput import mouse as pm, keyboard as pk

    with _state_lock:
        if _recording_state["active"]:
            return False, "Already recording. Say 'stop recording' first."
        _recording_state["active"]     = True
        _recording_state["name"]       = name
        _recording_state["events"]     = []
        _recording_state["start_time"] = time.time()
        _recording_state["listeners"]  = []

    last_ts = {"t": time.time()}
    drag_start = {"x": None, "y": None, "button": None}
    pressed_keys = set()

    def _get_delay() -> float:
        now = time.time()
        d = now - last_ts["t"]
        last_ts["t"] = now
        return round(d, 4)

    def _record(ev_dict: dict):
        ev_dict["delay"] = _get_delay()
        with _state_lock:
            _recording_state["events"].append(ev_dict)

    # Keyboard listener buffer
    _typed_buffer = {"text": "", "last_special": False}

    def _flush_text():
        """Flush accumulated typed text as a type event."""
        if _typed_buffer["text"]:
            _record({"type": "type", "text": _typed_buffer["text"]})
            _typed_buffer["text"] = ""

    # Mouse listener (flushes typed text BEFORE capturing click)
    def on_click(x, y, button, pressed):
        if not _recording_state["active"]:
            return False
        btn = "left" if button == pm.Button.left else (
              "right" if button == pm.Button.right else "middle")
        if pressed:
            # FLUSH ANY TYPED TEXT BEFORE MOUSE DOWN / CLICK!
            _flush_text()
            drag_start["x"] = x
            drag_start["y"] = y
            drag_start["button"] = btn
        else:
            # Check if it was a drag (moved more than 10px)
            sx, sy = drag_start.get("x"), drag_start.get("y")
            if sx is not None and (abs(x - sx) > 10 or abs(y - sy) > 10):
                _record({"type": "drag", "x1": int(sx), "y1": int(sy),
                          "x2": int(x), "y2": int(y), "duration": 0.3})
            else:
                _record({"type": "click", "x": int(x), "y": int(y),
                          "button": btn, "n": 1})

    def on_scroll(x, y, dx, dy):
        if not _recording_state["active"]:
            return False
        _record({"type": "scroll", "x": int(x), "y": int(y),
                  "dx": dx, "dy": dy})

    # Keyboard listener
    _typed_buffer = {"text": "", "last_special": False}

    def _flush_text():
        """Flush accumulated typed text as a type event."""
        if _typed_buffer["text"]:
            _record({"type": "type", "text": _typed_buffer["text"]})
            _typed_buffer["text"] = ""

    def on_key_press(key):
        if not _recording_state["active"]:
            return False
        try:
            ch = key.char
            if ch:
                _typed_buffer["text"] += ch
                _typed_buffer["last_special"] = False
                return
        except AttributeError:
            pass
        # Special key — flush typed text first
        _flush_text()
        key_name = key.name if hasattr(key, "name") else str(key).replace("Key.", "")
        # Detect modifier + key combos
        mods = []
        if pk.Key.ctrl_l in pressed_keys or pk.Key.ctrl_r in pressed_keys:
            mods.append("ctrl")
        if pk.Key.alt_l in pressed_keys or pk.Key.alt_r in pressed_keys:
            mods.append("alt")
        if pk.Key.shift in pressed_keys or pk.Key.shift_r in pressed_keys:
            mods.append("shift")
        if pk.Key.cmd in pressed_keys:
            mods.append("win")
        pressed_keys.add(key)
        if mods:
            _record({"type": "hotkey", "keys": mods + [key_name]})
        elif key_name not in ("ctrl_l", "ctrl_r", "alt_l", "alt_r",
                               "shift", "shift_r", "cmd", "ctrl"):
            _record({"type": "key", "key": key_name, "modifiers": []})

    def on_key_release(key):
        pressed_keys.discard(key)

    mouse_listener    = pm.Listener(on_click=on_click, on_scroll=on_scroll)
    keyboard_listener = pk.Listener(on_press=on_key_press, on_release=on_key_release)

    mouse_listener.start()
    keyboard_listener.start()

    with _state_lock:
        _recording_state["listeners"] = [mouse_listener, keyboard_listener]
        _recording_state["flush_text"] = _flush_text

    print(f"[MacroRecorder] Recording started: '{name}'")
    if speak:
        speak(f"Recording started, sir. I'm capturing all your mouse and keyboard actions. Say 'stop recording' when done.")

    return True, f"Recording started as '{name}'. Perform your workflow now. Say 'stop recording' when done."


def _stop_pynput_recording(speak=None) -> tuple[bool, str, dict | None]:
    """Stop the active recording and return the macro data."""
    with _state_lock:
        if not _recording_state["active"]:
            return False, "No active recording.", None

        # Flush any buffered text
        flush = _recording_state.get("flush_text")
        if flush:
            flush()

        # Stop listeners
        for listener in _recording_state.get("listeners", []):
            try:
                listener.stop()
            except Exception:
                pass

        name   = _recording_state["name"]
        events = list(_recording_state["events"])
        dur    = time.time() - _recording_state["start_time"]

        _recording_state["active"]    = False
        _recording_state["events"]    = []
        _recording_state["listeners"] = []
        _recording_state["name"]      = None

    if not events:
        return False, "No events were recorded.", None

    macro_data = {
        "name":       name,
        "events":     events,
        "duration":   round(dur, 2),
        "event_count": len(events),
        "created":    datetime.now().isoformat(),
    }

    # Save
    macros = _load_macros()
    macros[name] = macro_data
    _save_macros(macros)

    # Summary
    types = {}
    for ev in events:
        t = ev.get("type", "?")
        types[t] = types.get(t, 0) + 1

    summary = ", ".join(f"{v}x {k}" for k, v in types.items())
    msg = f"Recording '{name}' saved: {len(events)} events ({summary}) in {dur:.1f}s."
    print(f"[MacroRecorder] {msg}")
    if speak:
        speak(f"Recording complete, sir. Saved {len(events)} actions including {summary}.")

    return True, msg, macro_data


# ── Action Handlers ──────────────────────────────────────────────────────────

def _handle_record_start(params: dict, speak=None) -> str:
    name = params.get("name", f"workflow_{datetime.now().strftime('%H%M%S')}")
    try:
        ok, msg = _start_pynput_recording(name, speak=speak)
        return msg
    except ImportError:
        # pynput not available — offer fallback
        return (
            "pynput library not installed, sir. "
            "Run: pip install pynput — then try again."
        )
    except Exception as e:
        return f"Could not start recording: {e}"


def _handle_record_stop(params: dict, speak=None) -> str:
    ok, msg, macro = _stop_pynput_recording(speak=speak)
    if not ok:
        return msg
    return msg


def _handle_play(params: dict, speak=None) -> str:
    name   = params.get("name", "")
    speed  = float(params.get("speed", 1.0))
    macros = _load_macros()

    if not macros:
        return "No macros saved yet, sir."

    if not name:
        name = sorted(macros.keys())[-1]

    if name not in macros:
        return f"Macro '{name}' not found. Available: {list(macros.keys())}"

    macro  = macros[name]
    events = macro.get("events", [])

    if speak:
        speak(f"Playing macro '{name}', sir.")

    ok, msg = _play_macro_events(events, speed=speed)
    return msg


def _handle_start(params: dict, speak=None) -> str:
    """Start scheduled/repeated playback."""
    name          = params.get("name", "")
    repeat_count  = int(params.get("repeat", 0))   # 0 = infinite
    interval_sec  = int(params.get("interval", 0)) # 0 = no wait between repeats
    speed         = float(params.get("speed", 1.0))

    # Parse interval_raw: "5 minutes", "30 seconds", "10"
    raw = str(params.get("interval_raw", "")).lower().strip()
    if raw:
        if "minute" in raw or "min" in raw:
            num = float("".join(c for c in raw if c.isdigit() or c == ".") or 5)
            interval_sec = int(num * 60)
        elif "second" in raw or "sec" in raw:
            interval_sec = int(float("".join(c for c in raw if c.isdigit() or c == ".") or 30))
        else:
            try:
                val = float("".join(c for c in raw if c.isdigit() or c == "."))
                interval_sec = int(val * 60) if val < 100 else int(val)
            except Exception:
                pass

    macros = _load_macros()
    if not macros:
        return "No macros recorded yet, sir. Record one first."
    if not name:
        name = sorted(macros.keys())[-1]
    if name not in macros:
        return f"Macro '{name}' not found. Available: {list(macros.keys())}"

    macro  = macros[name]
    events = macro.get("events", [])

    # Stop existing schedule for same macro
    with _state_lock:
        if name in _active_schedules:
            _active_schedules[name]["stop"] = True

    stop_flag = {"stop": False}

    def _loop():
        count = 0
        total = repeat_count if repeat_count > 0 else float("inf")
        print(f"[MacroRecorder] Schedule: '{name}' repeat={'∞' if repeat_count == 0 else repeat_count}x every {interval_sec}s")
        while not stop_flag["stop"] and count < total:
            count += 1
            print(f"[MacroRecorder] Execution #{count} of '{name}'")
            _play_macro_events(events, speed=speed)
            if count < total and not stop_flag["stop"]:
                if interval_sec > 0:
                    # Sleep in chunks so we can stop quickly
                    for _ in range(interval_sec * 10):
                        if stop_flag["stop"]:
                            break
                        time.sleep(0.1)
        if stop_flag["stop"]:
            print(f"[MacroRecorder] Schedule '{name}' stopped by user.")
        else:
            print(f"[MacroRecorder] Schedule '{name}' completed {count} runs.")

    t = threading.Thread(target=_loop, daemon=True, name=f"macro_{name}")
    t.start()

    with _state_lock:
        _active_schedules[name] = {
            "stop": stop_flag,
            "thread": t,
            "interval": interval_sec,
            "repeat": repeat_count,
        }

    # Human-readable description
    repeat_str   = f"{repeat_count} times" if repeat_count > 0 else "indefinitely"
    interval_str = f"every {interval_sec // 60}m{interval_sec % 60}s" if interval_sec > 0 else "continuously"
    msg = f"Macro '{name}' scheduled to run {repeat_str} {interval_str}."

    if speak:
        speak(f"Starting macro '{name}', sir. It will run {repeat_str} {interval_str}.")

    return msg


def _handle_stop(params: dict, speak=None) -> str:
    name = params.get("name", "")

    with _state_lock:
        # Also stop any active recording
        if _recording_state["active"]:
            ok, msg, _ = _stop_pynput_recording()

        if not _active_schedules:
            return "No active macro schedules running, sir."

        if name and name in _active_schedules:
            _active_schedules[name]["stop"]["stop"] = True
            del _active_schedules[name]
            if speak:
                speak(f"Stopped macro schedule for '{name}', sir.")
            return f"Stopped schedule for '{name}'."

        for v in _active_schedules.values():
            v["stop"]["stop"] = True
        _active_schedules.clear()

    if speak:
        speak("All macro schedules stopped, sir.")
    return "All macro schedules stopped."


def _handle_list(params: dict, speak=None) -> str:
    macros = _load_macros()
    if not macros:
        return "No macros saved yet, sir."

    lines = ["Saved workflow macros:"]
    for nm, m in macros.items():
        ec      = m.get("event_count", len(m.get("events", [])))
        dur     = m.get("duration", 0)
        created = m.get("created", "")[:16]
        status  = "RUNNING" if nm in _active_schedules else "idle"
        if status == "RUNNING":
            sched = _active_schedules[nm]
            rep   = sched["repeat"]
            inv   = sched["interval"]
            status += f" (repeat={'∞' if rep==0 else rep}x, every {inv}s)"
        lines.append(f"  '{nm}': {ec} events, {dur:.1f}s duration [{created}] {status}")
    recording_status = " | CURRENTLY RECORDING" if _recording_state["active"] else ""
    return "\n".join(lines) + recording_status


def _handle_info(params: dict, speak=None) -> str:
    name   = params.get("name", "")
    macros = _load_macros()
    if not name:
        name = sorted(macros.keys())[-1] if macros else ""
    if not name or name not in macros:
        return f"Macro '{name}' not found."

    macro  = macros[name]
    events = macro.get("events", [])
    types  = {}
    for ev in events:
        t = ev.get("type", "?")
        types[t] = types.get(t, 0) + 1

    lines = [
        f"Macro: '{name}'",
        f"Events: {len(events)}",
        f"Duration: {macro.get('duration', 0):.1f}s",
        f"Created: {macro.get('created', 'unknown')}",
        f"Event breakdown:",
    ]
    for t, c in types.items():
        lines.append(f"  - {t}: {c}")
    return "\n".join(lines)


def _handle_clear(params: dict, speak=None) -> str:
    name   = params.get("name", "")
    macros = _load_macros()
    if not name:
        return "Please specify a macro name, sir."
    if name not in macros:
        return f"Macro '{name}' not found."
    with _state_lock:
        if name in _active_schedules:
            _active_schedules[name]["stop"]["stop"] = True
            del _active_schedules[name]
    del macros[name]
    _save_macros(macros)
    return f"Macro '{name}' deleted."


def _handle_clear_all(params: dict, speak=None) -> str:
    with _state_lock:
        for v in _active_schedules.values():
            v["stop"]["stop"] = True
        _active_schedules.clear()
    _save_macros({})
    return "All macros cleared."


# ── Dispatch ─────────────────────────────────────────────────────────────────

_ACTION_MAP = {
    "record_start":  _handle_record_start,
    "record":        _handle_record_start,    # alias
    "record_stop":   _handle_record_stop,
    "stop_record":   _handle_record_stop,     # alias
    "play":          _handle_play,
    "start":         _handle_start,
    "run":           _handle_start,           # alias
    "stop":          _handle_stop,
    "list":          _handle_list,
    "info":          _handle_info,
    "clear":         _handle_clear,
    "clear_all":     _handle_clear_all,
}


def click_macro_recorder(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
    speak=None,
) -> str:
    params = parameters or {}
    action = params.get("action", "list").lower().strip()

    if player:
        player.write_log(f"[MacroRecorder] Action: {action}")
    print(f"[MacroRecorder] Action: {action}  Params: {params}")

    handler = _ACTION_MAP.get(action)
    if handler is None:
        available = list(_ACTION_MAP.keys())
        return (
            f"Unknown action '{action}'. "
            f"Available: record_start, record_stop, play, start, stop, list, info, clear, clear_all."
        )

    try:
        return handler(params, speak) or "Done."
    except Exception as e:
        print(f"[MacroRecorder] Error in {action}: {e}")
        import traceback
        traceback.print_exc()
        return f"Macro {action} failed, sir: {e}"
