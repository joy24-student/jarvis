"""
JARVIS v10 - Plugin Base Class & Plugin Loader
===============================================
All application plugins inherit from BasePlugin.
The loader discovers, validates, and initializes plugins automatically.

Plugin priority order:
  1. Official API / COM SDK
  2. Windows UI Automation (UIA)
  3. Keyboard shortcuts / macros
  4. Vision + OCR (fallback)

Each plugin implements the full execute() with automatic method selection.
"""
from __future__ import annotations
import importlib
import json
import time
import uuid
from abc import ABC, abstractmethod
from enum import Enum
from pathlib import Path
from typing import Any, Optional

BASE_DIR     = Path(__file__).resolve().parent.parent.parent
PLUGINS_DIR  = Path(__file__).resolve().parent
KNOWLEDGE_DIR = BASE_DIR / "automation_platform" / "knowledge" / "apps"
KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)


class ExecutionMethod(Enum):
    API      = "api"       # Official SDK / COM API
    UIA      = "uia"       # Windows UI Automation
    KEYBOARD = "keyboard"  # Shortcut macros
    VISION   = "vision"    # Vision + OCR fallback


class ActionResult:
    """Result of a plugin action execution."""
    def __init__(
        self,
        success: bool,
        message: str = "",
        method: ExecutionMethod = ExecutionMethod.UIA,
        data: dict | None = None,
        elapsed: float = 0.0,
    ):
        self.success  = success
        self.message  = message
        self.method   = method
        self.data     = data or {}
        self.elapsed  = elapsed
        self.timestamp = time.time()

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "message": self.message,
            "method":  self.method.value,
            "data":    self.data,
            "elapsed": self.elapsed,
        }

    def __bool__(self):
        return self.success

    def __repr__(self):
        status = "OK" if self.success else "FAIL"
        return f"ActionResult({status}, method={self.method.value}, msg={self.message!r})"


class BasePlugin(ABC):
    """
    Abstract base class for all JARVIS v10 application plugins.

    Subclasses must implement:
        initialize()   — connect to the app, load its API
        detect()       — check if this app is currently open/focused
        execute()      — run a natural language action
        shutdown()     — clean up API connections

    Optionally override:
        verify()       — verify an action completed successfully
        recover()      — recover from a failed action
        profile()      — scan and store the app's UI layout
    """

    # ── Class-level metadata (set in subclass) ──────────────────────────────────
    name:         str = ""          # e.g. "SolidWorks"
    exe_keywords: list[str] = []    # exe/title keywords to detect this app
    version:      str = "1.0.0"
    author:       str = "JARVIS"
    description:  str = ""

    # Supported execution methods in priority order
    supported_methods: list[ExecutionMethod] = [
        ExecutionMethod.API,
        ExecutionMethod.UIA,
        ExecutionMethod.KEYBOARD,
        ExecutionMethod.VISION,
    ]

    def __init__(self):
        from automation_platform.core.logger import log
        from automation_platform.core.event_bus import bus
        self._log = log.get(f"plugin.{self.name.lower()}")
        self._bus = bus
        self._api_connected = False
        self._knowledge = self._load_knowledge()
        self._exec_stats: dict[str, int] = {m.value: 0 for m in ExecutionMethod}
        self._log.info(f"Plugin '{self.name}' initialized (v{self.version})")

    # ── Knowledge Base ─────────────────────────────────────────────────────────
    def _knowledge_path(self) -> Path:
        return KNOWLEDGE_DIR / f"{self.name.lower()}.json"

    def _load_knowledge(self) -> dict:
        path = self._knowledge_path()
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "app":       self.name,
            "shortcuts": {},
            "menus":     {},
            "panels":    {},
            "workflows": {},
            "ui_map":    {},
            "version":   "",
        }

    def save_knowledge(self):
        path = self._knowledge_path()
        path.write_text(json.dumps(self._knowledge, indent=2, ensure_ascii=False), encoding="utf-8")
        self._log.debug(f"Knowledge saved: {path}")

    def get_shortcut(self, action: str) -> str | None:
        return self._knowledge.get("shortcuts", {}).get(action)

    def set_shortcut(self, action: str, shortcut: str):
        self._knowledge.setdefault("shortcuts", {})[action] = shortcut
        self.save_knowledge()

    def get_workflow(self, name: str) -> list[dict] | None:
        return self._knowledge.get("workflows", {}).get(name)

    def save_workflow(self, name: str, steps: list[dict]):
        self._knowledge.setdefault("workflows", {})[name] = steps
        self.save_knowledge()
        self._log.info(f"Workflow '{name}' saved ({len(steps)} steps)")

    # ── Abstract Interface ─────────────────────────────────────────────────────
    @abstractmethod
    def initialize(self) -> bool:
        """
        Connect to app API / COM server.
        Return True if API connection succeeded.
        """
        ...

    @abstractmethod
    def detect(self) -> bool:
        """
        Return True if this app is currently open and focused.
        Used by the orchestrator to auto-select the right plugin.
        """
        ...

    @abstractmethod
    def execute(self, action: str, parameters: dict | None = None) -> ActionResult:
        """
        Execute a natural language action in the application.
        Internally selects the best method (API → UIA → keyboard → vision).
        """
        ...

    def shutdown(self):
        """Clean up API connections. Override if needed."""
        self._log.info(f"Plugin '{self.name}' shutting down.")

    def verify(self, action: str, parameters: dict | None = None) -> bool:
        """
        Verify that an action completed correctly.
        Default: always returns True (override in subclass for smart verification).
        """
        return True

    def recover(self, action: str, error: str) -> ActionResult:
        """
        Attempt to recover from a failed action.
        Default: try next method in priority list.
        """
        self._log.warning(f"Recover called for action='{action}', error='{error}'")
        return ActionResult(False, f"Recovery not implemented for {self.name}", elapsed=0)

    def profile(self) -> dict:
        """
        Scan and store this app's UI layout.
        Default implementation uses UIA to enumerate the UI tree.
        """
        self._log.info(f"Profiling {self.name}...")
        from automation_platform.automation.ui_automation import uia_engine
        from automation_platform.automation.window_manager import window_manager

        win = window_manager.find_window(self.name)
        if not win:
            return {"error": f"{self.name} window not found"}

        tree = uia_engine.get_element_tree(hwnd=win.hwnd, depth=3)
        buttons = uia_engine.get_all_buttons(hwnd=win.hwnd)
        menus   = uia_engine.get_all_menus(hwnd=win.hwnd)

        profile_data = {
            "app":     self.name,
            "hwnd":    win.hwnd,
            "title":   win.title,
            "size":    f"{win.width}x{win.height}",
            "buttons": buttons[:50],
            "menus":   menus,
            "ui_tree": tree[:100],
            "profiled_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._knowledge["ui_map"] = profile_data
        self.save_knowledge()
        self._log.info(f"Profile complete: {len(buttons)} buttons, {len(menus)} menus, {len(tree)} elements")
        return profile_data

    # ── Method Selection ────────────────────────────────────────────────────────
    def best_method(self) -> ExecutionMethod:
        """Return the best available execution method for this plugin."""
        if self._api_connected and ExecutionMethod.API in self.supported_methods:
            return ExecutionMethod.API
        from automation_platform.automation.ui_automation import uia_engine
        if uia_engine.is_available() and ExecutionMethod.UIA in self.supported_methods:
            return ExecutionMethod.UIA
        if ExecutionMethod.KEYBOARD in self.supported_methods:
            return ExecutionMethod.KEYBOARD
        return ExecutionMethod.VISION

    def _use_keyboard(self, shortcut: str) -> ActionResult:
        """Execute a keyboard shortcut."""
        from automation_platform.automation.keyboard import keyboard_engine
        t0 = time.time()
        ok = keyboard_engine.hotkey(shortcut)
        return ActionResult(ok, f"Shortcut '{shortcut}' sent", ExecutionMethod.KEYBOARD, elapsed=time.time()-t0)

    def _use_uia_click(self, element_title: str) -> ActionResult:
        """Click a UI element by title."""
        from automation_platform.automation.ui_automation import uia_engine
        t0 = time.time()
        ok = uia_engine.click(title=element_title)
        return ActionResult(ok, f"Clicked '{element_title}'", ExecutionMethod.UIA, elapsed=time.time()-t0)

    def _use_vision_click(self, description: str) -> ActionResult:
        """Find and click element using Gemini Vision."""
        from automation_platform.vision.locator import vision_engine
        t0 = time.time()
        ok, msg = vision_engine.find_and_click(description)
        return ActionResult(ok, msg, ExecutionMethod.VISION, elapsed=time.time()-t0)

    def get_stats(self) -> dict:
        """Return execution method usage statistics."""
        return {
            "plugin": self.name,
            "api_connected": self._api_connected,
            "best_method": self.best_method().value,
            "exec_stats": self._exec_stats,
        }


class PluginLoader:
    """
    Auto-discovers and loads all application plugins.
    """

    def __init__(self):
        from automation_platform.core.logger import log
        self._log = log.get("plugin_loader")
        self._plugins: dict[str, BasePlugin] = {}

    def load_all(self) -> dict[str, BasePlugin]:
        """Discover and load all plugins from the plugins/ directory."""
        plugin_dirs = [d for d in PLUGINS_DIR.iterdir() if d.is_dir() and not d.name.startswith("_")]

        for plugin_dir in plugin_dirs:
            plugin_file = plugin_dir / "plugin.py"
            if not plugin_file.exists():
                continue
            try:
                module_path = f"automation_platform.plugins.{plugin_dir.name}.plugin"
                module = importlib.import_module(module_path)
                plugin_class = getattr(module, "Plugin", None)
                if plugin_class and issubclass(plugin_class, BasePlugin):
                    plugin = plugin_class()
                    self._plugins[plugin.name.lower()] = plugin
                    self._log.info(f"Loaded plugin: {plugin.name}")
                    # Register in state manager
                    from automation_platform.core.state_manager import state
                    state.register_plugin(plugin.name, plugin)
            except Exception as e:
                self._log.error(f"Failed to load plugin from '{plugin_dir.name}': {e}")

        self._log.info(f"Total plugins loaded: {len(self._plugins)}")
        return self._plugins

    def get(self, name: str) -> Optional[BasePlugin]:
        return self._plugins.get(name.lower())

    def detect_current(self) -> Optional[BasePlugin]:
        """Auto-detect which plugin matches the focused window."""
        from automation_platform.automation.window_manager import window_manager
        plugin_name = window_manager.detect_current_app_plugin()
        return self._plugins.get(plugin_name)

    def list_plugins(self) -> list[str]:
        return list(self._plugins.keys())


# Singleton loader
plugin_loader = PluginLoader()
