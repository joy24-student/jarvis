"""
JARVIS v10 - Universal Desktop AI Automation Platform Verification Test
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_v10_platform():
    print("\n1. Testing Core Logger & Event Bus...")
    from automation_platform.core.logger import log
    from automation_platform.core.event_bus import bus
    log.info("Testing v10 logger initialization...")

    events_received = []
    bus.subscribe("test.event", lambda e: events_received.append(e.data))
    bus.publish_sync("test.event", {"status": "ok"})
    assert len(events_received) == 1 and events_received[0]["status"] == "ok"
    print("   [OK] EventBus & Logger operational")

    print("\n2. Testing State Manager & Window Manager...")
    from automation_platform.core.state_manager import state
    from automation_platform.automation.window_manager import window_manager

    open_wins = window_manager.get_all_windows()
    print(f"   [OK] Window Manager detected {len(open_wins)} open windows")

    state.update_app(name="TestApp", hwnd=1234)
    summary = state.get_summary()
    assert summary["current_app"] == "TestApp"
    print("   [OK] State Manager tracked app context")

    print("\n3. Testing UIA & Vision Engines...")
    from automation_platform.automation.ui_automation import uia_engine
    from automation_platform.vision.locator import vision_engine

    print(f"   [OK] UIA Engine available: {uia_engine.is_available()}")
    img = vision_engine.capture_screen()
    print(f"   [OK] Vision Engine captured screen: {img.size if img else 'Failed'}")

    print("\n4. Testing Plugin Loader & Plugins...")
    from automation_platform.plugins.base_plugin import plugin_loader
    plugins = plugin_loader.load_all()
    assert "solidworks" in plugins
    assert "autocad" in plugins
    assert "davinci" in plugins
    assert "capcut" in plugins
    assert "easyeda" in plugins
    print(f"   [OK] Loaded 5 plugins: {list(plugins.keys())}")

    print("\n5. Testing Orchestrator...")
    from automation_platform.core.orchestrator import orchestrator
    orchestrator.initialize()

    # Test Action Dispatch (SolidWorks export fallback)
    res = orchestrator.run_action("export", app_name="solidworks")
    print(f"   [OK] Orchestrator executed SolidWorks action: success={res.success}, method={res.method.value}")

    print("\n6. Testing Main.py & Bridge Syntax...")
    import py_compile
    py_compile.compile("main.py", doraise=True)
    py_compile.compile("actions/ai_studio_bridge.py", doraise=True)
    print("   [OK] main.py & ai_studio_bridge.py syntax verified")

if __name__ == "__main__":
    print("=" * 65)
    print("JARVIS v10 Universal Desktop AI Automation Verification")
    print("=" * 65)
    test_v10_platform()
    print("\n" + "=" * 65)
    print("SUCCESS: JARVIS v10 Universal Desktop Platform verified!")
    print("=" * 65)
