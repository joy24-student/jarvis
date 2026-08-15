"""
JARVIS v10 - Self-Learning & Adaptive Method Selector
======================================================
Tracks success/failure rates per app & method (API, UIA, Keyboard, Vision).
Dynamically adjusts method priorities based on empirical execution history.
"""
from __future__ import annotations
import json
import time
from pathlib import Path

from automation_platform.core.logger import log
from automation_platform.plugins.base_plugin import ExecutionMethod

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MEMORY_FILE = BASE_DIR / "config" / "self_learning_memory.json"
MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)


class SelfLearningEngine:
    """
    Self-Learning & Performance Memory Engine.
    Reinforces successful methods and demotes failing methods automatically.
    """

    def __init__(self):
        self._log = log.get("self_learning")
        self._memory: dict[str, dict] = self._load_memory()

    def _load_memory(self) -> dict:
        if MEMORY_FILE.exists():
            try:
                return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_memory(self):
        try:
            MEMORY_FILE.write_text(json.dumps(self._memory, indent=2), encoding="utf-8")
        except Exception as e:
            self._log.error(f"Failed to save learning memory: {e}")

    def record_execution(self, app_name: str, action: str, method: ExecutionMethod, success: bool, elapsed: float):
        """Record the outcome of an action execution to update performance stats."""
        app_key = app_name.lower().strip() or "generic"
        act_key = action.lower().strip()
        method_key = method.value

        if app_key not in self._memory:
            self._memory[app_key] = {}
        if act_key not in self._memory[app_key]:
            self._memory[app_key][act_key] = {}
        if method_key not in self._memory[app_key][act_key]:
            self._memory[app_key][act_key][method_key] = {
                "attempts": 0,
                "successes": 0,
                "failures": 0,
                "avg_elapsed": 0.0,
                "last_used": 0.0
            }

        stats = self._memory[app_key][act_key][method_key]
        stats["attempts"] += 1
        if success:
            stats["successes"] += 1
        else:
            stats["failures"] += 1

        # Moving average for elapsed time
        prev_avg = stats["avg_elapsed"]
        n = stats["attempts"]
        stats["avg_elapsed"] = round(((prev_avg * (n - 1)) + elapsed) / n, 3)
        stats["last_used"] = time.time()

        self._save_memory()
        self._log.debug(f"Recorded learning for [{app_key}:{act_key}] via {method_key}: success={success}")

    def get_optimal_method_order(self, app_name: str, action: str, default_order: list[ExecutionMethod]) -> list[ExecutionMethod]:
        """
        Return the dynamically optimized method order based on historical success rates.
        If a method has high failure rate (>70%), it gets demoted.
        If a method has high success rate (>90%), it gets promoted.
        """
        app_key = app_name.lower().strip() or "generic"
        act_key = action.lower().strip()

        if app_key not in self._memory or act_key not in self._memory[app_key]:
            return default_order

        act_memory = self._memory[app_key][act_key]

        def _score(m: ExecutionMethod) -> float:
            stats = act_memory.get(m.value)
            if not stats or stats["attempts"] == 0:
                # Default baseline priority index
                return 0.5 - (default_order.index(m) * 0.1)

            rate = stats["successes"] / stats["attempts"]
            # Penalize very slow methods slightly
            time_penalty = min(stats["avg_elapsed"] / 10.0, 0.2)
            return rate - time_penalty

        sorted_methods = sorted(default_order, key=_score, reverse=True)
        return sorted_methods

    def get_stats_summary(self) -> dict:
        total_records = 0
        for app, actions in self._memory.items():
            total_records += len(actions)
        return {
            "apps_tracked": len(self._memory),
            "actions_tracked": total_records,
            "memory_file": str(MEMORY_FILE)
        }


# Singleton
self_learning = SelfLearningEngine()
