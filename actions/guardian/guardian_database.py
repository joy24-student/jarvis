# actions/guardian/guardian_database.py
import sqlite3
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = BASE_DIR / "config" / "guardian_database.sqlite"

DEFAULT_POLICY = {
    "enabled": False,
    "secret_pin": "1234",
    "stealth_mode": True,
    "daily_limit_minutes": 180,  # 3 hours default
    "bedtime_start": "21:30",     # 9:30 PM
    "bedtime_end": "07:00",       # 7:00 AM
    "action_on_limit": "lock",    # lock or warning
    "blocked_domains": [
        "pornhub.com", "xvideos.com", "xnxx.com", "redtube.com", "youporn.com",
        "bet365.com", "stake.com", "1xbet.com", "roobet.com", "bwin.com",
        "torrentz.eu", "thepiratebay.org", "1337x.to"
    ],
    "allowed_domains": [],
    "blocked_apps": [
        "steam.exe", "epicgameslauncher.exe", "robloxplayerbeta.exe",
        "discord.exe", "torrent.exe", "utorrent.exe", "cheatengine.exe"
    ],
    "app_time_limits": {
        "chrome.exe": 120,
        "msedge.exe": 120
    },
    "blocked_keywords": [
        "porn", "xxx", "sex", "betting", "casino", "gambling",
        "torrent download", "hack tool", "cheat engine", "suicide", "drugs"
    ],
    "friendly_mentor_mode": True,
    "voice_guidance": True,
    "custom_mentor_message": "Hey champion! You've done great today! Time to take a healthy break or work on an exciting creative quest!",
    "suggested_activities": [
        {"title": "💻 Creative Coding Challenge", "action": "vscode", "desc": "Learn & build something cool!"},
        {"title": "🧘 5-Minute Stretch & Water", "action": "stretch", "desc": "Rest your eyes and recharge your energy!"},
        {"title": "📚 Science & Curiosity Quest", "action": "learning", "desc": "Discover amazing facts today!"}
    ],
    "tamper_protection": True,
    "telegram_alerts": True
}

class GuardianDatabase:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(str(self.db_path), check_same_thread=False)

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Policy Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS policies (
                    id INTEGER PRIMARY KEY DEFAULT 1,
                    policy_json TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Activity & App Usage Log Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL,
                    date_str TEXT,
                    app_name TEXT,
                    window_title TEXT,
                    duration_seconds INTEGER
                )
            """)

            # Blocked Security Events Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS blocked_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL,
                    event_type TEXT,
                    target_name TEXT,
                    reason TEXT,
                    action_taken TEXT
                )
            """)

            # Seed default policy if empty
            cursor.execute("SELECT COUNT(*) FROM policies")
            if cursor.fetchone()[0] == 0:
                cursor.execute("INSERT INTO policies (id, policy_json) VALUES (1, ?)", (json.dumps(DEFAULT_POLICY),))
            
            conn.commit()

    def get_policy(self) -> dict:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT policy_json FROM policies WHERE id=1")
            row = cursor.fetchone()
            if row and row[0]:
                try:
                    p = json.loads(row[0])
                    # Merge with default keys if missing
                    for k, v in DEFAULT_POLICY.items():
                        if k not in p:
                            p[k] = v
                    return p
                except Exception:
                    pass
        return DEFAULT_POLICY.copy()

    def update_policy(self, new_policy: dict) -> bool:
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE policies SET policy_json=?, updated_at=CURRENT_TIMESTAMP WHERE id=1", (json.dumps(new_policy),))
                conn.commit()
                return True
        except Exception as e:
            print(f"[Guardian DB] Update policy error: {e}")
            return False

    def log_activity(self, app_name: str, window_title: str, duration_sec: int):
        try:
            date_str = time.strftime("%Y-%m-%d")
            now = time.time()
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO activity_logs (timestamp, date_str, app_name, window_title, duration_seconds)
                    VALUES (?, ?, ?, ?, ?)
                """, (now, date_str, app_name, window_title, duration_sec))
                conn.commit()
        except Exception:
            pass

    def log_blocked_event(self, event_type: str, target_name: str, reason: str, action_taken: str):
        try:
            now = time.time()
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO blocked_events (timestamp, event_type, target_name, reason, action_taken)
                    VALUES (?, ?, ?, ?, ?)
                """, (now, event_type, target_name, reason, action_taken))
                conn.commit()
        except Exception:
            pass

    def get_today_stats(self) -> dict:
        date_str = time.strftime("%Y-%m-%d")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Total seconds used today
            cursor.execute("SELECT SUM(duration_seconds) FROM activity_logs WHERE date_str=?", (date_str,))
            total_sec = cursor.fetchone()[0] or 0
            
            # App breakdown
            cursor.execute("""
                SELECT app_name, SUM(duration_seconds) as total
                FROM activity_logs
                WHERE date_str=?
                GROUP BY app_name
                ORDER BY total DESC
                LIMIT 10
            """, (date_str,))
            apps = [{"app": row[0], "seconds": row[1]} for row in cursor.fetchall()]

            # Blocked events count today
            cursor.execute("""
                SELECT event_type, target_name, reason, action_taken, timestamp
                FROM blocked_events
                ORDER BY id DESC
                LIMIT 20
            """)
            events = [
                {
                    "type": r[0],
                    "target": r[1],
                    "reason": r[2],
                    "action": r[3],
                    "time": time.strftime("%H:%M:%S", time.localtime(r[4]))
                }
                for r in cursor.fetchall()
            ]

            return {
                "date": date_str,
                "total_usage_minutes": round(total_sec / 60, 1),
                "top_apps": apps,
                "recent_blocked_events": events
            }

guardian_db = GuardianDatabase()
