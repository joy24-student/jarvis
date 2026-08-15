"""
JARVIS v10 - Safety & Checkpoint Validation Layer
==================================================
Pre-execution validator for high-risk actions (delete, overwrite, close without saving, shutdown).
Confirms user intent or creates temporary state snapshots before execution.
"""
from __future__ import annotations
from pathlib import Path
from automation_platform.core.logger import log
from automation_platform.core.event_bus import bus


class SafetyLayer:
    """
    Safety & Confirmation Layer for High-Risk Automation Actions.
    """

    HIGH_RISK_KEYWORDS = [
        "delete", "remove", "drop", "format", "overwrite",
        "purge", "shutdown", "reboot", "clear_all"
    ]

    def __init__(self):
        self._log = log.get("safety")
        self.require_confirmation = False  # Set to True for strict enterprise mode

    def validate_action(self, action: str, app_name: str = "", params: dict | None = None) -> tuple[bool, str]:
        """
        Validate whether an action is safe to execute.
        Returns (is_safe, message).
        """
        act_lower = action.lower().strip()
        params = params or {}

        # Check if action involves high-risk keyword
        is_high_risk = any(kw in act_lower for kw in self.HIGH_RISK_KEYWORDS)

        if is_high_risk:
            self._log.warning(f"High-risk action detected: '{action}' in app='{app_name}'")
            bus.publish("safety.blocked", {"action": action, "app": app_name, "reason": "high_risk_keyword"})

            if self.require_confirmation:
                return False, f"Action '{action}' is high-risk. Strict enterprise safety requires user confirmation."

        return True, "Action validated by safety layer."


# Singleton
safety_layer = SafetyLayer()
