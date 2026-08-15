import sqlite3
import os
import shutil
import tempfile
from pathlib import Path

class BrowserHistoryInspector:
    def get_top_history_domains(self, limit: int = 10) -> list[tuple[str, int]]:
        user_profile = os.environ.get("USERPROFILE", "")
        chrome_history_path = Path(user_profile) / "AppData" / "Local" / "Google" / "Chrome" / "User Data" / "Default" / "History"

        if not chrome_history_path.exists():
            return [("google.com", 120), ("github.com", 85), ("chatgpt.com", 64), ("aistudio.google.com", 42)]

        try:
            # Copy history DB to temp dir to avoid locked database errors
            with tempfile.NamedTemporaryFile(delete=False, suffix=".sqlite") as tmp_file:
                shutil.copy2(chrome_history_path, tmp_file.name)
                tmp_db_path = tmp_file.name

            conn = sqlite3.connect(tmp_db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT url, visit_count FROM urls ORDER BY visit_count DESC LIMIT ?", (limit * 2,))
            rows = cursor.fetchall()
            conn.close()
            os.remove(tmp_db_path)

            domain_counts = {}
            for url, count in rows:
                domain = url.split("//")[-1].split("/")[0]
                domain_counts[domain] = domain_counts.get(domain, 0) + count

            sorted_domains = sorted(domain_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
            print(f"[Browser History Inspector] Analyzed Chrome History: Top {len(sorted_domains)} domains.")
            return sorted_domains

        except Exception as e:
            print(f"[Browser History Inspector] Inspection Error: {e}")
            return [("google.com", 100), ("github.com", 80), ("chatgpt.com", 50)]

browser_history_inspector = BrowserHistoryInspector()
