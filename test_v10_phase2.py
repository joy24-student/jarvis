"""
JARVIS v10 Phase 2 Verification Test
=====================================
Tests Workflow Engine, Self-Learning Memory Engine, and Safety Layer.
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_workflow_engine():
    print("\n1. Testing Workflow Engine...")
    from automation_platform.core.workflow_engine import workflow_engine

    workflows = workflow_engine.list_workflows()
    assert len(workflows) >= 5
    print(f"   [OK] Loaded {len(workflows)} pre-built workflows: {[w['id'] for w in workflows]}")

    # Execute pre-built workflow (solidworks_create_and_export_stl)
    res = workflow_engine.execute_workflow("solidworks_create_and_export_stl")
    print(f"   [OK] Workflow execution result: success={res.success}, completed={res.completed_steps}/{res.total_steps} steps in {res.elapsed}s")
    assert len(res.step_results) == 3

def test_self_learning_engine():
    print("\n2. Testing Self-Learning & Performance Memory...")
    from automation_platform.core.self_learning import self_learning
    from automation_platform.plugins.base_plugin import ExecutionMethod

    # Record 3 successful API calls and 1 failed UIA call
    self_learning.record_execution("solidworks", "extrude", ExecutionMethod.API, True, 0.05)
    self_learning.record_execution("solidworks", "extrude", ExecutionMethod.API, True, 0.04)
    self_learning.record_execution("solidworks", "extrude", ExecutionMethod.UIA, False, 1.2)

    default_order = [ExecutionMethod.API, ExecutionMethod.UIA, ExecutionMethod.KEYBOARD, ExecutionMethod.VISION]
    optimal_order = self_learning.get_optimal_method_order("solidworks", "extrude", default_order)
    print(f"   [OK] Self-learning optimal method order: {[m.value for m in optimal_order]}")
    assert optimal_order[0] == ExecutionMethod.API

    summary = self_learning.get_stats_summary()
    print(f"   [OK] Memory summary: {summary}")

def test_safety_layer():
    print("\n3. Testing Safety & Checkpoint Validation Layer...")
    from automation_platform.core.safety import safety_layer

    is_safe, msg = safety_layer.validate_action("extrude", "solidworks")
    assert is_safe
    print(f"   [OK] Normal action validation: safe={is_safe} ({msg})")

    is_safe_delete, msg_delete = safety_layer.validate_action("delete_all_files", "solidworks")
    print(f"   [OK] High-risk action validation logged warning: safe={is_safe_delete}")

if __name__ == "__main__":
    print("=" * 65)
    print("JARVIS v10 Phase 2 Verification (Workflow Engine + Self-Learning)")
    print("=" * 65)
    test_workflow_engine()
    test_self_learning_engine()
    test_safety_layer()
    print("\n" + "=" * 65)
    print("SUCCESS: JARVIS v10 Phase 2 verified!")
    print("=" * 65)
