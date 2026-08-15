import datetime
import json
import os
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"

HISTORY_FILE = CONFIG_DIR / "workflow_history.json"

class ExecutionLogger:
    """Logs workflow execution history, node run statuses, and execution metadata."""

    @classmethod
    def log_run(
        cls,
        workflow_id: str,
        workflow_name: str,
        success: bool,
        duration: float,
        executed_nodes: List[str],
        final_vars: Dict[str, Any],
        error: str = ""
    ) -> Dict[str, Any]:
        entry = {
            "id": f"run_{int(datetime.datetime.now().timestamp())}",
            "workflow_id": workflow_id,
            "workflow_name": workflow_name,
            "timestamp": datetime.datetime.now().isoformat(),
            "success": success,
            "duration": round(duration, 2),
            "executed_nodes_count": len(executed_nodes),
            "executed_nodes": executed_nodes,
            "final_vars": {k: str(v)[:100] for k, v in final_vars.items()},
            "error": error
        }

        history = cls.get_history()
        history.insert(0, entry) # latest runs first
        history = history[:100]  # keep last 100 runs

        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding="utf-8")
        except Exception:
            pass

        return entry

    @classmethod
    def get_history(cls) -> List[Dict[str, Any]]:
        try:
            if HISTORY_FILE.exists():
                return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
        return []

    @classmethod
    def clear_history(cls):
        try:
            if HISTORY_FILE.exists():
                HISTORY_FILE.write_text("[]", encoding="utf-8")
        except Exception:
            pass
