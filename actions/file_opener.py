# actions/file_opener.py
# Universal Cross-Platform File & Folder Opener with Smart Resolution

import os
import sys
import platform
import subprocess
from pathlib import Path

def resolve_and_open_path(target: str = "", default_folder: str = "desktop") -> tuple[bool, str]:
    """
    Attempts to resolve target as a file, folder, or recent download and open it
    using the system default application or File Explorer.
    Returns (success, user_message).
    """
    from actions.smart_downloader import get_last_downloaded_path, get_last_downloaded_files

    raw = (target or "").strip()
    clean_target = raw.strip("\"'").strip()
    lower_target = clean_target.lower()

    generic_keywords = {
        "", "file", "the file", "image", "the image", "images", "the images",
        "downloaded file", "downloaded image", "downloaded images", "downloaded folder",
        "last download", "recent download", "download", "folder", "the folder",
        "open file", "open the file", "open image", "open downloaded image"
    }

    resolved_path: Path | None = None

    # 1. Generic reference or empty target -> use last downloaded path
    if lower_target in generic_keywords:
        last_path = get_last_downloaded_path()
        if last_path and last_path.exists():
            resolved_path = last_path
        else:
            # Check most recent file/folder in Desktop or Downloads
            for root_dir in [Path.home() / "Desktop", Path.home() / "Downloads"]:
                if root_dir.exists():
                    items = [p for p in root_dir.iterdir() if not p.name.startswith(".")]
                    if items:
                        items.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        resolved_path = items[0]
                        break

    # 2. Direct path check
    if not resolved_path and clean_target:
        p = Path(clean_target).expanduser()
        if p.exists():
            resolved_path = p

    # 3. Shortcuts (desktop, downloads, documents, pictures, etc.)
    if not resolved_path and clean_target:
        from actions.path_resolver import get_user_shortcuts, get_search_roots
        shortcuts = get_user_shortcuts()
        if lower_target in shortcuts:
            resolved_path = shortcuts[lower_target]

    # 4. Check relative to Desktop, Downloads, Documents, OneDrive
    if not resolved_path and clean_target:
        from actions.path_resolver import get_search_roots
        search_roots = get_search_roots()
        for base in search_roots:
            p = base / clean_target
            if p.exists():
                resolved_path = p
                break

    # 5. Search user folders and subfolders for name match
    if not resolved_path and clean_target and len(clean_target) > 1:
        last_path = get_last_downloaded_path()
        if last_path and last_path.is_dir():
            search_roots.insert(0, last_path)

        for base in search_roots:
            if not base.exists():
                continue
            
            # Exact or partial child name match
            if base.is_dir():
                for child in base.iterdir():
                    if child.name.lower() == lower_target or lower_target == child.stem.lower() or lower_target in child.name.lower():
                        resolved_path = child
                        break
            if resolved_path:
                break

            # Recursive match in subfolders
            try:
                for child in base.rglob("*"):
                    if child.name.lower() == lower_target or lower_target == child.stem.lower() or lower_target in child.name.lower():
                        resolved_path = child
                        break
            except Exception:
                pass
            if resolved_path:
                break

    if resolved_path and resolved_path.exists():
        sys_name = platform.system()
        try:
            if sys_name == "Windows":
                os.startfile(str(resolved_path))
            elif sys_name == "Darwin":
                subprocess.Popen(["open", str(resolved_path)])
            else:
                subprocess.Popen(["xdg-open", str(resolved_path)])

            kind = "folder" if resolved_path.is_dir() else "file"
            return True, f"Opened {kind} '{resolved_path.name}' successfully, sir."
        except Exception as e:
            return False, f"Failed to open '{resolved_path.name}': {e}"

    return False, f"Could not locate file or folder '{clean_target}' on computer."
