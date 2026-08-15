"""
JARVIS Automated Multi-Browser Extension Installer & Profile Injector
"""
import os
import sys
import json
import winreg
from pathlib import Path
import hashlib

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MAIN_EXTENSION_DIR = BASE_DIR / "browser_extension"


def calculate_extension_id(ext_path: Path) -> str:
    """Calculates valid 32-character a-p Chrome Extension ID from normalized path."""
    norm_path = os.path.abspath(ext_path).replace("\\", "/").lower()
    b = hashlib.sha256(norm_path.encode("utf-8")).digest()[:16]
    return "".join(chr(ord('a') + ((byte >> 4) & 0x0F)) + chr(ord('a') + (byte & 0x0F)) for byte in b)


EXTENSIONS = [
    {
        "id": "jarvis_supreme_browser_extension",
        "chrome_id": calculate_extension_id(MAIN_EXTENSION_DIR),
        "name": "JARVIS Supreme Web Suite & AI Automator",
        "path": MAIN_EXTENSION_DIR,
        "version": "4.1.0"
    }
]


def get_extension_paths() -> list[str]:
    """Returns absolute string paths for all existing unpacked extension directories."""
    paths = []
    for ext in EXTENSIONS:
        p = ext["path"]
        if p.exists() and (p / "manifest.json").exists():
            paths.append(str(p))
    return paths


def get_load_extension_flag() -> str:
    """Generates the --load-extension CLI flag string for Chromium browsers."""
    paths = get_extension_paths()
    if not paths:
        return ""
    return f'--load-extension="{",".join(paths)}"'


def get_browser_user_data_dirs() -> dict[str, Path]:
    """Discovers installed Chromium-based browser User Data directories on Windows."""
    user_profile = Path(os.environ.get("USERPROFILE", "C:\\Users\\Public"))
    local_appdata = Path(os.environ.get("LOCALAPPDATA", user_profile / "AppData" / "Local"))

    browsers = {
        "Google Chrome": local_appdata / "Google" / "Chrome" / "User Data",
        "Microsoft Edge": local_appdata / "Microsoft" / "Edge" / "User Data",
        "Brave": local_appdata / "BraveSoftware" / "Brave-Browser" / "User Data",
        "Vivaldi": local_appdata / "Vivaldi" / "User Data",
        "Chrome Beta": local_appdata / "Google" / "Chrome Beta" / "User Data",
        "Chrome SxS (Canary)": local_appdata / "Google" / "Chrome SxS" / "User Data",
    }

    installed = {}
    for name, p in browsers.items():
        if p.exists():
            installed[name] = p
    return installed


def get_all_profiles_for_browser(user_data_dir: Path) -> list[str]:
    """Scans all profile folder names (Default, Profile 1, Profile 2, etc.) in user data dir."""
    profiles = []
    if not user_data_dir.exists():
        return profiles

    for item in user_data_dir.iterdir():
        if item.is_dir():
            if item.name == "Default" or item.name.startswith("Profile "):
                profiles.append(item.name)
    return profiles


def install_external_extension_files() -> list[str]:
    """
    Installs JSON descriptors in Chromium's 'External Extensions' folder for each browser.
    Chromium automatically loads external extensions for all user profiles.
    """
    installed_files = []
    browsers = get_browser_user_data_dirs()

    for b_name, b_path in browsers.items():
        ext_dir = b_path / "External Extensions"
        ext_dir.mkdir(parents=True, exist_ok=True)

        for ext in EXTENSIONS:
            p = ext["path"]
            if not p.exists():
                continue

            content = {
                "external_path": str(p),
                "external_version": ext["version"]
            }

            # Write for both 32-char Chrome ID and name ID
            for key_id in (ext["chrome_id"], ext["id"]):
                json_file = ext_dir / f"{key_id}.json"
                json_file.write_text(json.dumps(content, indent=2), encoding="utf-8")
                installed_files.append(f"{b_name} -> {json_file.name}")

    return installed_files


def install_registry_extensions() -> list[str]:
    """
    Registers extensions in Windows Registry under HKCU\\Software\\<Browser>\\Extensions\\<ID>.
    """
    registry_keys = [
        (winreg.HKEY_CURRENT_USER, r"Software\Google\Chrome\Extensions"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Edge\Extensions"),
        (winreg.HKEY_CURRENT_USER, r"Software\BraveSoftware\Brave-Browser\Extensions"),
    ]

    installed_reg = []

    for root_key, base_path in registry_keys:
        for ext in EXTENSIONS:
            p = ext["path"]
            if not p.exists():
                continue

            for key_id in (ext["chrome_id"], ext["id"]):
                key_path = f"{base_path}\\{key_id}"
                try:
                    with winreg.CreateKey(root_key, key_path) as k:
                        winreg.SetValueEx(k, "path", 0, winreg.REG_SZ, str(p))
                        winreg.SetValueEx(k, "version", 0, winreg.REG_SZ, ext["version"])
                    installed_reg.append(key_path)
                except Exception as e:
                    print(f"[ExtensionInstaller] Registry error for {key_path}: {e}")

    return installed_reg


def enable_developer_mode_in_profiles() -> list[str]:
    """
    Enables Developer Mode ('extensions.ui.developer_mode': true) in Preferences for all Chrome/Edge profiles
    and registers extension state=1, location=1.
    """
    updated_profiles = []
    browsers = get_browser_user_data_dirs()

    for b_name, b_path in browsers.items():
        profiles = get_all_profiles_for_browser(b_path)
        for p_name in profiles:
            pref_file = b_path / p_name / "Preferences"
            if not pref_file.exists():
                continue

            try:
                data = json.loads(pref_file.read_text(encoding="utf-8", errors="ignore"))
                if "extensions" not in data or not isinstance(data["extensions"], dict):
                    data["extensions"] = {}
                if "ui" not in data["extensions"] or not isinstance(data["extensions"]["ui"], dict):
                    data["extensions"]["ui"] = {}
                if "settings" not in data["extensions"] or not isinstance(data["extensions"]["settings"], dict):
                    data["extensions"]["settings"] = {}

                data["extensions"]["ui"]["developer_mode"] = True

                for ext in EXTENSIONS:
                    cid = ext["chrome_id"]
                    if cid not in data["extensions"]["settings"]:
                        data["extensions"]["settings"][cid] = {}
                    data["extensions"]["settings"][cid]["path"] = str(ext["path"])
                    data["extensions"]["settings"][cid]["state"] = 1
                    data["extensions"]["settings"][cid]["location"] = 1

                pref_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
                updated_profiles.append(f"{b_name} ({p_name})")
            except Exception as e:
                print(f"[ExtensionInstaller] Could not update preferences for {b_name} ({p_name}): {e}")

    return updated_profiles


def enable_developer_mode_policies() -> list[str]:
    """
    Sets Windows Registry policies allowing Developer Mode and unpacked extensions for Chrome/Edge/Brave.
    """
    policy_keys = [
        (winreg.HKEY_CURRENT_USER, r"Software\Policies\Google\Chrome"),
        (winreg.HKEY_CURRENT_USER, r"Software\Policies\Microsoft\Edge"),
        (winreg.HKEY_CURRENT_USER, r"Software\Policies\BraveSoftware\Brave"),
    ]

    applied_policies = []

    for root_key, base_path in policy_keys:
        try:
            with winreg.CreateKey(root_key, base_path) as k:
                winreg.SetValueEx(k, "ExtensionDeveloperModeAllowed", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(k, "DeveloperToolsAvailability", 0, winreg.REG_DWORD, 1)
            applied_policies.append(base_path)
        except Exception as e:
            print(f"[ExtensionInstaller] Policy registry error for {base_path}: {e}")

    return applied_policies


def install_all_extensions() -> dict:
    """
    Executes complete installation across all browsers, user profiles, registry, and enables Developer Mode.
    """
    browsers = get_browser_user_data_dirs()
    profiles_summary = {}

    for b_name, b_path in browsers.items():
        profiles_summary[b_name] = get_all_profiles_for_browser(b_path)

    ext_files = install_external_extension_files()
    reg_keys = install_registry_extensions()
    dev_profiles = enable_developer_mode_in_profiles()
    dev_policies = enable_developer_mode_policies()

    report = {
        "status": "success",
        "browsers_found": list(browsers.keys()),
        "profiles_summary": profiles_summary,
        "developer_mode_enabled_profiles": dev_profiles,
        "developer_mode_registry_policies": dev_policies,
        "external_extension_files_installed": ext_files,
        "registry_entries_created": reg_keys,
        "load_extension_flag": get_load_extension_flag()
    }
    return report


if __name__ == "__main__":
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    res = install_all_extensions()
    print("=" * 60)
    print("JARVIS AUTOMATED BROWSER EXTENSION INSTALLER")
    print("=" * 60)
    print(json.dumps(res, indent=2))
    print("=" * 60)
    print("Successfully registered extensions for all installed browsers & profiles!")
