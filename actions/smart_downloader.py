# actions/smart_downloader.py
# Smart Download Engine v2.1 — logos, bulk image search, stickers, direct URL, any file.
# Multi-search backends: Bing Images (Primary) → Openverse → Wikimedia → Known Logos → LoremFlickr

import os
import re
import json
import time
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

DESKTOP   = Path.home() / "Desktop"
DOWNLOADS = Path.home() / "Downloads"

LAST_DOWNLOADED_PATH: Path | None = None
LAST_DOWNLOADED_FILES: list[Path] = []

def get_last_downloaded_path() -> Path | None:
    global LAST_DOWNLOADED_PATH
    if LAST_DOWNLOADED_PATH and LAST_DOWNLOADED_PATH.exists():
        return LAST_DOWNLOADED_PATH
    return None

def get_last_downloaded_files() -> list[Path]:
    global LAST_DOWNLOADED_FILES
    return [p for p in LAST_DOWNLOADED_FILES if p.exists()]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# ── Well-known brand logos (direct CDN URLs, instant download) ───────────────
KNOWN_LOGOS = {
    "google":     "https://www.google.com/images/branding/googlelogo/2x/googlelogo_color_272x92dp.png",
    "youtube":    "https://upload.wikimedia.org/wikipedia/commons/thumb/0/09/YouTube_full-color_icon_%282017%29.svg/320px-YouTube_full-color_icon_%282017%29.svg.png",
    "facebook":   "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b9/About_Facebook_circle.png/480px-About_Facebook_circle.png",
    "twitter":    "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6f/Logo_of_Twitter.svg/300px-Logo_of_Twitter.svg.png",
    "x":          "https://upload.wikimedia.org/wikipedia/commons/thumb/5/57/X_logo_2023_%28white%29.png/240px-X_logo_2023_%28white%29.png",
    "instagram":  "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e7/Instagram_logo_2016.svg/240px-Instagram_logo_2016.svg.png",
    "whatsapp":   "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6b/WhatsApp.svg/240px-WhatsApp.svg.png",
    "github":     "https://github.githubassets.com/images/modules/logos_page/GitHub-Mark.png",
    "microsoft":  "https://upload.wikimedia.org/wikipedia/commons/thumb/4/44/Microsoft_logo.svg/320px-Microsoft_logo.svg.png",
    "apple":      "https://upload.wikimedia.org/wikipedia/commons/thumb/f/fa/Apple_logo_black.svg/195px-Apple_logo_black.svg.png",
    "amazon":     "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a9/Amazon_logo.svg/320px-Amazon_logo.svg.png",
    "netflix":    "https://upload.wikimedia.org/wikipedia/commons/thumb/0/08/Netflix_2015_logo.svg/320px-Netflix_2015_logo.svg.png",
    "spotify":    "https://upload.wikimedia.org/wikipedia/commons/thumb/1/19/Spotify_logo_without_text.svg/168px-Spotify_logo_without_text.svg.png",
    "discord":    "https://assets-global.website-files.com/6257adef93867e50d84d30e2/636e0a6a49cf127bf92de1e2_icon_clyde_blurple_RGB.png",
    "python":     "https://www.python.org/static/community_logos/python-logo-master-v3-TM-flattened.png",
    "openai":     "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4d/OpenAI_Logo.svg/320px-OpenAI_Logo.svg.png",
    "wikipedia":  "https://upload.wikimedia.org/wikipedia/commons/thumb/8/80/Wikipedia-logo-v2.svg/200px-Wikipedia-logo-v2.svg.png",
    "chrome":     "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e1/Google_Chrome_icon_%28February_2022%29.svg/240px-Google_Chrome_icon_%28February_2022%29.svg.png",
    "firefox":    "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a0/Firefox_logo%2C_2019.svg/240px-Firefox_logo%2C_2019.svg.png",
    "telegram":   "https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Telegram_2019_Logo.svg/240px-Telegram_2019_Logo.svg.png",
    "tiktok":     "https://upload.wikimedia.org/wikipedia/en/thumb/a/a9/TikTok_logo.svg/320px-TikTok_logo.svg.png",
    "linkedin":   "https://upload.wikimedia.org/wikipedia/commons/thumb/c/ca/LinkedIn_logo_initials.png/240px-LinkedIn_logo_initials.png",
    "snapchat":   "https://upload.wikimedia.org/wikipedia/en/thumb/a/ad/Snapchatghost.svg/240px-Snapchatghost.svg.png",
    "uber":       "https://upload.wikimedia.org/wikipedia/commons/thumb/5/58/Uber_logo_2018.svg/320px-Uber_logo_2018.svg.png",
    "airbnb":     "https://upload.wikimedia.org/wikipedia/commons/thumb/6/69/Airbnb_Logo_B%C3%A9lo.svg/320px-Airbnb_Logo_B%C3%A9lo.svg.png",
    "nasa":       "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e5/NASA_logo.svg/300px-NASA_logo.svg.png",
    "reddit":     "https://upload.wikimedia.org/wikipedia/en/thumb/5/58/Reddit_logo_new.svg/320px-Reddit_logo_new.svg.png",
}


# ── Utilities ─────────────────────────────────────────────────────────────────

def _sanitize_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', '_', name)
    return name.strip().replace(' ', '_') or "download"


def _resolve_folder(folder: str) -> Path:
    f = (folder or "desktop").strip().lower()
    if f == "desktop":                 return DESKTOP
    if f in ("downloads", "download"): return DOWNLOADS
    if f in ("documents", "docs"):     return Path.home() / "Documents"
    return Path(folder).expanduser()


def _get_ext_from_url(url: str, default: str = ".png") -> str:
    path = urllib.parse.urlparse(url).path
    ext  = Path(path).suffix.lower()
    return ext if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp",
                          ".svg", ".pdf", ".mp4", ".zip", ".mp3", ".ico") else default


def _fetch_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _save_bytes(data: bytes, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)


# ── Single URL download ───────────────────────────────────────────────────────

def download_from_url(url: str, filename: str = "", folder: str = "desktop") -> dict:
    dest_dir = _resolve_folder(folder)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if not filename:
        url_path = urllib.parse.urlparse(url).path
        filename = Path(url_path).name or "download"
        if not Path(filename).suffix:
            filename += _get_ext_from_url(url)

    safe = _sanitize_filename(filename)
    if Path(filename).suffix and not Path(safe).suffix:
        safe += Path(filename).suffix

    dest = dest_dir / safe
    if dest.exists():
        stem, ext = dest.stem, dest.suffix
        for i in range(1, 100):
            dest = dest_dir / f"{stem}_{i}{ext}"
            if not dest.exists():
                break

    try:
        data = _fetch_bytes(url)
        _save_bytes(data, dest)
        size_kb = len(data) / 1024
        global LAST_DOWNLOADED_PATH, LAST_DOWNLOADED_FILES
        LAST_DOWNLOADED_PATH = dest
        LAST_DOWNLOADED_FILES = [dest]
        return {"success": True, "path": str(dest),
                "message": f"Downloaded '{dest.name}' ({size_kb:.1f} KB) to {dest_dir.name}/"}
    except Exception as e:
        return {"success": False, "path": "", "message": f"Download failed: {e}"}


# ── Search Backend 1: Bing Image Search (Fast & Reliable) ───────────────────

def _bing_image_search(query: str, max_results: int = 15) -> list:
    """Returns direct image URLs from Bing Image search."""
    urls = []
    try:
        bing_url = f"https://www.bing.com/images/search?q={urllib.parse.quote(query)}&form=HDRSC2"
        html = _fetch_bytes(bing_url, timeout=12).decode("utf-8", errors="ignore")
        murls = re.findall(r'murl&quot;:&quot;(https?://[^&]+)&quot;', html) or re.findall(r'"murl":"(https?://[^"]+)"', html)
        for u in murls:
            u_clean = u.replace("\\/", "/")
            if any(u_clean.lower().endswith(e) for e in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"]):
                urls.append(u_clean)
                if len(urls) >= max_results:
                    break
    except Exception:
        pass
    return urls


# ── Search Backend 2: Openverse API Search ───────────────────────────────────

def _openverse_image_urls(query: str, max_results: int = 10) -> list:
    """Searches Openverse free image catalog."""
    urls = []
    try:
        api = f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(query)}"
        data = json.loads(_fetch_bytes(api, timeout=10).decode("utf-8", errors="ignore"))
        for item in data.get("results", [])[:max_results]:
            u = item.get("url", "")
            if u:
                urls.append(u)
    except Exception:
        pass
    return urls


# ── Search Backend 3: Wikimedia Commons API Search ───────────────────────────

def _wikimedia_image_urls(query: str, count: int = 5) -> list:
    urls = []
    try:
        api = (
            f"https://commons.wikimedia.org/w/api.php?action=query"
            f"&generator=search&gsrnamespace=6&gsrsearch={urllib.parse.quote(query)}"
            f"&gsrlimit={count}&prop=imageinfo&iiprop=url&format=json"
        )
        data = json.loads(_fetch_bytes(api, timeout=10).decode("utf-8", errors="ignore"))
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            ii = page.get("imageinfo", [{}])
            url = ii[0].get("url", "") if ii else ""
            if url and any(url.lower().endswith(e) for e in [".jpg", ".jpeg", ".png", ".gif", ".webp"]):
                urls.append(url)
    except Exception:
        pass
    return urls


# ── Search Backend 4: LoremFlickr (Guaranteed Fallback) ─────────────────────

def _loremflickr_urls(keyword: str, count: int, width: int = 640, height: int = 480) -> list:
    kw = urllib.parse.quote_plus(keyword.replace(" ", ","))
    return [
        f"https://loremflickr.com/{width}/{height}/{kw}?random={i+1}"
        for i in range(count)
    ]


# ── Bulk Image Downloader ────────────────────────────────────────────────────

def bulk_download_images(query: str, count: int = 5, folder: str = "desktop") -> str:
    """
    Downloads `count` images matching `query` to a subfolder on Desktop/Downloads.
    Multi-backend chain: Bing → Openverse → Wikimedia → LoremFlickr.
    """
    dest_root = _resolve_folder(folder)
    safe_q    = _sanitize_filename(query)
    dest_dir  = dest_root / safe_q
    dest_dir.mkdir(parents=True, exist_ok=True)

    downloaded = []
    tried_urls = set()

    def _try_download(url: str, idx: int) -> bool:
        if url in tried_urls:
            return False
        tried_urls.add(url)
        ext  = _get_ext_from_url(url, ".jpg")
        name = f"{safe_q}_{idx+1:02d}{ext}"
        dest = dest_dir / name
        try:
            data = _fetch_bytes(url, timeout=12)
            if len(data) < 1000:
                return False
            _save_bytes(data, dest)
            downloaded.append(dest.name)
            return True
        except Exception:
            return False

    # 1. Bing Images
    bing_urls = _bing_image_search(query, max_results=count * 3)
    for url in bing_urls:
        if len(downloaded) >= count:
            break
        _try_download(url, len(downloaded))

    # 2. Openverse
    if len(downloaded) < count:
        ov_urls = _openverse_image_urls(query, max_results=count * 2)
        for url in ov_urls:
            if len(downloaded) >= count:
                break
            _try_download(url, len(downloaded))

    # 3. Wikimedia
    if len(downloaded) < count:
        wiki_urls = _wikimedia_image_urls(query, count=count * 2)
        for url in wiki_urls:
            if len(downloaded) >= count:
                break
            _try_download(url, len(downloaded))

    # 4. LoremFlickr
    if len(downloaded) < count:
        needed  = count - len(downloaded)
        lf_urls = _loremflickr_urls(query, needed)
        for url in lf_urls:
            if len(downloaded) >= count:
                break
            _try_download(url, len(downloaded))
            time.sleep(0.3)

    n = len(downloaded)
    if n == 0:
        return f"Sir, I could not download any images for '{query}'."

    global LAST_DOWNLOADED_PATH, LAST_DOWNLOADED_FILES
    LAST_DOWNLOADED_PATH = dest_dir
    LAST_DOWNLOADED_FILES = [dest_dir / f for f in downloaded]

    summary = "\n".join(f"  - {f}" for f in downloaded)
    return f"Downloaded {n}/{count} '{query}' image(s) to {dest_dir.name}/ on {dest_root.name}/:\n{summary}"


# ── Logo Downloader ───────────────────────────────────────────────────────────

def search_and_download_logo(query: str, folder: str = "desktop") -> dict:
    q_lower = query.lower().strip()
    clean_q = re.sub(r'\b(logo|icon|image|img|picture|photo|brand|sticker)\b', '', q_lower).strip()

    # Known logos
    for brand, url in KNOWN_LOGOS.items():
        if brand in clean_q or clean_q in brand:
            filename = f"{brand}_logo{_get_ext_from_url(url, '.png')}"
            result   = download_from_url(url, filename, folder)
            if result["success"]:
                return result

    # Bing Images for logo
    bing_urls = _bing_image_search(f"{query} logo transparent png", max_results=10)
    for url in bing_urls:
        name   = f"{_sanitize_filename(query)}_logo{_get_ext_from_url(url, '.png')}"
        result = download_from_url(url, name, folder)
        if result["success"]:
            return result

    # Wikipedia thumbnail
    try:
        api  = f"https://en.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(clean_q or query)}&prop=pageimages&format=json&pithumbsize=400"
        data = json.loads(_fetch_bytes(api, timeout=10).decode())
        for page in data.get("query", {}).get("pages", {}).values():
            thumb = page.get("thumbnail", {}).get("source", "")
            if thumb:
                name   = f"{_sanitize_filename(query)}_logo{_get_ext_from_url(thumb, '.png')}"
                result = download_from_url(thumb, name, folder)
                if result["success"]:
                    return result
    except Exception:
        pass

    return {"success": False, "path": "", "message": f"Could not find a logo for '{query}'."}


# ── Sticker Downloader ────────────────────────────────────────────────────────

def download_sticker(query: str, count: int = 1, folder: str = "desktop") -> str:
    """
    Downloads sticker / clipart images (PNG preferred).
    """
    clean_q       = re.sub(r'\bsticker\b', '', query, flags=re.IGNORECASE).strip()
    sticker_query = f"{clean_q or query} sticker PNG"
    dest_root     = _resolve_folder(folder)
    safe_q        = _sanitize_filename(f"{clean_q or query}_sticker")
    dest_dir      = dest_root / safe_q if count > 1 else dest_root
    dest_dir.mkdir(parents=True, exist_ok=True)

    downloaded = []
    tried      = set()

    # 1. Bing Images (best for stickers/PNGs)
    bing_urls = _bing_image_search(sticker_query, max_results=count * 5)
    for url in bing_urls:
        if len(downloaded) >= count:
            break
        if url in tried:
            continue
        tried.add(url)
        ext  = _get_ext_from_url(url, ".png")
        idx  = len(downloaded)
        name = f"{safe_q}_{idx+1:02d}{ext}" if count > 1 else f"{safe_q}{ext}"
        dest = dest_dir / name
        try:
            data = _fetch_bytes(url, timeout=12)
            if len(data) < 500:
                continue
            _save_bytes(data, dest)
            downloaded.append(dest.name)
        except Exception:
            continue

    # 2. Wikimedia Commons fallback
    if len(downloaded) < count:
        wiki_urls = _wikimedia_image_urls(f"{clean_q or query} sticker", count * 3)
        for url in wiki_urls:
            if len(downloaded) >= count:
                break
            if url in tried:
                continue
            tried.add(url)
            ext  = _get_ext_from_url(url, ".png")
            idx  = len(downloaded)
            name = f"{safe_q}_{idx+1:02d}{ext}" if count > 1 else f"{safe_q}{ext}"
            dest = dest_dir / name
            try:
                data = _fetch_bytes(url, timeout=12)
                if len(data) < 500:
                    continue
                _save_bytes(data, dest)
                downloaded.append(dest.name)
            except Exception:
                continue

    n = len(downloaded)
    if n == 0:
        return f"Sir, I could not find stickers for '{query}'."

    global LAST_DOWNLOADED_PATH, LAST_DOWNLOADED_FILES
    LAST_DOWNLOADED_PATH = dest_dir
    LAST_DOWNLOADED_FILES = [dest_dir / f for f in downloaded]

    loc = f"{dest_dir.name}/ on {dest_root.name}/" if count > 1 else f"{dest_root.name}/"
    return f"Downloaded {n} '{query}' sticker(s) to {loc}:\n" + "\n".join(f"  - {f}" for f in downloaded)


# ── Main Entry Point ──────────────────────────────────────────────────────────

def smart_download(
    query:     str = "",
    url:       str = "",
    filename:  str = "",
    folder:    str = "desktop",
    type_hint: str = "auto",
    count:     int = 1,
) -> str:
    count = max(1, int(count or 1))

    if url:
        result = download_from_url(url, filename, folder)
        return result.get("message", "Download complete.")

    q_lower = query.lower()

    if type_hint == "sticker" or "sticker" in q_lower:
        return download_sticker(query, count=count, folder=folder)

    if type_hint == "logo" or ("logo" in q_lower or "icon" in q_lower):
        result = search_and_download_logo(query, folder)
        return result.get("message", "Done.")

    if count > 1 or any(w in q_lower for w in ("image", "photo", "picture", "wallpaper", "flower", "nature")):
        return bulk_download_images(query, count=count, folder=folder)

    # Single search fallback
    result = search_and_download_logo(query, folder)
    if result["success"]:
        return result["message"]
    return bulk_download_images(query, count=1, folder=folder)
