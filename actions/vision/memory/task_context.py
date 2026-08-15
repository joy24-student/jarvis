# actions/vision/memory/task_context.py
from __future__ import annotations
import time
from enum import Enum
from dataclasses import dataclass, field

class TaskState(Enum):
    IDLE = "idle"
    LOCATING = "locating"
    FOUND = "found"
    ACTING = "acting"
    VERIFYING = "verifying"
    RECOVERING = "recovering"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass
class TaskContext:
    goal: str = ""
    current_step: int = 0
    total_steps: int = 1
    attempts: int = 0
    max_attempts: int = 3
    timeout_seconds: float = 30.0
    expected_state: str = ""
    state: TaskState = TaskState.IDLE
    created_at: float = field(default_factory=time.time)

    def transition_to(self, new_state: TaskState, reason: str = ""):
        print(f"[TaskContext] 🔄 State Transition: {self.state.value.upper()} -> {new_state.value.upper()} ({reason})")
        self.state = new_state

    def to_dict(self) -> dict:
        return {
            "goal": self.goal,
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "timeout_seconds": self.timeout_seconds,
            "expected_state": self.expected_state,
            "state": self.state.value
        }

task_context = TaskContext()
