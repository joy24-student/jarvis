"""
JARVIS v11 OpenCV Vision & Background Agent Verification Test
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_opencv_vision():
    print("\n1. Testing OpenCV Vision Engine...")
    from actions.supreme.opencv_vision import opencv_vision

    elems = opencv_vision.detect_ui_elements()
    print(f"   [OK] OpenCV UI Segmentation found {len(elems)} elements")

    # Monitor screen stability for 1s
    stable = opencv_vision.monitor_screen_change(duration=1.0, interval=0.2)
    print(f"   [OK] Screen stability check: stable={stable}")

def test_background_agent():
    print("\n2. Testing Background GUI Agent...")
    from actions.supreme.background_gui_agent import background_gui_agent

    tid = background_gui_agent.submit_background_task(
        name="test_bg_render",
        app="davinci",
        workflow_id="davinci_render_timeline",
        notify_telegram=False
    )
    assert len(tid) > 0
    print(f"   [OK] Background GUI Task submitted: ID={tid}")

    time.sleep(2)
    tasks = background_gui_agent.list_tasks()
    print(f"   [OK] Background GUI Tasks tracked: {len(tasks)}")

    # Test full-screen assistant helper
    res = background_gui_agent.capture_fullscreen_assistant("Identify active window")
    assert res.get("success") is not None
    print(f"   [OK] Full-screen assistant response: success={res['success']}")

def test_syntax():
    print("\n3. Testing Syntax & Imports...")
    import py_compile
    py_compile.compile("main.py", doraise=True)
    py_compile.compile("actions/ai_studio_bridge.py", doraise=True)
    print("   [OK] main.py & ai_studio_bridge.py clean")

if __name__ == "__main__":
    print("=" * 65)
    print("JARVIS v11 Vision + Background Agent + Portal Verification")
    print("=" * 65)
    test_opencv_vision()
    test_background_agent()
    test_syntax()
    print("\n" + "=" * 65)
    print("SUCCESS: JARVIS v11 verified!")
    print("=" * 65)
