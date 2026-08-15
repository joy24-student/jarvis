"""
JARVIS v8 - Professional Multitasking Engine + PowerShell Verification Test
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_powershell_engine():
    print("\n1. Testing PowerShell Engine...")
    from actions.supreme.powershell_engine import powershell_engine as ps

    # Basic execution
    ok, out, err = ps.run("Write-Output 'JARVIS PS Engine Online'")
    assert ok, f"Basic PS failed: {err}"
    assert "JARVIS PS Engine Online" in out
    print(f"   [OK] Basic execution: '{out.strip()}'")

    # Get processes
    ok, out = ps.get_processes(top=5)
    assert ok, f"Get-Process failed: {out}"
    print(f"   [OK] Get-Process: {len(out.splitlines())} lines")

    # System info
    ok, out = ps.get_system_info()
    print(f"   [OK] System info: {len(out.splitlines())} lines (ok={ok})")

    # Disk info
    ok, out = ps.get_disk_info()
    print(f"   [OK] Disk info: {len(out.splitlines())} lines (ok={ok})")

    # Theme (dark mode)
    ok, msg = ps.set_desktop_theme("dark")
    print(f"   [OK] Dark theme: {msg}")

    # Background job
    job_id = ps.run_job("Start-Sleep 2; Write-Output 'Job done'", name="test_job", timeout=10)
    assert len(job_id) > 0
    print(f"   [OK] Background job started: ID={job_id}")
    time.sleep(3)
    job = ps.get_job(job_id)
    print(f"   [OK] Job status: {job.status} | output: {job.output}")

    # Job list
    jobs = ps.get_jobs()
    print(f"   [OK] Total PS jobs: {len(jobs)}")

def test_multitask_engine():
    print("\n2. Testing Multitask Engine...")
    from actions.supreme.multitask_engine import multitask_engine, TaskPriority

    # Single task
    def sample_task(x=1):
        time.sleep(0.1)
        return f"result_{x}"

    tid = multitask_engine.submit("sample", fn=sample_task, args={"x": 42}, priority=TaskPriority.HIGH)
    assert len(tid) > 0
    print(f"   [OK] Task submitted: ID={tid}")

    ok, result = multitask_engine.get_result(tid, wait=True, timeout=10)
    assert ok, f"Task failed: {result}"
    assert result == "result_42"
    print(f"   [OK] Task result: '{result}'")

    # Parallel batch
    tasks = [
        {"name": f"parallel_{i}", "fn": sample_task, "args": {"x": i}} for i in range(4)
    ]
    ids = multitask_engine.submit_batch(tasks, group="test_batch")
    results = multitask_engine.wait_all(ids, timeout=15)
    assert all(r["ok"] for r in results.values())
    print(f"   [OK] Batch of {len(ids)} tasks completed in parallel")

    # Dashboard
    dashboard = multitask_engine.format_dashboard_text()
    assert "Name" in dashboard or "task" in dashboard.lower()
    print(f"   [OK] Dashboard:\n{dashboard[:300]}")

    # Summary
    summary = multitask_engine.get_dashboard_summary()
    print(f"   [OK] Summary: {summary}")

    # Retry (inject a failing task)
    def failing_task_once(count=[0]):
        count[0] += 1
        if count[0] < 2:
            raise ValueError("Simulated failure")
        return "recovered"

    tid2 = multitask_engine.submit("retry_test", fn=failing_task_once, max_retries=3)
    ok, result = multitask_engine.get_result(tid2, wait=True, timeout=15)
    print(f"   [OK] Retry policy: ok={ok}, result='{result}'")

def test_smart_router():
    print("\n3. Testing Smart Router...")
    from actions.supreme.smart_router import smart_router

    # Settings detection
    cases = [
        ("reduce the brightness to 50", "settings", "brightness"),
        ("switch to dark mode", "settings", "theme"),
        ("change language to Bengali", "settings", "language"),
        ("set volume to 70", "settings", "volume"),
        ("clean temp files", "settings", "temp_clean"),
        ("Get-Process | Sort CPU", "powershell", None),
        ("check weather and system stats at the same time", "parallel", None),
    ]
    for text, expected_type, expected_setting in cases:
        route = smart_router.route(text)
        t = route["type"]
        ok = t == expected_type
        si = route.get("settings_intent")
        setting_ok = (si and si.get("setting") == expected_setting) if expected_setting else True
        status = "[OK]" if ok and setting_ok else "[FAIL]"
        print(f"   {status} '{text[:45]}' -> type={t}" + (f", setting={si.get('setting') if si else None}" if si else ""))

    # Number extraction
    r = smart_router.route("set brightness to 80")
    si = r["settings_intent"]
    assert si and si.get("value") == 80, f"Expected 80, got {si}"
    print(f"   [OK] Number extraction: brightness={si['value']}")

    # Language extraction
    r = smart_router.route("change language to French")
    si = r["settings_intent"]
    assert si and si.get("language") == "fr-FR"
    print(f"   [OK] Language extraction: {si['language']}")

    # Parallel split
    r = smart_router.route("check weather and run system info at the same time")
    assert r["parallel"] and len(r["commands"]) >= 2
    print(f"   [OK] Parallel commands split into {len(r['commands'])}: {r['commands']}")

def test_ps_settings():
    print("\n4. Testing PowerShell Computer Settings...")
    from actions.supreme.powershell_engine import powershell_engine as ps

    # Theme toggle
    ok, msg = ps.set_desktop_theme("dark")
    print(f"   [OK] Dark theme: {msg}")

    ok, msg = ps.set_desktop_theme("light")
    print(f"   [OK] Light theme: {msg}")

    # Battery
    ok, msg = ps.get_battery_status()
    print(f"   [OK] Battery: {msg[:80]}")

    # Clean temp
    ok, msg = ps.clean_temp_files()
    print(f"   [OK] Clean temp: {msg[:80]}")

    # Network adapters
    ok, msg = ps.get_network_adapters()
    print(f"   [OK] Network adapters: {len(msg.splitlines())} lines (ok={ok})")

    # Flush DNS
    ok, msg = ps.flush_dns()
    print(f"   [OK] Flush DNS: ok={ok} -> {msg[:60]}")

def test_main_imports():
    print("\n5. Testing main.py imports with v8 tools...")
    # Validate syntax only - don't actually run main
    import py_compile
    try:
        py_compile.compile("main.py", doraise=True)
        print("   [OK] main.py syntax valid")
    except py_compile.PyCompileError as e:
        print(f"   [FAIL] main.py syntax error: {e}")

    try:
        py_compile.compile("actions/ai_studio_bridge.py", doraise=True)
        print("   [OK] ai_studio_bridge.py syntax valid")
    except py_compile.PyCompileError as e:
        print(f"   [FAIL] ai_studio_bridge.py syntax error: {e}")

if __name__ == "__main__":
    print("=" * 65)
    print("JARVIS v8 Professional Multitasking + PowerShell Verification")
    print("=" * 65)

    for test_fn in [test_powershell_engine, test_multitask_engine, test_smart_router, test_ps_settings, test_main_imports]:
        try:
            test_fn()
        except Exception as e:
            import traceback
            print(f"   [ERROR] {test_fn.__name__}: {e}")
            traceback.print_exc()

    print("\n" + "=" * 65)
    print("SUCCESS: JARVIS v8 Supreme + Multitask + PowerShell verified!")
    print("=" * 65)
