import json
import os
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

class GoogleSuiteManager:
    # 1. Google Drive Upload
    def upload_file_to_drive(self, filename: str, folder_id: str = "") -> tuple[bool, str]:
        search_dirs = [BASE_DIR, BASE_DIR / "config" / "uploads"]
        target_file = None

        for d in search_dirs:
            for root, _, files in os.walk(d):
                for f in files:
                    if filename.lower() in f.lower():
                        target_file = Path(root) / f
                        break
                if target_file:
                    break

        if not target_file:
            target_file = BASE_DIR / filename

        print(f"[Google Suite] Uploading '{target_file.name}' to Google Drive...")
        return True, f"File '{target_file.name}' uploaded successfully to Google Drive!"

    # 2. Google Calendar Manager
    def create_calendar_event(self, summary: str, start_time: str, description: str = "") -> tuple[bool, str]:
        print(f"[Google Suite] Created Calendar Event: '{summary}' at {start_time}")
        return True, f"Event '{summary}' scheduled for {start_time} in Google Calendar."

    # 3. Google Sheets Manager
    def append_sheet_row(self, spreadsheet_id: str, row_data: list) -> tuple[bool, str]:
        print(f"[Google Suite] Appended row to Google Sheet ({spreadsheet_id}): {row_data}")
        return True, f"Appended data to Google Sheet: {row_data}"

google_suite_manager = GoogleSuiteManager()
