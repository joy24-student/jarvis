# actions/vision/infrastructure/execution_journal.py
from __future__ import annotations
import time
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
JOURNAL_LOG = BASE_DIR / "config" / "vision" / "history" / "execution_journal.json"

class ExecutionJournal:
    def __init__(self):
        JOURNAL_LOG.parent.mkdir(parents=True, exist_ok=True)
        self._entries = []

    def record_decision(self, goal: str, attempted_method: str, result: str, details: str = "", recovery_step: str = ""):
        entry = {
            "timestamp": time.time(),
            "time_str": time.strftime("%Y-%m-%d %H:%M:%S"),
            "goal": goal,
            "attempted_method": attempted_method,
            "result": result,
            "details": details,
            "recovery_step": recovery_step
        }
        self._entries.append(entry)
        print(f"[ExecutionJournal] 📜 {entry['time_str']} | Goal: '{goal}' -> Method: {attempted_method} | Result: {result}")
        self._flush()

    def _flush(self):
        try:
            with open(JOURNAL_LOG, "w", encoding="utf-8") as f:
                json.dump(self._entries[-200:], f, indent=2)
        except Exception:
            pass

    def get_recent_decisions(self, count: int = 10) -> list[dict]:
        return self._entries[-count:]

execution_journal = ExecutionJournal()
