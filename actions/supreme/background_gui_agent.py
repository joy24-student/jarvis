"""
JARVIS v11 - Background GUI Execution Agent & Overlay
======================================================
Runs long-running GUI tasks (batch exports, renders, CAD batch processing)
in the background while non-intrusively managing window states and pushing alerts.
Includes hotkey-activated full-screen assistant helper.
"""
from __future__ import annotations
import json
import time
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, List

from automation_platform.core.logger import log
from automation_platform.core.event_bus import bus
from automation_platform.core.orchestrator import orchestrator
from actions.telegram_bot import telegram_bot

BASE_DIR = Path(__file__).resolve().parent.parent.parent
TASKS_DIR = BASE_DIR / "config" / "background_gui_tasks.json"


@dataclass
class BackgroundGUITask:
    task_id: str
    name: str
    app: str
    workflow_id: str = ""
    status: str = "pending"     # pending | running | completed | failed
    progress_pct: int = 0
    message: str = ""
    started_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    notify_telegram: bool = True

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "name": self.name,
            "app": self.app,
            "workflow_id": self.workflow_id,
            "status": self.status,
            "progress_pct": self.progress_pct,
            "message": self.message,
            "started_at": time.strftime("%H:%M:%S", time.localtime(self.started_at)),
            "finished_at": time.strftime("%H:%M:%S", time.localtime(self.finished_at)) if self.finished_at else "-",
        }


class BackgroundGUIAgent:
    """
    Background Long-Task GUI Automation Agent.
    Manages background batch runs, monitors render states, and pushes notifications.
    """

    def __init__(self):
        self._log = log.get("bg_gui_agent")
        self._tasks: dict[str, BackgroundGUITask] = {}
        self._lock = threading.Lock()
        self._load_tasks()

    def _load_tasks(self):
        if TASKS_DIR.exists():
            try:
                data = json.loads(TASKS_DIR.read_text(encoding="utf-8"))
                for tid, info in data.items():
                    if info.get("status") == "running":
                        info["status"] = "interrupted"
                    self._tasks[tid] = BackgroundGUITask(
                        task_id=tid,
                        name=info.get("name", "task"),
                        app=info.get("app", ""),
                        status=info.get("status", "pending"),
                        message=info.get("message", "")
                    )
            except Exception:
                pass

    def _save_tasks(self):
        try:
            TASKS_DIR.parent.mkdir(parents=True, exist_ok=True)
            with self._lock:
                data = {tid: t.to_dict() for tid, t in self._tasks.items()}
            TASKS_DIR.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    # ── Task Submission ─────────────────────────────────────────────────────────
    def submit_background_task(
        self,
        name: str,
        app: str,
        workflow_id: str = "",
        action: str = "",
        params: dict | None = None,
        notify_telegram: bool = True
    ) -> str:
        """
        Submit a long-running GUI task to execute in the background thread.
        """
        task_id = str(uuid.uuid4())[:8]
        task = BackgroundGUITask(
            task_id=task_id,
            name=name,
            app=app,
            workflow_id=workflow_id,
            notify_telegram=notify_telegram
        )

        with self._lock:
            self._tasks[task_id] = task

        def _worker():
            task.status = "running"
            self._log.info(f"Background GUI Agent started task '{name}' (ID: {task_id}) in app '{app}'")
            bus.publish("bg_task.started", {"task_id": task_id, "name": name, "app": app})

            try:
                if workflow_id:
                    from automation_platform.core.workflow_engine import workflow_engine
                    res = workflow_engine.execute_workflow(workflow_id)
                    task.status = "completed" if res.success else "failed"
                    task.message = f"Workflow completed ({res.completed_steps}/{res.total_steps} steps)"
                elif action:
                    res = orchestrator.run_action(action, app_name=app, parameters=params)
                    task.status = "completed" if res.success else "failed"
                    task.message = res.message
                else:
                    task.status = "completed"
                    task.message = "Background GUI task completed."

            except Exception as e:
                task.status = "failed"
                task.message = f"Execution error: {e}"
                self._log.error(f"Background task {task_id} failed: {e}")

            task.finished_at = time.time()
            self._save_tasks()

            # Push Telegram notification
            if notify_telegram and telegram_bot.is_connected():
                try:
                    telegram_bot.send_message_sync(
                        f"📢 *JARVIS Background Task Alert*\n\n"
                        f"Task: *{name}*\n"
                        f"App: *{app}*\n"
                        f"Status: *{task.status.upper()}*\n"
                        f"Result: {task.message}"
                    )
                except Exception:
                    pass

            bus.publish("bg_task.finished", {"task_id": task_id, "status": task.status})

        t = threading.Thread(target=_worker, daemon=True, name=f"BGGUI-{task_id}")
        t.start()

        self._save_tasks()
        return task_id

    # ── Full-Screen Vision Helper ───────────────────────────────────────────────
    def capture_fullscreen_assistant(self, question: str = "") -> dict:
        """
        Capture full screen and run Gemini Vision analysis to help user with active GUI.
        """
        from actions.supreme.screen_vision_ocr import screen_vision_ocr
        self._log.info(f"Full-Screen Vision Helper activated for question: '{question}'")

        ok, result = screen_vision_ocr.describe_screen()
        if question and ok:
            ok2, q_result = screen_vision_ocr.analyze_screen(question)
            result = f"Screen Overview:\n{result}\n\nAnswer to '{question}':\n{q_result}"

        return {
            "success": ok,
            "analysis": result,
            "timestamp": time.strftime("%H:%M:%S")
        }

    def list_tasks(self) -> List[dict]:
        with self._lock:
            tasks = sorted(self._tasks.values(), key=lambda t: t.started_at, reverse=True)
        return [t.to_dict() for t in tasks]


# Singleton
background_gui_agent = BackgroundGUIAgent()
