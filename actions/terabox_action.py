"""
terabox_action.py — JARVIS TeraBox Cloud Storage Action Handler

Features:
- Robust multi-browser cookie extraction (Chrome v80+ AES-GCM DPAPI, Edge, Brave, Firefox) with locked file sharing
- Upload files & folders (chunked protocol via TeraBoxUploader)
- Search files in TeraBox account
- Download files from TeraBox (share links or file paths)
- Auto-backup Desktop (or any local folder) to TeraBox (/backup/...)
- Manage TeraBox settings (user, pass, cookies, auto-backup toggle) for JARVIS dashboard
"""

import os
import sys
import json
import sqlite3
import shutil
import asyncio
import tempfile
import base64
from pathlib import Path
from typing import Dict, Any, Optional, List

# Add teraai gateway path to sys.path
TERAAI_SRC = Path(r"D:\proj\terabox\teraai\src")
if TERAAI_SRC.exists() and str(TERAAI_SRC) not in sys.path:
    sys.path.insert(0, str(TERAAI_SRC))

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "api_keys.json"


def _load_config() -> Dict[str, Any]:
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_config(config: Dict[str, Any]) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        print(f"[TeraBox] Failed to save config: {e}")


def _get_active_cookie_dict() -> Dict[str, str]:
    config = _load_config()
    raw_cookie = config.get("terabox_cookie", "").strip() or os.getenv("COOKIE_JSON", "").strip() or os.getenv("TERABOX_COOKIES_JSON", "").strip()
    
    if raw_cookie:
        if raw_cookie.startswith("{"):
            try:
                return json.loads(raw_cookie)
            except Exception:
                pass
        return {"ndus": raw_cookie}
    return {}


def _apply_cookie_env(cookie_dict: Dict[str, str]) -> None:
    if cookie_dict:
        os.environ["COOKIE_JSON"] = json.dumps(cookie_dict)
        os.environ["TERABOX_COOKIES_JSON"] = json.dumps(cookie_dict)
        config = _load_config()
        config["terabox_cookie"] = json.dumps(cookie_dict)
        _save_config(config)


def _get_browser_aes_key(user_data_dir: Path) -> Optional[bytes]:
    """Decrypts master AES encryption key from Chrome/Edge Local State using Windows DPAPI."""
    local_state_path = user_data_dir / "Local State"
    if not local_state_path.exists():
        return None
    try:
        with open(local_state_path, "r", encoding="utf-8") as f:
            local_state = json.load(f)
        encrypted_key_b64 = local_state.get("os_crypt", {}).get("encrypted_key")
        if not encrypted_key_b64:
            return None
        encrypted_key = base64.b64decode(encrypted_key_b64)
        if encrypted_key.startswith(b"DPAPI"):
            encrypted_key = encrypted_key[5:]
        import win32crypt
        decrypted_key = win32crypt.CryptUnprotectData(encrypted_key, None, None, None, 0)[1]
        return decrypted_key
    except Exception as e:
        print(f"[TeraBox] AES key extraction error: {e}")
        return None


def _decrypt_cookie_value(encrypted_val: bytes, aes_key: Optional[bytes]) -> str:
    """Decrypts cookie value (Chrome v80+ AES-GCM or legacy DPAPI)."""
    if not encrypted_val:
        return ""
    if encrypted_val.startswith(b"v10") or encrypted_val.startswith(b"v11"):
        if not aes_key:
            return ""
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            nonce = encrypted_val[3:15]
            ciphertext = encrypted_val[15:]
            aesgcm = AESGCM(aes_key)
            decrypted = aesgcm.decrypt(nonce, ciphertext, None)
            return decrypted.decode("utf-8", errors="ignore")
        except Exception:
            try:
                from Crypto.Cipher import AES
                nonce = encrypted_val[3:15]
                ciphertext = encrypted_val[15:-16]
                tag = encrypted_val[-16:]
                cipher = AES.new(aes_key, AES.MODE_GCM, nonce=nonce)
                decrypted = cipher.decrypt_and_verify(ciphertext, tag)
                return decrypted.decode("utf-8", errors="ignore")
            except Exception:
                return ""
    else:
        try:
            import win32crypt
            decrypted = win32crypt.CryptUnprotectData(encrypted_val, None, None, None, 0)[1]
            return decrypted.decode("utf-8", errors="ignore")
        except Exception:
            return ""


def _copy_locked_file(src_path: Path, dst_path: Path) -> bool:
    """Copies locked browser files on Windows using CreateFile sharing flags."""
    try:
        import win32file, win32con
        handle = win32file.CreateFile(
            str(src_path),
            win32con.GENERIC_READ,
            win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE | win32con.FILE_SHARE_DELETE,
            None,
            win32con.OPEN_EXISTING,
            win32con.FILE_ATTRIBUTE_NORMAL,
            None
        )
        size = src_path.stat().st_size
        data = win32file.ReadFile(handle, size)[1]
        handle.Close()
        dst_path.write_bytes(data)
        return True
    except Exception:
        try:
            shutil.copy2(src_path, dst_path)
            return True
        except Exception:
            return False


def auto_extract_browser_cookies() -> Dict[str, str]:
    """Auto-extracts ndus session cookie from local browsers (Chrome, Edge, Brave, Firefox)."""
    user_data = Path(os.environ.get("LOCALAPPDATA", ""))
    app_data = Path(os.environ.get("APPDATA", ""))

    browsers = [
        # (name, user_data_dir, cookie_relative_paths)
        ("Chrome", user_data / "Google" / "Chrome" / "User Data", [
            Path("Default/Network/Cookies"), Path("Profile 1/Network/Cookies"), Path("Default/Cookies")
        ]),
        ("Edge", user_data / "Microsoft" / "Edge" / "User Data", [
            Path("Default/Network/Cookies"), Path("Profile 1/Network/Cookies"), Path("Default/Cookies")
        ]),
        ("Brave", user_data / "BraveSoftware" / "Brave-Browser" / "User Data", [
            Path("Default/Network/Cookies"), Path("Profile 1/Network/Cookies"), Path("Default/Cookies")
        ]),
        ("Opera", user_data / "Opera Software" / "Opera Stable", [
            Path("Network/Cookies"), Path("Cookies")
        ]),
    ]

    ndus_token = None

    for bname, udir, rel_paths in browsers:
        if not udir.exists():
            continue

        aes_key = _get_browser_aes_key(udir)

        for rpath in rel_paths:
            cookie_file = udir / rpath
            if not cookie_file.exists():
                continue

            tmp_db = Path(tempfile.gettempdir()) / f"tb_cookie_{os.getpid()}.db"
            if _copy_locked_file(cookie_file, tmp_db):
                try:
                    conn = sqlite3.connect(tmp_db)
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT host_key, name, value, encrypted_value FROM cookies WHERE host_key LIKE '%terabox%' OR host_key LIKE '%1024terabox%' OR host_key LIKE '%terabox.app%'"
                    )
                    rows = cursor.fetchall()
                    conn.close()

                    for host_key, name, value, encrypted_value in rows:
                        if name == "ndus":
                            if value:
                                ndus_token = value
                                break
                            elif encrypted_value:
                                dec = _decrypt_cookie_value(encrypted_value, aes_key)
                                if dec:
                                    ndus_token = dec
                                    break
                except Exception as e:
                    print(f"[TeraBox] Error reading {bname} cookies: {e}")
                finally:
                    if tmp_db.exists():
                        try:
                            tmp_db.unlink()
                        except Exception:
                            pass

            if ndus_token:
                print(f"[TeraBox] Successfully extracted active ndus cookie from {bname}!")
                break

        if ndus_token:
            break

    if ndus_token:
        cookie_dict = {"ndus": ndus_token}
        _apply_cookie_env(cookie_dict)
        return cookie_dict

    # Fallback to existing config
    existing = _get_active_cookie_dict()
    if existing:
        return existing

    return {}


async def _ensure_authenticated() -> Dict[str, str]:
    cookies = _get_active_cookie_dict()
    
    # Pre-validate existing cookies
    try:
        from terabox_gateway.auth import validate_session_cookies
        valid, quota_info = await validate_session_cookies(cookies, allow_auto_refresh=False)
        if valid:
            return cookies
    except Exception as e:
        print(f"[TeraBox] Validation check warning: {e}")

    # Try browser auto-extraction
    cookies = auto_extract_browser_cookies()
    if cookies:
        try:
            from terabox_gateway.auth import validate_session_cookies
            valid, _ = await validate_session_cookies(cookies, allow_auto_refresh=False)
            if valid:
                return cookies
        except Exception:
            pass

    # Try Playwright / passport auto refresh if user & pass provided in config
    config = _load_config()
    user = config.get("terabox_user", "").strip() or os.getenv("TERABOX_USER", "").strip()
    password = config.get("terabox_pass", "").strip() or os.getenv("TERABOX_PASS", "").strip()

    if user and password:
        os.environ["TERABOX_USER"] = user
        os.environ["TERABOX_PASS"] = password
        try:
            from terabox_gateway.auto_auth import auto_refresh_session
            success, fresh_cookies, msg = await auto_refresh_session()
            if success and fresh_cookies:
                _apply_cookie_env(fresh_cookies)
                return fresh_cookies
        except Exception as e:
            print(f"[TeraBox] Auto-auth refresh failed: {e}")

    return cookies


async def _async_upload_file(file_path: Path, remote_dir: str = "/uploads") -> str:
    cookies = await _ensure_authenticated()
    if not cookies:
        return "TeraBox upload failed: No active ndus session cookie found. Please log into TeraBox in Chrome/Edge or set credentials in JARVIS Settings."

    _apply_cookie_env(cookies)
    try:
        from terabox_gateway.uploader import TeraBoxUploader
        uploader = TeraBoxUploader(cookies=cookies)
        
        posix_dir = remote_dir.replace("\\", "/").rstrip("/")
        if not posix_dir.startswith("/"):
            posix_dir = "/" + posix_dir
            
        remote_file_path = f"{posix_dir}/{file_path.name}"
        
        import aiohttp
        async with aiohttp.ClientSession() as session:
            result = await uploader.upload_file(session, str(file_path), remote_file_path)
            
        share_url = result.get("share_url", "")
        size_str = result.get("formatted_size", "")
        
        res_msg = f"Successfully uploaded '{file_path.name}' ({size_str}) to TeraBox at '{remote_file_path}'!"
        if share_url:
            res_msg += f"\n🔗 Share Link: {share_url}"
        return res_msg
    except Exception as e:
        return f"Upload failed: {e}"


async def _async_upload_folder(folder_path: Path, remote_dir: str = "/uploads") -> str:
    if not folder_path.is_dir():
        return f"Path is not a directory: {folder_path}"

    files = [f for f in folder_path.rglob("*") if f.is_file()]
    if not files:
        return f"Folder is empty: {folder_path}"

    results = []
    base_remote = remote_dir.replace("\\", "/").rstrip("/")
    if not base_remote.startswith("/"):
        base_remote = "/" + base_remote

    for f in files:
        rel = f.relative_to(folder_path).parent.as_posix()
        target_dir = f"{base_remote}/{folder_path.name}/{rel}".rstrip("/")
        res = await _async_upload_file(f, target_dir)
        results.append(f"• {f.name}: {res}")

    return f"Uploaded {len(files)} files from folder '{folder_path.name}':\n" + "\n".join(results[:10])


async def _async_auto_backup_desktop() -> str:
    desktop_path = Path.home() / "Desktop"
    if not desktop_path.exists():
        return "Desktop path not found."

    return await _async_upload_folder(desktop_path, remote_dir="/backup/Desktop")


async def _async_search_files(query: str) -> str:
    cookies = await _ensure_authenticated()
    if not cookies:
        return "Search failed: TeraBox ndus cookie missing."

    _apply_cookie_env(cookies)
    try:
        from terabox_gateway.config import headers
        import aiohttp
        url = "https://www.terabox.com/api/search"
        params = {"key": query, "app_id": "250528", "web": "1", "channel": "dubox"}
        
        async with aiohttp.ClientSession(cookies=cookies, headers=headers) as session:
            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    list_items = data.get("list", [])
                    if not list_items:
                        return f"No files found in TeraBox matching '{query}'."
                    
                    lines = [f"Found {len(list_items)} files in TeraBox matching '{query}':"]
                    for item in list_items[:15]:
                        fname = item.get("server_filename", "Unknown")
                        fpath = item.get("path", "")
                        fsize = item.get("size", 0)
                        lines.append(f"• {fname} ({fsize} bytes) | Path: {fpath}")
                    return "\n".join(lines)
                return f"Search request failed with HTTP {resp.status}"
    except Exception as e:
        return f"TeraBox search failed: {e}"


async def _async_download_file(url_or_path: str, save_folder: str = "desktop") -> str:
    cookies = await _ensure_authenticated()
    _apply_cookie_env(cookies)

    save_dir = Path.home() / "Desktop"
    if save_folder.lower() == "downloads":
        save_dir = Path.home() / "Downloads"
    elif save_folder.lower() == "documents":
        save_dir = Path.home() / "Documents"

    try:
        from terabox_gateway.terabox_client import fetch_download_link
        res = await fetch_download_link(url_or_path)
        
        if isinstance(res, dict) and "error" in res:
            return f"Download failed: {res.get('error')} — {res.get('message', '')}"

        file_list = res if isinstance(res, list) else [res]
        if not file_list:
            return "No downloadable file link found."

        target = file_list[0]
        dlink = target.get("download_link") or target.get("link") or target.get("direct_link")
        fname = target.get("filename") or "terabox_download.bin"

        if not dlink:
            return f"Could not resolve direct download link for '{fname}'."

        out_path = save_dir / fname
        from terabox_gateway.config import headers
        import aiohttp
        async with aiohttp.ClientSession(cookies=cookies, headers=headers) as session:
            async with session.get(dlink) as resp:
                if resp.status == 200:
                    with open(out_path, "wb") as f:
                        while chunk := await resp.content.read(1024 * 1024):
                            f.write(chunk)
                    return f"Successfully downloaded '{fname}' from TeraBox! Saved to {out_path.resolve()}"
                return f"HTTP download failed with status {resp.status}"
    except Exception as e:
        return f"Download error: {e}"


def terabox_action(parameters: dict, player=None, speak=None) -> str:
    """Synchronous tool entry point for JARVIS dispatcher."""
    action = (parameters.get("action") or "extract_cookie").lower().strip()
    file_path_str = parameters.get("file_path", "").strip() or parameters.get("path", "").strip()
    query = parameters.get("query", "").strip()
    url = parameters.get("url", "").strip()
    remote_dir = parameters.get("remote_dir", "/uploads").strip()
    folder_type = parameters.get("folder", "desktop").strip()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        if action in ("upload", "backup"):
            if not file_path_str and action == "backup":
                return loop.run_until_complete(_async_auto_backup_desktop())
            
            if not file_path_str:
                return "Please provide a file_path or folder path to upload to TeraBox."
                
            path = Path(file_path_str).expanduser().resolve()
            if not path.exists():
                return f"Path does not exist: {file_path_str}"

            if path.is_dir():
                return loop.run_until_complete(_async_upload_folder(path, remote_dir))
            else:
                return loop.run_until_complete(_async_upload_file(path, remote_dir))

        elif action in ("search", "list"):
            search_query = query or file_path_str or "all"
            return loop.run_until_complete(_async_search_files(search_query))

        elif action in ("download", "get"):
            target_url = url or file_path_str
            if not target_url:
                return "Please provide a TeraBox share URL or path to download."
            return loop.run_until_complete(_async_download_file(target_url, folder_type))

        elif action in ("extract_cookie", "check_cookie", "auth"):
            c = auto_extract_browser_cookies()
            if c:
                return f"TeraBox ndus session cookie successfully active! (ndus={c.get('ndus', '')[:12]}...)"
            return "Could not extract active TeraBox session cookie. Please log into TeraBox in Chrome or Edge."

        elif action in ("auto_backup_desktop", "backup_desktop"):
            return loop.run_until_complete(_async_auto_backup_desktop())

        elif action == "update_settings":
            user = parameters.get("user", "")
            password = parameters.get("password", "")
            cookie = parameters.get("cookie", "")
            auto_bk = parameters.get("auto_backup_desktop")

            config = _load_config()
            if user: config["terabox_user"] = user
            if password: config["terabox_pass"] = password
            if cookie: config["terabox_cookie"] = cookie
            if auto_bk is not None: config["terabox_auto_backup_desktop"] = bool(auto_bk)
            _save_config(config)
            return "TeraBox settings successfully updated in JARVIS configuration!"

        else:
            return f"Unknown TeraBox action: '{action}'. Try: upload, download, search, auto_backup_desktop, extract_cookie"
    finally:
        loop.close()
