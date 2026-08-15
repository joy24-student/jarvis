"""
JARVIS v10 - State Manager
===========================
Centralized state for the entire automation platform.
Tracks: active app, current task, execution context, history.
"""
from __future__ import annotations
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class PlatformState(Enum):
    IDLE       = "idle"
    PLANNING   = "planning"
    EXECUTING  = "executing"
    WAITING    = "waiting"       # Waiting for app/element
    RECOVERING = "recovering"
    PAUSED     = "paused"
    ERROR      = "error"


@dataclass
class AppContext:
    """Represents the currently focused application."""
    name: str          = ""
    exe_name: str      = ""
    hwnd: int          = 0
    pid: int           = 0
    window_title: str  = ""
    plugin_name: str   = ""      # Which plugin handles this app
    api_available: bool = False
    uia_available: bool = True
    focused_at: float  = 0.0

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "exe_name": self.exe_name,
            "hwnd": self.hwnd,
            "pid": self.pid,
            "window_title": self.window_title,
            "plugin_name": self.plugin_name,
            "api_available": self.api_available,
        }


@dataclass
class TaskContext:
    """Represents the currently executing task."""
    task_id: str           = ""
    goal: str              = ""
    app: str               = ""
    plugin: str            = ""
    method: str            = ""      # api | uia | keyboard | vision
    current_step: int      = 0
    total_steps: int       = 0
    step_name: str         = ""
    started_at: float      = field(default_factory=time.time)
    retries: int           = 0
    variables: dict        = field(default_factory=dict)
    checkpoints: list      = field(default_factory=list)

    @property
    def elapsed(self) -> float:
        return round(time.time() - self.started_at, 2)

    def set_checkpoint(self, name: str, data: dict | None = None):
        self.checkpoints.append({
            "name": name,
            "step": self.current_step,
            "time": time.time(),
            "data": data or {},
        })


class StateManager:
    """
    Thread-safe centralized state for JARVIS v10.
    """
    _instance: "StateManager | None" = None
    _lock = threading.Lock()

    def __new__(cls) -> "StateManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._state_lock = threading.Lock()

        self.platform_state = PlatformState.IDLE
        self.app_context    = AppContext()
        self.task_context   = TaskContext()
        self.loaded_plugins: dict[str, Any] = {}
        self.history: list[dict] = []
        self._max_history = 100
        self.session_start = time.time()
        self.error_count   = 0
        self.task_count    = 0
        self.success_count = 0

    # ── State transitions ──────────────────────────────────────────────────────
    def set_state(self, state: PlatformState):
        with self._state_lock:
            self.platform_state = state
        from automation_platform.core.event_bus import bus
        bus.publish("state.changed", {"state": state.value}, source="state_manager")

    def set_idle(self):    self.set_state(PlatformState.IDLE)
    def set_planning(self): self.set_state(PlatformState.PLANNING)
    def set_executing(self): self.set_state(PlatformState.EXECUTING)
    def set_waiting(self):  self.set_state(PlatformState.WAITING)
    def set_recovering(self): self.set_state(PlatformState.RECOVERING)
    def set_error(self):    self.set_state(PlatformState.ERROR)
    def set_paused(self):   self.set_state(PlatformState.PAUSED)

    # ── App context ────────────────────────────────────────────────────────────
    def update_app(self, **kwargs):
        with self._state_lock:
            for k, v in kwargs.items():
                if hasattr(self.app_context, k):
                    setattr(self.app_context, k, v)
            self.app_context.focused_at = time.time()
        from automation_platform.core.event_bus import bus
        bus.publish("app.focused", self.app_context.to_dict(), source="state_manager")

    def get_current_app(self) -> AppContext:
        with self._state_lock:
            return self.app_context

    # ── Task context ───────────────────────────────────────────────────────────
    def begin_task(self, task_id: str, goal: str, app: str = "", plugin: str = ""):
        with self._state_lock:
            self.task_context = TaskContext(
                task_id=task_id, goal=goal, app=app, plugin=plugin
            )
            self.task_count += 1
        self.set_executing()
        from automation_platform.core.event_bus import bus
        bus.publish("task.started", {"task_id": task_id, "goal": goal, "app": app}, source="state_manager")

    def update_step(self, step_index: int, step_name: str, total: int | None = None):
        with self._state_lock:
            self.task_context.current_step = step_index
            self.task_context.step_name    = step_name
            if total is not None:
                self.task_context.total_steps = total
        from automation_platform.core.event_bus import bus
        bus.publish("workflow.step", {
            "step_index": step_index, "step_name": step_name,
            "task_id": self.task_context.task_id
        }, source="state_manager")

    def complete_task(self, result: str = ""):
        with self._state_lock:
            tid = self.task_context.task_id
            self.success_count += 1
            self.history.append({
                "task_id": tid,
                "goal":    self.task_context.goal,
                "app":     self.task_context.app,
                "method":  self.task_context.method,
                "elapsed": self.task_context.elapsed,
                "status":  "completed",
                "result":  result,
                "time":    time.time(),
            })
            if len(self.history) > self._max_history:
                self.history.pop(0)
        self.set_idle()
        from automation_platform.core.event_bus import bus
        bus.publish("task.completed", {"task_id": tid, "result": result}, source="state_manager")

    def fail_task(self, error: str = ""):
        with self._state_lock:
            tid = self.task_context.task_id
            self.error_count += 1
            self.history.append({
                "task_id": tid,
                "goal":    self.task_context.goal,
                "app":     self.task_context.app,
                "elapsed": self.task_context.elapsed,
                "status":  "failed",
                "error":   error,
                "time":    time.time(),
            })
        self.set_idle()
        from automation_platform.core.event_bus import bus
        bus.publish("task.failed", {"task_id": tid, "error": error}, source="state_manager")

    # ── Plugin registry ────────────────────────────────────────────────────────
    def register_plugin(self, name: str, plugin: Any):
        with self._state_lock:
            self.loaded_plugins[name.lower()] = plugin
        from automation_platform.core.event_bus import bus
        bus.publish("plugin.loaded", {"plugin_name": name}, source="state_manager")

    def get_plugin(self, name: str) -> Any | None:
        return self.loaded_plugins.get(name.lower())

    def list_plugins(self) -> list[str]:
        return list(self.loaded_plugins.keys())

    # ── Summary ────────────────────────────────────────────────────────────────
    def get_summary(self) -> dict:
        uptime = round(time.time() - self.session_start, 0)
        return {
            "state":         self.platform_state.value,
            "current_app":   self.app_context.name,
            "current_task":  self.task_context.goal[:50],
            "plugins":       self.list_plugins(),
            "tasks_run":     self.task_count,
            "tasks_success": self.success_count,
            "errors":        self.error_count,
            "uptime_s":      uptime,
        }


# Singleton
state = StateManager()
