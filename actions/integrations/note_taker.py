# actions/integrations/note_taker.py
# Note Taker: Save notes to .md (JARVIS notes DB) or to any .txt file, then open in Notepad.

import os
import subprocess
from pathlib import Path
from datetime import datetime

BASE_DIR   = Path(__file__).resolve().parent.parent.parent
NOTES_DIR  = BASE_DIR / "config" / "notes"
DESKTOP    = Path.home() / "Desktop"
DOCUMENTS  = Path.home() / "Documents"


class NoteTaker:
    def __init__(self):
        NOTES_DIR.mkdir(parents=True, exist_ok=True)

    # ── Core: save a named .md note (JARVIS internal) ─────────────────────────
    def create_or_append_note(self, title: str, content: str) -> str:
        safe = "".join(c for c in title if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
        if not safe:
            safe = f"note_{int(datetime.now().timestamp())}"

        note_file = NOTES_DIR / f"{safe}.md"
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"\n\n## Note Entry — {ts}\n{content}\n"

        if note_file.exists():
            with open(note_file, "a", encoding="utf-8") as f:
                f.write(entry)
            print(f"[NoteTaker] Appended to: {note_file.name}")
        else:
            with open(note_file, "w", encoding="utf-8") as f:
                f.write(f"# Note: {title}\nCreated: {ts}\n{entry}")
            print(f"[NoteTaker] Created: {note_file.name}")

        return str(note_file)

    # ── Save any .txt / .md file to Desktop, Documents, or absolute path ──────
    def save_text_file(self, filename: str, content: str, folder: str = "desktop") -> str:
        """
        Saves `content` to `filename` (e.g. 'joy.txt') in the target folder.
        folder options: 'desktop', 'documents', or an absolute path.
        Returns the saved file path.
        """
        folder_lower = (folder or "desktop").strip().lower()
        if folder_lower == "desktop":
            dest_dir = DESKTOP
        elif folder_lower in ("documents", "docs"):
            dest_dir = DOCUMENTS
        else:
            dest_dir = Path(folder).expanduser()

        dest_dir.mkdir(parents=True, exist_ok=True)

        # Ensure filename has an extension; default to .txt
        fname = filename.strip()
        if not Path(fname).suffix:
            fname = fname + ".txt"

        file_path = dest_dir / fname
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        print(f"[NoteTaker] Saved file: {file_path}")
        return str(file_path)

    # ── Open in Windows Notepad ───────────────────────────────────────────────
    def open_in_notepad(self, file_path: str) -> str:
        """Opens the given file in Windows Notepad."""
        try:
            subprocess.Popen(["notepad.exe", file_path])
            return f"Opened in Notepad: {Path(file_path).name}"
        except Exception as e:
            return f"Could not open Notepad: {e}"

    # ── Combined: save + open in Notepad ─────────────────────────────────────
    def save_and_open_notepad(self, filename: str, content: str, folder: str = "desktop") -> str:
        """Saves a file and immediately opens it in Notepad."""
        saved_path = self.save_text_file(filename, content, folder)
        self.open_in_notepad(saved_path)
        return saved_path

    # ── Read a note by title ──────────────────────────────────────────────────
    def read_note(self, title: str) -> str:
        safe = "".join(c for c in title if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
        note_file = NOTES_DIR / f"{safe}.md"
        if note_file.exists():
            return note_file.read_text(encoding="utf-8")
        return "Note not found."

    # ── List all notes ────────────────────────────────────────────────────────
    def list_notes(self) -> list:
        return [f.stem.replace("_", " ") for f in NOTES_DIR.glob("*.md")]


note_taker = NoteTaker()
