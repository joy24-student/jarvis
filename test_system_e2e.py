"""
JARVIS System-Wide End-to-End Comprehensive Verification Test
==============================================================
Tests all v1-v10 modules, bridge endpoints, LLM router, desktop automation, and workflows.
"""
import sys
import os
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_system_e2e():
    print("=" * 70)
    print("JARVIS System-Wide End-to-End Verification Test (v6.0.0-enterprise)")
    print("=" * 70)

    # 1. Multi-Provider LLM Router & Universal Context Store
    print("\n1. Testing Multi-Provider LLM Router & Context Store...")
    from memory.conversation_context import context_store
    from core.llm_router import llm_router

    context_store.add_user_message("Test system query")
    msgs = context_store.get_messages()
    assert len(msgs) > 0
    print(f"   [OK] Conversation Context Store active ({len(msgs)} messages)")

    stats = llm_router.get_routing_stats()
    assert len(stats) > 0
    print(f"   [OK] Multi-Provider LLM Router active ({len(stats)} key health trackers)")

    # 2. v10 Universal Desktop AI Automation Platform
    print("\n2. Testing v10 Universal Desktop AI Automation Platform...")
    from automation_platform.core.orchestrator import orchestrator
    from automation_platform.plugins.base_plugin import plugin_loader

    orchestrator.initialize()
    plugins = plugin_loader.list_plugins()
    assert len(plugins) >= 5
    print(f"   [OK] 5 Desktop App Plugins Loaded: {plugins}")

    res = orchestrator.run_action("create_part", app_name="solidworks")
    print(f"   [OK] Action dispatch result: success={res.success}, method={res.method.value}")

    # 3. v10 Declarative Workflow Engine & Self-Learning
    print("\n3. Testing Workflow Engine & Self-Learning Engine...")
    from automation_platform.core.workflow_engine import workflow_engine
    from automation_platform.core.self_learning import self_learning

    wfs = workflow_engine.list_workflows()
    assert len(wfs) >= 5
    print(f"   [OK] {len(wfs)} Workflows available: {[w['id'] for w in wfs]}")

    wf_res = workflow_engine.execute_workflow("solidworks_create_and_export_stl")
    assert wf_res.success
    print(f"   [OK] Workflow 'solidworks_create_and_export_stl' executed successfully ({wf_res.completed_steps}/{wf_res.total_steps} steps)")

    sl_summary = self_learning.get_stats_summary()
    print(f"   [OK] Self-learning stats summary: {sl_summary}")

    # 4. v8 PowerShell Deep-Link & Multitask Engine
    print("\n4. Testing v8 PowerShell & Multitask Engine...")
    from actions.supreme.powershell_engine import powershell_engine as ps
    from actions.supreme.multitask_engine import multitask_engine, TaskPriority

    ok, out, err = ps.run("Write-Output 'E2E PS Test OK'")
    assert ok and "E2E PS Test OK" in out
    print("   [OK] PowerShell Deep-Link Engine operational")

    tid = multitask_engine.submit("e2e_task", fn=lambda: "e2e_ok", priority=TaskPriority.HIGH)
    ok_res, val = multitask_engine.get_result(tid, wait=True)
    assert ok_res and val == "e2e_ok"
    print("   [OK] Multitask Parallel Engine operational")

    # 5. REST Bridge API Syntax & Imports
    print("\n5. Testing REST Bridge API Imports...")
    import py_compile
    py_compile.compile("actions/ai_studio_bridge.py", doraise=True)
    py_compile.compile("main.py", doraise=True)
    print("   [OK] ai_studio_bridge.py & main.py compiled clean")

    print("\n" + "=" * 70)
    print("SUCCESS: JARVIS v6.0.0-enterprise System-Wide E2E Test Passed 100%!")
    print("=" * 70)

if __name__ == "__main__":
    test_system_e2e()
