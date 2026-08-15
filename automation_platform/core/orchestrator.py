"""
JARVIS v10 - Core Orchestrator & Action Dispatcher
==================================================
The master controller that receives natural language requests, connects to plugins,
executes tasks across API/UIA/Keyboard/Vision layers, and manages safety & recovery.
"""
from __future__ import annotations
import time
import uuid
from typing import Any, Optional

from automation_platform.core.logger import log
from automation_platform.core.state_manager import state
from automation_platform.core.event_bus import bus
from automation_platform.plugins.base_plugin import plugin_loader, ActionResult, ExecutionMethod
from automation_platform.automation.window_manager import window_manager


class Orchestrator:
    """
    Universal Desktop Automation Orchestrator.
    Routes user intent → detects focused/target app → selects plugin → executes action.
    """

    def __init__(self):
        self._log = log.get("orchestrator")
        self._initialized = False

    def initialize(self):
        if self._initialized:
            return
        self._log.info("Initializing JARVIS v10 Automation Orchestrator...")
        # Discover and load all plugins
        loaded = plugin_loader.load_all()
        for p_name, plugin in loaded.items():
            try:
                plugin.initialize()
            except Exception as e:
                self._log.warning(f"Plugin '{p_name}' initialization warning: {e}")
        self._initialized = True
        self._log.info(f"Orchestrator online with {len(loaded)} plugins.")

    def run_action(
        self,
        action: str,
        app_name: str = "",
        parameters: dict | None = None,
    ) -> ActionResult:
        """
        Execute a desktop automation action.
        If app_name is provided, routes to that app's plugin.
        Otherwise, auto-detects the currently active focused application.
        """
        if not self._initialized:
            self.initialize()

        params = parameters or {}
        task_id = str(uuid.uuid4())[:8]
        t0 = time.time()

        # Find target plugin
        plugin = None
        if app_name:
            plugin = plugin_loader.get(app_name)
        if not plugin:
            plugin = plugin_loader.detect_current()

        if not plugin:
            self._log.warning(f"No specific plugin found for app='{app_name}'. Falling back to generic Window/UIA automation.")
            # Execute generic UIA / keyboard action
            return self._run_generic(action, params, task_id, t0)

        # Update state manager
        state.begin_task(task_id, goal=f"{action} in {plugin.name}", app=plugin.name, plugin=plugin.name)

        # Activate target app window if needed
        win = window_manager.find_window(plugin.name)
        if win:
            window_manager.activate(win.hwnd)

        # Execute action via plugin
        self._log.info(f"Dispatching '{action}' to plugin '{plugin.name}' (Task ID: {task_id})")
        res = plugin.execute(action, params)

        if res.success:
            state.complete_task(res.message)
            self._log.info(f"Task {task_id} succeeded in {res.elapsed}s via {res.method.value}: {res.message}")
        else:
            state.fail_task(res.message)
            self._log.error(f"Task {task_id} failed: {res.message}")

        return res

    def _run_generic(self, action: str, params: dict, task_id: str, t0: float) -> ActionResult:
        """Generic fallback automation when no dedicated app plugin exists."""
        state.begin_task(task_id, goal=action, app="Generic")
        from automation_platform.automation.ui_automation import uia_engine
        from automation_platform.automation.keyboard import keyboard_engine

        # Try UIA click
        ok = uia_engine.click(title=action)
        if ok:
            state.complete_task(f"Clicked '{action}' via UIA")
            return ActionResult(True, f"Clicked '{action}'", ExecutionMethod.UIA, elapsed=time.time()-t0)

        # Try vision find and click
        from automation_platform.vision.locator import vision_locator
        ok, msg = vision_locator.find_and_click(action)
        if ok:
            state.complete_task(msg)
            return ActionResult(True, msg, ExecutionMethod.VISION, elapsed=time.time()-t0)

        state.fail_task(f"Generic action '{action}' failed")
        return ActionResult(False, f"Could not perform '{action}'", ExecutionMethod.VISION, elapsed=time.time()-t0)

    def profile_app(self, app_name: str) -> dict:
        """Scan and profile any open application's UI."""
        if not self._initialized:
            self.initialize()
        plugin = plugin_loader.get(app_name) or plugin_loader.detect_current()
        if plugin:
            return plugin.profile()
        return {"error": f"No plugin available for '{app_name}' to profile."}


# Singleton
orchestrator = Orchestrator()
