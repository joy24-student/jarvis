# actions/supreme/workflow_database.py
import sqlite3
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "config" / "workflow_pipelines.sqlite"

class WorkflowDatabase:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(str(self.db_path), check_same_thread=False)

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Workflow Pipelines Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pipelines (
                    pipeline_id TEXT PRIMARY KEY,
                    raw_command TEXT NOT NULL,
                    status TEXT NOT NULL,
                    total_steps INTEGER NOT NULL,
                    current_step_index INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Individual Workflow Steps Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pipeline_steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pipeline_id TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    action_type TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_text TEXT DEFAULT '',
                    execute_at REAL DEFAULT 0,
                    completed_at REAL DEFAULT 0,
                    FOREIGN KEY (pipeline_id) REFERENCES pipelines(pipeline_id)
                )
            """)

            conn.commit()

    def save_pipeline(self, pipeline_id: str, raw_command: str, steps: list[dict]):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO pipelines (pipeline_id, raw_command, status, total_steps, current_step_index)
                VALUES (?, ?, 'RUNNING', ?, 0)
            """, (pipeline_id, raw_command, len(steps)))

            for idx, s in enumerate(steps):
                cursor.execute("""
                    INSERT INTO pipeline_steps (pipeline_id, step_index, action_type, params_json, status, execute_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (pipeline_id, idx, s["action"], json.dumps(s.get("params", {})), "PENDING", s.get("execute_at", 0)))
            conn.commit()

    def update_step_status(self, pipeline_id: str, step_index: int, status: str, result_text: str = ""):
        now = time.time()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE pipeline_steps
                SET status=?, result_text=?, completed_at=?
                WHERE pipeline_id=? AND step_index=?
            """, (status, result_text, now, pipeline_id, step_index))

            cursor.execute("""
                UPDATE pipelines
                SET current_step_index=?, updated_at=CURRENT_TIMESTAMP
                WHERE pipeline_id=?
            """, (step_index + 1, pipeline_id))

            conn.commit()

    def mark_pipeline_complete(self, pipeline_id: str, status: str = "COMPLETED"):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE pipelines SET status=?, updated_at=CURRENT_TIMESTAMP WHERE pipeline_id=?", (status, pipeline_id))
            conn.commit()

    def get_pending_timer_steps(self) -> list[dict]:
        now = time.time()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT ps.pipeline_id, ps.step_index, ps.action_type, ps.params_json, p.raw_command
                FROM pipeline_steps ps
                JOIN pipelines p ON ps.pipeline_id = p.pipeline_id
                WHERE ps.status = 'WAITING_TIMER' AND ps.execute_at <= ?
            """, (now,))
            rows = cursor.fetchall()
            return [
                {
                    "pipeline_id": r[0],
                    "step_index": r[1],
                    "action": r[2],
                    "params": json.loads(r[3]),
                    "raw_command": r[4]
                }
                for r in rows
            ]

workflow_db = WorkflowDatabase()
