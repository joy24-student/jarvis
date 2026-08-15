"""
JARVIS v10 - Core Integration Wrapper for main.py
=================================================
Exposes the v10 Universal Automation Platform to Gemini tool declarations in main.py.
"""
from __future__ import annotations
from typing import Any, Optional

def desktop_automation(parameters: dict, player: Any = None) -> str:
    """
    JARVIS tool function called from main.py for v10 desktop automation.
    Parameters:
        action      : What action to perform (e.g. 'extrude', 'export', 'draw_line', 'cut', 'profile')
        app         : Target app (solidworks | autocad | davinci | capcut | easyeda | auto)
        description : Natural language description
        params      : Optional dict of extra parameters (depth, format, etc.)
    """
    params       = parameters or {}
    action       = params.get("action", "").strip()
    app          = params.get("app", "").strip()
    description  = params.get("description", "").strip()
    extra_params = params.get("params") or {}

    if not action and description:
        action = description

    if not action:
        return "Please specify what desktop automation action to perform, sir."

    from automation_platform.core.orchestrator import orchestrator

    if action.lower() == "profile":
        profile_res = orchestrator.profile_app(app)
        return f"App profile completed for '{app or 'active app'}': {len(profile_res.get('buttons', []))} buttons found."

    res = orchestrator.run_action(action, app_name=app, parameters=extra_params)
    return res.message if res.message else f"Action '{action}' executed ({res.method.value})."
