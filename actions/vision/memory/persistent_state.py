# actions/vision/memory/persistent_state.py
from __future__ import annotations
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
PERSISTENT_STATE_PATH = BASE_DIR / "config" / "vision" / "memory" / "persistent_state.json"

class PersistentState:
    def __init__(self):
        PERSISTENT_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._data = self._load()

    def _load(self) -> dict:
        if PERSISTENT_STATE_PATH.exists():
            try:
                return json.loads(PERSISTENT_STATE_PATH.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "logged_in_apps": {},
            "preferred_browsers": {},
            "user_preferences": {},
            "last_projects": {}
        }

    def save(self):
        try:
            PERSISTENT_STATE_PATH.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[PersistentState] Save error: {e}")

    def set_fact(self, category: str, key: str, value: any):
        if category not in self._data:
            self._data[category] = {}
        self._data[category][key] = {
            "value": value,
            "timestamp": time.time()
        }
        self.save()

    def get_fact(self, category: str, key: str, default: any = None) -> any:
        cat = self._data.get(category, {})
        entry = cat.get(key)
        if isinstance(entry, dict) and "value" in entry:
            return entry["value"]
        return default

persistent_state = PersistentState()
