from datetime import datetime
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent.parent.parent
LOG_FILE = BASE_DIR / "config" / "macro_execution.log"

class ExecutionLogger:
    def log_execution(self, macro_name: str, step_index: int, step_type: str, status: str, details: str = ""):
        entry = {
            "timestamp": datetime.now().isoformat(),
            "macro_name": macro_name,
            "step_index": step_index,
            "step_type": step_type,
            "status": status,
            "details": details
        }
        
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception:
            pass

execution_logger = ExecutionLogger()
