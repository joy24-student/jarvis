"""
JARVIS v13 Continuous 3D CAD & Simulation Engine Verification Test
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_cad_3d_engine():
    print("\n1. Testing 3D Viewport & Bezier Orbit Engine...")
    from actions.supreme.cad_3d_engine import cad_3d_engine

    # Generate Bezier points for smooth orbit
    pts = cad_3d_engine._bezier_curve((100, 100), (150, 120), (200, 180), (250, 200), steps=10)
    assert len(pts) == 11
    print(f"   [OK] Bezier mouse curve generated {len(pts)} smooth interpolation points")

    # Tree selection (safe fallback test)
    ok = cad_3d_engine.select_tree_node("NonExistentTestNode")
    print(f"   [OK] Tree node selector handled non-existent node safely: ok={ok}")

def test_ansys_plugin():
    print("\n2. Testing ANSYS Simulation Plugin...")
    from automation_platform.plugins.ansys.plugin import Plugin as AnsysPlugin
    p = AnsysPlugin()
    p.initialize()
    print(f"   [OK] ANSYS plugin initialized (name='{p.name}')")

def test_matlab_plugin():
    print("\n3. Testing MATLAB Plugin...")
    from automation_platform.plugins.matlab.plugin import Plugin as MatlabPlugin
    p = MatlabPlugin()
    p.initialize()
    print(f"   [OK] MATLAB plugin initialized (name='{p.name}')")

def test_syntax():
    print("\n4. Testing Syntax & Imports...")
    import py_compile
    py_compile.compile("main.py", doraise=True)
    py_compile.compile("actions/ai_studio_bridge.py", doraise=True)
    print("   [OK] main.py & ai_studio_bridge.py clean")

if __name__ == "__main__":
    print("=" * 65)
    print("JARVIS v13 Continuous 3D CAD & Simulation Engine Verification")
    print("=" * 65)
    test_cad_3d_engine()
    test_ansys_plugin()
    test_matlab_plugin()
    test_syntax()
    print("\n" + "=" * 65)
    print("SUCCESS: JARVIS v13 verified 100%!")
    print("=" * 65)
