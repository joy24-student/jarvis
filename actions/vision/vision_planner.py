# actions/vision/vision_planner.py
from __future__ import annotations
import time
from typing import Optional

from actions.vision.contracts import ActionRequest, ActionResult, DetectionResult
from actions.vision.memory.task_context import task_context, TaskState
from actions.vision.infrastructure.execution_journal import execution_journal

class VisionPlanner:
    """
    Decoupled Vision Planner.
    Decides STRATEGY (which detector to call, whether to click, wait, retry, or recover),
    leaving orchestration to VisionManager and execution to ActionEngine.
    """

    def plan_visual_action(self, target_description: str, action_type: str = "click", profile: str = "fast") -> tuple[str, ActionRequest]:
        """
        Determines the optimal strategy and creates an ActionRequest.
        Returns (strategy, ActionRequest).
        """
        task_context.goal = f"{action_type}:{target_description}"
        task_context.transition_to(TaskState.LOCATING, f"Planning strategy for '{target_description}'")
        execution_journal.record_decision(task_context.goal, "planner", "STRATEGY_SET", f"Target: {target_description}")

        req = ActionRequest(
            action=action_type,
            target=target_description,
            profile=profile,
            verify=True
        )

        # Determine detection strategy
        target_lower = target_description.lower()
        if target_lower.endswith(".png") or "template" in target_lower:
            strategy = "template"
        elif any(k in target_lower for k in ("button", "icon", "logo")):
            strategy = "icon_auto"
        else:
            strategy = "text_auto"

        return strategy, req

vision_planner = VisionPlanner()
