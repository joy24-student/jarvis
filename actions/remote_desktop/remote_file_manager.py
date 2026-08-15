import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
UPLOAD_DIR = BASE_DIR / "config" / "uploads"

class RemoteFileManager:
    def __init__(self):
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    def save_uploaded_file(self, filename: str, content_bytes: bytes) -> str:
        target_path = UPLOAD_DIR / filename
        target_path.write_bytes(content_bytes)
        print(f"[Remote File Manager] Saved upload to {target_path}")
        return str(target_path)

    def get_download_path(self, filename: str) -> str | None:
        target_path = UPLOAD_DIR / filename
        if target_path.exists():
            return str(target_path)
        return None

    def list_uploaded_files(self) -> list[dict]:
        files = []
        if UPLOAD_DIR.exists():
            for item in UPLOAD_DIR.iterdir():
                if item.is_file():
                    files.append({
                        "name": item.name,
                        "size": item.stat().st_size,
                        "path": str(item)
                    })
        return files

remote_file_manager = RemoteFileManager()

