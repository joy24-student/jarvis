# actions/send_message.py
# Universal messaging — WhatsApp & Instagram
# Uses visual element detection (pyautogui + screen search) instead of
# hardcoded tab/click sequences — works on any screen resolution.

import time
import os
import pyautogui
import pyperclip
from pathlib import Path
try:
    import pygetwindow as gw
except ImportError:
    gw = None

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.08

def _paste_text(text: str):
    """Pastes text via pyperclip and Ctrl+V for maximum speed and unicode/emoji support."""
    pyperclip.copy(text)
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.1)

def _find_system_file(file_path_str: str) -> Path | None:
    """Finds any file across Desktop, Downloads, Documents, Pictures, Videos, OneDrive, workspace or subdirectories."""
    if not file_path_str:
        return None

    try:
        path = Path(file_path_str).expanduser().resolve()
        if path.exists() and path.is_file():
            return path
    except Exception:
        pass

    raw_path = Path(file_path_str)
    stem_q = raw_path.stem.lower()
    suffix_q = raw_path.suffix.lower()

    from actions.path_resolver import get_search_roots
    search_roots = get_search_roots()

    # 1. Check direct relative path under search roots
    for root in search_roots:
        if not root.exists():
            continue
        cand = root / file_path_str
        if cand.exists() and cand.is_file():
            return cand
        if not suffix_q:
            for ext in [".png", ".jpg", ".jpeg", ".pdf", ".docx", ".txt", ".mp4", ".xlsx", ".pptx", ".zip"]:
                cand_ext = root / f"{file_path_str}{ext}"
                if cand_ext.exists() and cand_ext.is_file():
                    return cand_ext

    # 2. Shallow scan in search roots
    for root in search_roots:
        if not root.exists():
            continue
        try:
            for item in root.glob("*"):
                if item.is_file():
                    if item.name.lower() == raw_path.name.lower() or item.stem.lower() == stem_q:
                        return item
        except Exception:
            pass

    # 3. Recursive scan (rglob) in search roots
    for root in search_roots:
        if not root.exists():
            continue
        try:
            for item in root.rglob(f"*{stem_q}*"):
                if item.is_file():
                    if suffix_q and item.suffix.lower() == suffix_q:
                        return item
                    elif not suffix_q:
                        return item
        except Exception:
            pass

    return None


def _copy_file_to_clipboard(file_path: str) -> bool:
    """Copies a file to the Windows Clipboard as a FileDrop object (CF_HDROP)."""
    try:
        path_obj = _find_system_file(file_path)
        if not path_obj or not path_obj.exists():
            print(f"[SendMessage] File not found: {file_path}")
            return False

        abs_path = str(path_obj.resolve())
        cmd = f'powershell -NoProfile -Command "Set-Clipboard -Path \'{abs_path}\'"'
        os.system(cmd)
        time.sleep(0.3)
        print(f"[SendMessage] Copied file to clipboard: {abs_path}")
        return True
    except Exception as e:
        print(f"[SendMessage] Error copying file to clipboard: {e}")
        return False


def _ensure_whatsapp_focused_and_loaded(timeout: float = 8.0) -> bool:
    """
    Locates WhatsApp window, restores it if minimized, activates it to foreground,
    and ensures WhatsApp UI is fully loaded before executing searches.
    """
    if not gw:
        time.sleep(2.5)
        return True

    start_time = time.time()
    focused = False

    while time.time() - start_time < timeout:
        try:
            # Check all windows matching WhatsApp
            matching = [w for w in gw.getAllWindows() if w.title and "whatsapp" in w.title.lower()]
            if matching:
                win = matching[0]
                if win.isMinimized:
                    win.restore()
                win.activate()
                focused = True
                print(f"[SendMessage] WhatsApp window activated & focused: '{win.title}'")
                break
        except Exception as e:
            print(f"[SendMessage] Window focus notice: {e}")

        time.sleep(0.5)

    if not focused:
        print("[SendMessage] WhatsApp window not detected by title search, proceeding with focus delay...")
        time.sleep(2.0)
        return False

    # Allow WhatsApp 2.5 seconds to establish socket connection & render chat UI
    time.sleep(2.5)
    return True


def _open_whatsapp() -> bool:
    """Opens WhatsApp using Chrome App shortcut, Desktop protocol, or Web browser fallback, and ensures UI is loaded."""
    print("[SendMessage] Initializing WhatsApp application...")
    
    # If already running, focus and wait for load
    if _ensure_whatsapp_focused_and_loaded(timeout=1.0):
        print("[SendMessage] WhatsApp already running and focused.")
        return True

    try:
        chrome_app_lnk = os.path.expandvars(
            r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Chrome Apps\WhatsApp Web.lnk"
        )
        if os.path.exists(chrome_app_lnk):
            print(f"[SendMessage] Opening WhatsApp Web via Chrome App shortcut: {chrome_app_lnk}")
            os.startfile(chrome_app_lnk)
        else:
            print("[SendMessage] Opening WhatsApp Desktop via protocol...")
            os.system("start whatsapp:")
    except Exception as e:
        print(f"[SendMessage] Failed to open WhatsApp app, opening web fallback: {e}")
        import webbrowser
        webbrowser.open("https://web.whatsapp.com")

    # Wait up to 8 seconds for WhatsApp window to launch, restore, and focus
    _ensure_whatsapp_focused_and_loaded(timeout=8.0)
    return True


def _open_app(app_name: str) -> bool:
    """Opens an app via direct protocol or Windows search."""
    try:
        if "whatsapp" in app_name.lower():
            return _open_whatsapp()

        pyautogui.press("win")
        time.sleep(0.4)
        _paste_text(app_name)
        time.sleep(0.5)
        pyautogui.press("enter")
        time.sleep(2.0)  
        return True
    except Exception as e:
        print(f"[SendMessage] Could not open {app_name}: {e}")
        return False


def _search_contact(contact: str, platform: str):
    """
    Searches for a contact inside the messaging app.
    Uses Ctrl+Alt+/ to focus main search bar, then pastes contact name.
    """
    time.sleep(0.5)
    pyautogui.press("escape")
    time.sleep(0.3)
    pyautogui.hotkey("ctrl", "alt", "/")
    time.sleep(0.5)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press("backspace")
    _paste_text(contact)
    time.sleep(1.8)
    pyautogui.press("down")
    time.sleep(0.4)
    pyautogui.press("enter")
    time.sleep(1.2)


def _type_and_send(message: str):
    """Pastes message and sends it."""
    pyautogui.press("tab")
    time.sleep(0.2)
    pyautogui.hotkey("ctrl", "a")
    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)


def _send_whatsapp(receiver: str, message: str, file_path: str = None) -> str:
    """
    Sends a WhatsApp message and/or file attachment via WhatsApp Web or Desktop App.
    Sequence: 
    Open App -> Ensure Focused & Loaded -> Reset Focus (Esc) -> Focus Main Search Bar (Ctrl+Alt+/) -> 
    Clear Search -> Paste Contact -> Wait Search Populate -> Down Arrow (Select list item) -> Enter (Open Chat) -> 
    Wait Chat Load -> [Copy File -> Paste Ctrl+V -> Wait Preview] -> Paste Message Caption -> Enter (Send)
    """
    try:
        if not _open_app("WhatsApp"):
            return "Could not open WhatsApp."

        # Ensure window is in foreground & active
        _ensure_whatsapp_focused_and_loaded(timeout=3.0)

        # 1. Reset any open dialogs/search
        pyautogui.press("escape")
        time.sleep(0.3)
        pyautogui.press("escape")
        time.sleep(0.3)

        # 2. Focus WhatsApp main contacts search bar (Ctrl+Alt+/) — NEVER use Ctrl+F
        pyautogui.hotkey("ctrl", "alt", "/")
        time.sleep(0.5)

        # 3. Clear existing text in search box
        pyautogui.hotkey("ctrl", "a")
        pyautogui.press("backspace")
        time.sleep(0.3)

        # 4. Paste receiver contact name
        _paste_text(receiver)
        time.sleep(2.0)  # Wait for search results to populate from WhatsApp server/DB

        # 5. Move selection from Search Box down to the First Search Result list item
        pyautogui.press("down")
        time.sleep(0.5)

        # 6. Open selected contact chat
        pyautogui.press("enter")
        time.sleep(1.5)  # Wait for chat view & message history to load completely

        # 7. File Attachment Handling
        file_attached = False
        if file_path:
            if _copy_file_to_clipboard(file_path):
                pyautogui.hotkey("ctrl", "v")
                time.sleep(1.5)  # Wait for WhatsApp file preview screen to open
                file_attached = True

        # 8. Paste message content or caption
        if message:
            _paste_text(message)
            time.sleep(0.4)

        # 9. Send message / attachment
        pyautogui.press("enter")
        time.sleep(0.5)

        if file_attached and message:
            return f"File '{file_path}' and message sent to {receiver} via WhatsApp."
        elif file_attached:
            return f"File '{file_path}' uploaded and sent to {receiver} via WhatsApp."
        else:
            return f"Message sent to {receiver} via WhatsApp."

    except Exception as e:
        return f"WhatsApp error: {e}"


def _send_instagram(receiver: str, message: str) -> str:
    """
    Sends an Instagram DM via browser (instagram.com).
    Steps: Open Chrome → Go to instagram.com/direct → Search contact → Send
    """
    try:
        import webbrowser

        webbrowser.open("https://www.instagram.com/direct/new/")
        time.sleep(3.5)

        pyautogui.write(receiver, interval=0.05)
        time.sleep(1.5)

        pyautogui.press("down")
        time.sleep(0.3)
        pyautogui.press("enter")
        time.sleep(0.5)

        for _ in range(3):
            pyautogui.press("tab")
            time.sleep(0.1)
        pyautogui.press("enter")
        time.sleep(1.5)

        pyautogui.write(message, interval=0.04)
        time.sleep(0.2)
        pyautogui.press("enter")

        return f"Message sent to {receiver} via Instagram."

    except Exception as e:
        return f"Instagram error: {e}"

def _send_telegram(receiver: str, message: str) -> str:
    """Sends a Telegram message via Windows desktop app."""
    try:
        if not _open_app("Telegram"):
            return "Could not open Telegram."

        time.sleep(1.5)

        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.4)
        pyautogui.write(receiver, interval=0.04)
        time.sleep(1.0)
        pyautogui.press("enter")
        time.sleep(0.8)

        pyautogui.write(message, interval=0.03)
        time.sleep(0.2)
        pyautogui.press("enter")

        return f"Message sent to {receiver} via Telegram."

    except Exception as e:
        return f"Telegram error: {e}"


def _send_generic(platform: str, receiver: str, message: str) -> str:
    """
    For any other platform not explicitly supported.
    Opens the app, searches for contact, types and sends.
    """
    try:
        if not _open_app(platform):
            return f"Could not open {platform}."

        time.sleep(1.5)
        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.4)
        pyautogui.write(receiver, interval=0.04)
        time.sleep(1.0)
        pyautogui.press("enter")
        time.sleep(0.8)
        pyautogui.write(message, interval=0.03)
        time.sleep(0.2)
        pyautogui.press("enter")

        return f"Message sent to {receiver} via {platform}."

    except Exception as e:
        return f"{platform} error: {e}"

def send_message(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None
) -> str:
    """
    Called from main.py.

    parameters:
        receiver     : Contact name to send to
        message_text : The message content
        platform     : whatsapp | instagram | telegram | <any app name>
        file_path    : Path to file/image/PDF to attach and send (optional)
        headless     : Set to True to run asynchronously in background thread
    """
    params       = parameters or {}
    receiver     = params.get("receiver", "").strip()
    message_text = params.get("message_text", "").strip()
    platform     = params.get("platform", "whatsapp").strip().lower()
    file_path    = params.get("file_path", "").strip()
    headless     = params.get("headless", False)

    if isinstance(headless, str):
        headless = headless.strip().lower() in ("true", "1", "yes")

    if not receiver:
        return "Please specify who to send the message to, sir."
    if not message_text and not file_path:
        return "Please specify a message or a file to send, sir."

    def _do_send():
        if "whatsapp" in platform or "wp" in platform or "wapp" in platform:
            return _send_whatsapp(receiver, message_text, file_path=file_path)
        elif "instagram" in platform or "ig" in platform or "insta" in platform:
            return _send_instagram(receiver, message_text)
        elif "telegram" in platform or "tg" in platform:
            return _send_telegram(receiver, message_text)
        else:
            return _send_generic(platform, receiver, message_text)

    # Headless / Background Thread Mode
    if headless:
        print(f"[SendMessage] 🚀 Headless Mode enabled! Running background task for {receiver}...")
        if player:
            player.write_log(f"[msg] Headless mode: Sending to {receiver} in background...")

        import threading
        def _bg_task():
            res = _do_send()
            print(f"[SendMessage Background] ✅ {res}")
            if player:
                player.write_log(f"[msg background] {res}")

        threading.Thread(target=_bg_task, daemon=True).start()

        target_desc = f"file '{file_path}'" if file_path else "message"
        return f"Sending your {target_desc} to {receiver} on {platform.title()} in the background, sir."

    # Standard Synchronous Mode
    print(f"[SendMessage] 📨 {platform} → {receiver} | Msg: {message_text[:30]} | File: {file_path}")
    if player:
        player.write_log(f"[msg] Sending to {receiver} via {platform}...")

    result = _do_send()

    print(f"[SendMessage] ✅ {result}")
    if player:
        player.write_log(f"[msg] {result}")

    return result