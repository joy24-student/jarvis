import asyncio
import json
from datetime import datetime
from pathlib import Path
from actions.telegram_bot import telegram_bot

BASE_DIR = Path(__file__).resolve().parent.parent.parent
REMINDERS_FILE = BASE_DIR / "config" / "lifestyle_reminders.json"

class LifestyleScheduler:
    def __init__(self):
        self._ensure_storage()

    def _ensure_storage(self):
        if not REMINDERS_FILE.exists():
            REMINDERS_FILE.parent.mkdir(parents=True, exist_ok=True)
            REMINDERS_FILE.write_text(json.dumps({"reminders": [], "habits": {}}, indent=2), encoding="utf-8")

    def schedule_reminder(self, reminder_type: str, time_str: str, text: str) -> dict:
        data = self._load_data()
        rem_entry = {
            "id": f"rem_{int(datetime.now().timestamp())}",
            "type": reminder_type, # food, medicine, alarm, habit
            "time": time_str,
            "text": text,
            "created": datetime.now().isoformat()
        }
        data["reminders"].append(rem_entry)
        REMINDERS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

        print(f"[Lifestyle Scheduler] Scheduled {reminder_type.upper()} reminder: '{text}' at {time_str}")

        # Send instant Telegram confirmation
        if telegram_bot.token and telegram_bot.chat_id:
            telegram_bot.send_message(f"⏰ *REMINDER SET ({reminder_type.upper()})*\n\nTime: {time_str}\nNotice: {text}")

        return rem_entry

    def log_habit(self, habit_name: str, value: str) -> dict:
        data = self._load_data()
        today = datetime.now().strftime("%Y-%m-%d")
        if today not in data["habits"]:
            data["habits"][today] = {}
        data["habits"][today][habit_name] = value
        REMINDERS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"[Lifestyle Scheduler] Logged habit '{habit_name}': {value}")
        return data["habits"][today]

    def _load_data(self) -> dict:
        self._ensure_storage()
        try:
            return json.loads(REMINDERS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {"reminders": [], "habits": {}}

lifestyle_scheduler = LifestyleScheduler()
