import json
import re
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MACRO_STORAGE_FILE = BASE_DIR / "config" / "macros.json"

class MacroStorage:
    def __init__(self):
        self._ensure_storage()

    def _ensure_storage(self):
        if not MACRO_STORAGE_FILE.exists():
            MACRO_STORAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
            MACRO_STORAGE_FILE.write_text(json.dumps({"version": 3, "macros": {}}, indent=2), encoding="utf-8")

    def save_macro(self, macro_name: str, macro_data: dict) -> dict:
        storage = self.load_all()
        
        # Add metadata & versioning
        macro_data["version"] = macro_data.get("version", 3)
        macro_data["updated"] = datetime.now().isoformat()
        if "created" not in macro_data:
            macro_data["created"] = datetime.now().isoformat()

        # Secret Masking & Sanitization
        sanitized_data = self.sanitize_macro(macro_data)

        storage["macros"][macro_name] = sanitized_data
        MACRO_STORAGE_FILE.write_text(json.dumps(storage, indent=2), encoding="utf-8")
        print(f"[Macro Storage] Saved macro '{macro_name}' (v{macro_data['version']})")
        return sanitized_data

    def get_macro(self, macro_name: str) -> dict | None:
        storage = self.load_all()
        return storage["macros"].get(macro_name)

    def load_all(self) -> dict:
        self._ensure_storage()
        try:
            return json.loads(MACRO_STORAGE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {"version": 3, "macros": {}}

    def sanitize_macro(self, macro_data: dict) -> dict:
        """Sanitizes potential passwords or sensitive keys in steps."""
        data_str = json.dumps(macro_data)
        # Mask password fields
        data_str = re.sub(r'("password"\s*:\s*")[^"]+(")', r'\1***MASKED***\2', data_str, flags=re.IGNORECASE)
        return json.loads(data_str)

macro_storage = MacroStorage()
