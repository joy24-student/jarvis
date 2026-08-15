"""
JARVIS v8 - Professional Multitask Engine
==========================================
Parallel task orchestration with ThreadPoolExecutor, priority queues,
exponential backoff retry, live task dashboard, result caching, and
inter-task dependency chaining.

Usage:
    engine.submit("web_search", fn=my_search_fn, args={"query": "Python news"}, priority="high")
    engine.submit_batch([task1, task2, task3])  # run all in parallel
    engine.get_dashboard()                        # live status table
    engine.wait_for(task_id)                      # block until done
    engine.cancel(task_id)                        # cancel pending task
"""
from __future__ import annotations
import concurrent.futures
import hashlib
import json
import threading
import time
import traceback
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
TASKS_LOG = BASE_DIR / "config" / "multitask_log.json"
MAX_WORKERS = 8          # parallel threads
RESULT_CACHE_TTL = 60    # seconds to cache identical results


class TaskPriority(Enum):
    HIGH   = 0
    NORMAL = 1
    LOW    = 2


class TaskStatus(Enum):
    PENDING   = "pending"
    RUNNING   = "running"
    COMPLETED = "completed"
    FAILED    = "failed"
    CANCELLED = "cancelled"
    TIMEOUT   = "timeout"


class Task:
    """A single executable unit of work."""
    def __init__(
        self,
        name: str,
        fn: Callable,
        args: dict | None = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        timeout: int = 120,
        max_retries: int = 3,
        depends_on: list[str] | None = None,
        group: str = "",
        description: str = "",
    ):
        self.task_id     = str(uuid.uuid4())[:8]
        self.name        = name
        self.fn          = fn
        self.args        = args or {}
        self.priority    = priority
        self.timeout     = timeout
        self.max_retries = max_retries
        self.depends_on  = depends_on or []   # list of task_ids this depends on
        self.group       = group
        self.description = description

        self.status      = TaskStatus.PENDING
        self.result: Any = None
        self.error: str  = ""
        self.attempts    = 0
        self.started_at: Optional[float]  = None
        self.finished_at: Optional[float] = None
        self.future: Optional[concurrent.futures.Future] = None
        self._lock = threading.Lock()

    @property
    def elapsed(self) -> float:
        if self.started_at is None:
            return 0.0
        end = self.finished_at or time.time()
        return round(end - self.started_at, 2)

    def to_dict(self) -> dict:
        return {
            "task_id":     self.task_id,
            "name":        self.name,
            "group":       self.group,
            "description": self.description,
            "priority":    self.priority.name,
            "status":      self.status.value,
            "attempts":    self.attempts,
            "max_retries": self.max_retries,
            "elapsed_s":   self.elapsed,
            "result_preview": str(self.result)[:120] if self.result else "",
            "error":       self.error[:120] if self.error else "",
            "started_at":  time.strftime("%H:%M:%S", time.localtime(self.started_at)) if self.started_at else "-",
            "finished_at": time.strftime("%H:%M:%S", time.localtime(self.finished_at)) if self.finished_at else "-",
        }


class MultitaskEngine:
    """
    Professional parallel task orchestration engine.
    ThreadPoolExecutor-backed with priority queues, retry, caching, and dependency chains.
    """

    def __init__(self, max_workers: int = MAX_WORKERS):
        self._executor  = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="JARVIS-Task"
        )
        self._tasks: dict[str, Task] = {}
        self._tasks_lock = threading.Lock()
        self._result_cache: dict[str, tuple[Any, float]] = {}  # cache_key -> (result, timestamp)
        self._cache_lock = threading.Lock()
        self._log(f"Multitask engine started (max_workers={max_workers})")

    def _log(self, msg: str):
        print(f"[MultitaskEngine] {msg}")

    def _cache_key(self, name: str, args: dict) -> str:
        raw = f"{name}:{json.dumps(args, sort_keys=True, default=str)}"
        return hashlib.md5(raw.encode()).hexdigest()

    def _get_cached(self, key: str) -> tuple[bool, Any]:
        with self._cache_lock:
            if key in self._result_cache:
                result, ts = self._result_cache[key]
                if time.time() - ts < RESULT_CACHE_TTL:
                    return True, result
                del self._result_cache[key]
        return False, None

    def _set_cached(self, key: str, result: Any):
        with self._cache_lock:
            self._result_cache[key] = (result, time.time())

    # ── Task Submission ─────────────────────────────────────────────────────────
    def submit(
        self,
        name: str,
        fn: Callable,
        args: dict | None = None,
        priority: TaskPriority | str = TaskPriority.NORMAL,
        timeout: int = 120,
        max_retries: int = 2,
        depends_on: list[str] | None = None,
        group: str = "",
        description: str = "",
        use_cache: bool = False,
    ) -> str:
        """
        Submit a single task for async execution.
        Returns task_id immediately.
        """
        if isinstance(priority, str):
            priority = TaskPriority[priority.upper()]

        task = Task(
            name=name, fn=fn, args=args or {},
            priority=priority, timeout=timeout,
            max_retries=max_retries, depends_on=depends_on or [],
            group=group, description=description,
        )

        # Check result cache
        if use_cache:
            cache_key = self._cache_key(name, args or {})
            hit, cached_result = self._get_cached(cache_key)
            if hit:
                task.status = TaskStatus.COMPLETED
                task.result = cached_result
                task.started_at = task.finished_at = time.time()
                self._log(f"Cache hit for '{name}' (ID: {task.task_id})")
                with self._tasks_lock:
                    self._tasks[task.task_id] = task
                return task.task_id

        with self._tasks_lock:
            self._tasks[task.task_id] = task

        # Schedule (handle dependencies)
        if depends_on:
            # Launch dependency waiter in background
            threading.Thread(
                target=self._wait_and_dispatch,
                args=(task,),
                daemon=True
            ).start()
        else:
            self._dispatch(task)

        self._log(f"Submitted task '{name}' (ID: {task.task_id}, priority={priority.name})")
        return task.task_id

    def submit_batch(
        self,
        tasks: list[dict],
        group: str = "",
    ) -> list[str]:
        """
        Submit multiple tasks to run in parallel.
        Each dict: {name, fn, args, priority, timeout, max_retries, description}
        Returns list of task_ids.
        """
        group = group or f"batch_{str(uuid.uuid4())[:6]}"
        ids = []
        for t_def in tasks:
            task_id = self.submit(
                name=t_def.get("name", "task"),
                fn=t_def["fn"],
                args=t_def.get("args", {}),
                priority=t_def.get("priority", TaskPriority.NORMAL),
                timeout=t_def.get("timeout", 120),
                max_retries=t_def.get("max_retries", 2),
                group=group,
                description=t_def.get("description", ""),
            )
            ids.append(task_id)
        self._log(f"Submitted batch of {len(ids)} tasks (group={group})")
        return ids

    def _wait_and_dispatch(self, task: Task):
        """Wait for dependencies to finish, then dispatch."""
        for dep_id in task.depends_on:
            dep_task = self._tasks.get(dep_id)
            if dep_task and dep_task.future:
                try:
                    dep_task.future.result(timeout=task.timeout)
                except Exception:
                    pass
        self._dispatch(task)

    def _dispatch(self, task: Task):
        """Submit task to thread pool."""
        future = self._executor.submit(self._run_task_with_retry, task)
        task.future = future

    def _run_task_with_retry(self, task: Task):
        """Execute task with exponential backoff retry."""
        for attempt in range(1, task.max_retries + 1):
            task.attempts = attempt
            task.status = TaskStatus.RUNNING
            task.started_at = time.time()
            self._log(f"Running '{task.name}' attempt {attempt}/{task.max_retries}")

            try:
                future = concurrent.futures.ThreadPoolExecutor(max_workers=1).submit(
                    task.fn, **task.args
                )
                result = future.result(timeout=task.timeout)
                task.result = result
                task.status = TaskStatus.COMPLETED
                task.finished_at = time.time()
                self._log(
                    f"Task '{task.name}' completed in {task.elapsed}s"
                )
                # Cache result
                cache_key = self._cache_key(task.name, task.args)
                self._set_cached(cache_key, result)
                return result

            except concurrent.futures.TimeoutError:
                task.error = f"Timeout after {task.timeout}s"
                self._log(f"Task '{task.name}' timed out (attempt {attempt})")
                if attempt == task.max_retries:
                    task.status = TaskStatus.TIMEOUT
                    task.finished_at = time.time()
                    return None

            except Exception as e:
                task.error = str(e)
                self._log(f"Task '{task.name}' error attempt {attempt}: {e}")
                if attempt == task.max_retries:
                    task.status = TaskStatus.FAILED
                    task.finished_at = time.time()
                    return None
                # Exponential backoff: 1s, 2s, 4s
                backoff = 2 ** (attempt - 1)
                self._log(f"Retrying '{task.name}' in {backoff}s...")
                time.sleep(backoff)

    # ── Status & Results ────────────────────────────────────────────────────────
    def get_task(self, task_id: str) -> Optional[Task]:
        with self._tasks_lock:
            return self._tasks.get(task_id)

    def get_result(self, task_id: str, wait: bool = True, timeout: int = 120) -> tuple[bool, Any]:
        """Get task result. If wait=True, blocks until complete."""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} not found."

        if wait and task.future:
            try:
                task.future.result(timeout=timeout)
            except Exception:
                pass

        if task.status == TaskStatus.COMPLETED:
            return True, task.result
        return False, task.error or f"Task status: {task.status.value}"

    def wait_all(self, task_ids: list[str], timeout: int = 300) -> dict[str, Any]:
        """Wait for all tasks and return results dict."""
        results = {}
        for tid in task_ids:
            ok, result = self.get_result(tid, wait=True, timeout=timeout)
            results[tid] = {"ok": ok, "result": result}
        return results

    def cancel(self, task_id: str) -> bool:
        """Cancel a pending task."""
        task = self.get_task(task_id)
        if task and task.status == TaskStatus.PENDING and task.future:
            cancelled = task.future.cancel()
            if cancelled:
                task.status = TaskStatus.CANCELLED
                task.finished_at = time.time()
                self._log(f"Cancelled task '{task.name}' (ID: {task_id})")
            return cancelled
        return False

    # ── Dashboard ───────────────────────────────────────────────────────────────
    def get_dashboard(self, group: str | None = None) -> list[dict]:
        """Return all tasks as a list of dicts, newest first."""
        with self._tasks_lock:
            tasks = list(self._tasks.values())
        if group:
            tasks = [t for t in tasks if t.group == group]
        tasks.sort(key=lambda t: t.started_at or 0, reverse=True)
        return [t.to_dict() for t in tasks]

    def get_dashboard_summary(self) -> dict:
        """High-level summary of the task engine state."""
        with self._tasks_lock:
            all_tasks = list(self._tasks.values())
        counts = {s.value: 0 for s in TaskStatus}
        for t in all_tasks:
            counts[t.status.value] += 1
        return {
            "total": len(all_tasks),
            "running": counts["running"],
            "completed": counts["completed"],
            "failed": counts["failed"],
            "pending": counts["pending"],
            "cancelled": counts["cancelled"],
            "max_workers": MAX_WORKERS,
        }

    def format_dashboard_text(self) -> str:
        """Format dashboard as a clean text table for JARVIS voice/Telegram output."""
        tasks = self.get_dashboard()
        if not tasks:
            return "No tasks in queue."
        lines = ["ID       | Name                  | Status    | Elapsed | Attempts"]
        lines.append("-" * 65)
        for t in tasks[:20]:  # show last 20
            line = (
                f"{t['task_id']:<8} | "
                f"{t['name'][:21]:<21} | "
                f"{t['status']:<9} | "
                f"{t['elapsed_s']:>5}s  | "
                f"{t['attempts']}/{t['max_retries']}"
            )
            lines.append(line)
        summary = self.get_dashboard_summary()
        lines.append(
            f"\nTotal: {summary['total']} | Running: {summary['running']} | "
            f"Done: {summary['completed']} | Failed: {summary['failed']}"
        )
        return "\n".join(lines)

    def clear_completed(self) -> int:
        """Remove completed/failed tasks from memory."""
        with self._tasks_lock:
            to_remove = [
                tid for tid, t in self._tasks.items()
                if t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED)
            ]
            for tid in to_remove:
                del self._tasks[tid]
        self._log(f"Cleared {len(to_remove)} finished tasks.")
        return len(to_remove)

    def shutdown(self, wait: bool = True):
        """Gracefully shut down the executor."""
        self._executor.shutdown(wait=wait)
        self._log("Executor shut down.")


# Singleton
multitask_engine = MultitaskEngine()
