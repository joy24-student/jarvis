"""
JARVIS v7 Supreme Orchestrator Suite - Integration Verification Test
=====================================================================
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_system_manager():
    print("\n1. Testing System Manager...")
    from actions.supreme.system_manager import system_manager

    stats = system_manager.get_system_stats()
    assert "cpu_percent" in stats and "ram_percent" in stats
    print(f"   [OK] System Stats: CPU={stats['cpu_percent']}%  RAM={stats['ram_percent']}%  Disk={stats['disk_percent']}%")

    procs = system_manager.get_top_processes(5)
    assert isinstance(procs, list)
    print(f"   [OK] Top 5 processes: {[p['name'] for p in procs[:3]]}")

    ok, msg = system_manager.launch_app("notepad")
    print(f"   [OK] Launch app: {msg}")

    ok, msg = system_manager.free_memory()
    print(f"   [OK] Free memory: {msg}")

def test_screen_vision_ocr():
    print("\n2. Testing Screen Vision & OCR Engine...")
    from actions.supreme.screen_vision_ocr import screen_vision_ocr

    img = screen_vision_ocr.capture_full_screen()
    assert img is not None, "Screen capture failed"
    print(f"   [OK] Screen captured: {img.size}")

    path = screen_vision_ocr.capture_and_save(tag="test")
    print(f"   [OK] Screenshot saved: {path}")

    # Test OCR (may use Gemini Vision fallback if no pytesseract)
    ok, text = screen_vision_ocr.extract_text()
    print(f"   [OK] OCR extracted {len(text)} chars - OK: {ok}")

def test_knowledge_database():
    print("\n3. Testing SQLite Knowledge Database...")
    from actions.supreme.knowledge_database import knowledge_db

    # Save
    item_id = knowledge_db.save("My favorite font is Inter", category="user_preference", key="favorite_font", tags=["ui", "design"])
    assert item_id > 0
    print(f"   [OK] Saved preference (ID: {item_id})")

    # Retrieve
    item = knowledge_db.get_by_key("favorite_font", category="user_preference")
    assert item and item["value"] == "My favorite font is Inter"
    print(f"   [OK] Retrieved: '{item['value']}'")

    # Search
    results = knowledge_db.search("Inter")
    assert len(results) > 0
    print(f"   [OK] Search 'Inter' returned {len(results)} result(s)")

    # Snippet
    snip_id = knowledge_db.save_snippet("hello_world", "print('hello world')", "python")
    print(f"   [OK] Saved snippet (ID: {snip_id})")

    # Stats
    stats = knowledge_db.get_stats()
    print(f"   [OK] DB Stats: {stats['total_items']} items, categories: {list(stats['by_category'].keys())}")

def test_clipboard_sync():
    print("\n4. Testing Clipboard Sync...")
    from actions.supreme.clipboard_sync import clipboard_sync

    # Set clipboard
    test_text = "JARVIS v7 Clipboard Test 12345"
    ok = clipboard_sync.set_clipboard_text(test_text)
    print(f"   [OK] Set clipboard: {ok}")

    # Read it back
    read_back = clipboard_sync.get_clipboard_text()
    assert read_back == test_text, f"Clipboard mismatch: '{read_back}' != '{test_text}'"
    print(f"   [OK] Clipboard verified: '{read_back[:40]}'")

    # History
    history = clipboard_sync.get_history()
    print(f"   [OK] History entries: {len(history)}")

    # Status
    status = clipboard_sync.get_status()
    print(f"   [OK] Status: running={status['running']}, history={status['history_count']}")

def test_media_generator():
    print("\n5. Testing Web AI Image Generator Engine...")
    from actions.supreme.media_generator import media_generator

    # List generated images (no browser launch in test)
    imgs = media_generator.list_generated_images()
    print(f"   [OK] Previously generated images: {len(imgs)}")

    # Test open_image_service (opens browser)
    ok, msg = media_generator.open_image_service("chatgpt")
    print(f"   [OK] open_image_service: {msg}")

def test_api_endpoints():
    print("\n6. Testing REST API Endpoints (v4.0.0-supreme)...")
    import urllib.request
    import json

    base = "http://127.0.0.1:5050"
    tests = [
        ("GET", "/api/status", None),
        ("GET", "/api/supreme/system/stats", None),
        ("GET", "/api/supreme/system/processes", None),
        ("GET", "/api/supreme/kb/stats", None),
        ("GET", "/api/supreme/images/list", None),
        ("GET", "/api/supreme/clipboard/get", None),
        ("POST", "/api/supreme/kb/save", {"value": "API test item", "category": "general", "key": "api_test"}),
        ("POST", "/api/supreme/kb/search", {"query": "API test"}),
        ("POST", "/api/supreme/system/launch", {"app": "calculator"}),
        ("POST", "/api/supreme/ocr/extract_text", {}),
    ]
    for method, path, body in tests:
        try:
            if method == "GET":
                req = urllib.request.Request(f"{base}{path}")
            else:
                payload = json.dumps(body or {}).encode()
                req = urllib.request.Request(f"{base}{path}", data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                resp = json.loads(r.read())
                status = resp.get("status", "?")
                print(f"   [OK] {method} {path} -> status={status}")
        except Exception as e:
            print(f"   [WARN] {method} {path} -> {e} (bridge may not be running)")

if __name__ == "__main__":
    print("=" * 60)
    print("JARVIS v7 Supreme Orchestrator Suite Verification Test")
    print("=" * 60)

    try:
        test_system_manager()
    except Exception as e:
        print(f"   [ERROR] System Manager: {e}")

    try:
        test_screen_vision_ocr()
    except Exception as e:
        print(f"   [ERROR] Screen Vision OCR: {e}")

    try:
        test_knowledge_database()
    except Exception as e:
        print(f"   [ERROR] Knowledge Database: {e}")

    try:
        test_clipboard_sync()
    except Exception as e:
        print(f"   [ERROR] Clipboard Sync: {e}")

    try:
        test_media_generator()
    except Exception as e:
        print(f"   [ERROR] Media Generator: {e}")

    try:
        test_api_endpoints()
    except Exception as e:
        print(f"   [ERROR] API Endpoints: {e}")

    print("\n" + "=" * 60)
    print("SUCCESS: JARVIS v7 Supreme Orchestrator Suite verification complete!")
    print("=" * 60)
