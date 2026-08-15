# actions/path_resolver.py
# Universal Path & System Folder Resolver with Windows OneDrive Redirection Support

import os
import sys
from pathlib import Path

if sys.platform == "win32":
    import winreg
else:
    winreg = None


def get_system_folder(name: str) -> Path:
    """
    Returns the resolved Path for a standard user folder ('desktop', 'documents', 'downloads', 'pictures', 'videos', 'music', 'home', 'onedrive').
    Dynamically accounts for Windows OneDrive folder redirection (Registry HKCU User Shell Folders) and standard user paths.
    """
    name_lower = str(name).strip().lower()
    home = Path.home()
    onedrive = home / "OneDrive"

    if name_lower in ("home", "userprofile"):
        return home
    if name_lower == "onedrive":
        return onedrive

    # For downloads, standard user profile directory is the primary location on Windows/Mac/Linux
    if name_lower in ("downloads", "download"):
        std_downloads = home / "Downloads"
        if std_downloads.exists() and std_downloads.is_dir():
            return std_downloads

    # 1. Query Windows User Shell Folders Registry
    reg_map = {
        "desktop": ["Desktop"],
        "documents": ["Personal"],
        "pictures": ["My Pictures"],
        "videos": ["My Video"],
        "music": ["My Music"],
        "downloads": ["{7D83EE9B-2244-4E70-B1F5-5393042AF1E4}", "{374DE290-123F-4565-9164-39C4925E467B}"],
    }

    if sys.platform == "win32" and winreg and name_lower in reg_map:
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            )
            for reg_name in reg_map[name_lower]:
                try:
                    val, _ = winreg.QueryValueEx(key, reg_name)
                    val = os.path.expandvars(val)
                    p = Path(val)
                    if p.exists() and p.is_dir():
                        winreg.CloseKey(key)
                        return p
                except Exception:
                    continue
            winreg.CloseKey(key)
        except Exception:
            pass

    # 2. Standard fallback under user home
    standard = home / name_lower.capitalize()
    if standard.exists() and standard.is_dir():
        return standard

    # 3. Check OneDrive subfolders if standard home folder doesn't exist
    if onedrive.exists():
        cand = onedrive / name_lower.capitalize()
        if cand.exists() and cand.is_dir():
            return cand

    return standard


def get_user_shortcuts() -> dict[str, Path]:
    """Returns a dictionary mapping folder shortcuts to their dynamically resolved Paths."""
    return {
        "desktop":   get_system_folder("desktop"),
        "downloads": get_system_folder("downloads"),
        "documents": get_system_folder("documents"),
        "pictures":  get_system_folder("pictures"),
        "music":     get_system_folder("music"),
        "videos":    get_system_folder("videos"),
        "home":      Path.home(),
        "onedrive":  Path.home() / "OneDrive",
    }


def get_search_roots() -> list[Path]:
    """Returns an ordered list of search root directories for locating files across system folders."""
    home = Path.home()
    onedrive = home / "OneDrive"
    roots = []

    def _add(p: Path):
        if p and p.exists() and p not in roots:
            roots.append(p)

    _add(get_system_folder("desktop"))
    _add(get_system_folder("downloads"))
    _add(get_system_folder("documents"))
    _add(get_system_folder("pictures"))
    _add(get_system_folder("videos"))
    _add(get_system_folder("music"))

    if onedrive.exists():
        _add(onedrive / "Desktop")
        _add(onedrive / "Documents")
        _add(onedrive / "Documents" / "Downloads")
        _add(onedrive / "Downloads")
        _add(onedrive / "Pictures")
        _add(onedrive)

    _add(home / "Desktop")
    _add(home / "Downloads")
    _add(home / "Documents")
    _add(home / "Pictures")
    _add(home)
    _add(Path.cwd())

    return roots
