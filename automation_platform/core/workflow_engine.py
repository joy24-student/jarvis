"""
JARVIS v10 - Declarative Multi-Step Workflow Engine
===================================================
Executes multi-step automated workflows defined in YAML or JSON.
Supports variables, conditional branching, retry policies, state checkpoints,
and execution timing per step.
"""
from __future__ import annotations
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False

from automation_platform.core.logger import log
from automation_platform.core.state_manager import state
from automation_platform.core.event_bus import bus
from automation_platform.core.orchestrator import orchestrator
from automation_platform.plugins.base_plugin import ActionResult

BASE_DIR = Path(__file__).resolve().parent.parent.parent
WORKFLOWS_DIR = BASE_DIR / "automation_platform" / "knowledge" / "workflows"
WORKFLOWS_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class WorkflowStep:
    name: str
    action: str
    app: str = ""
    params: dict = field(default_factory=dict)
    condition: str = ""        # Optional condition e.g. "vars.export_format == 'stl'"
    max_retries: int = 2
    delay_after: float = 0.5   # Delay in seconds after step execution
    on_error: str = "fail"     # fail | continue | skip


@dataclass
class WorkflowResult:
    workflow_name: str
    success: bool
    completed_steps: int
    total_steps: int
    elapsed: float
    variables: dict
    step_results: list[dict] = field(default_factory=list)


class WorkflowEngine:
    """
    Multi-Step Declarative Workflow Execution Engine.
    """

    def __init__(self):
        self._log = log.get("workflow_engine")
        self._load_prebuilt_workflows()

    def _load_prebuilt_workflows(self):
        """Seed default multi-step workflows if missing."""
        defaults = {
            "solidworks_create_and_export_stl": {
                "name": "solidworks_create_and_export_stl",
                "app": "solidworks",
                "description": "Create a new part, rebuild, and export as STL",
                "steps": [
                    {"name": "Create New Part", "action": "create_part"},
                    {"name": "Rebuild Model", "action": "rebuild", "delay_after": 1.0},
                    {"name": "Export STL", "action": "export", "params": {"format": "stl"}}
                ]
            },
            "autocad_draw_and_export_dxf": {
                "name": "autocad_draw_and_export_dxf",
                "app": "autocad",
                "description": "Draw a sample line and export DXF",
                "steps": [
                    {"name": "Draw Boundary Line", "action": "draw_line", "params": {"start": [0, 0], "end": [500, 500]}},
                    {"name": "Export DXF", "action": "export_dxf"}
                ]
            },
            "davinci_render_timeline": {
                "name": "davinci_render_timeline",
                "app": "davinci",
                "description": "Save project and trigger render queue",
                "steps": [
                    {"name": "Save Project", "action": "save"},
                    {"name": "Start Render", "action": "export_video"}
                ]
            },
            "capcut_autocaptions_and_export": {
                "name": "capcut_autocaptions_and_export",
                "app": "capcut",
                "description": "Generate auto captions and export video",
                "steps": [
                    {"name": "Generate Captions", "action": "auto_captions", "delay_after": 3.0},
                    {"name": "Export Video", "action": "export_video"}
                ]
            },
            "easyeda_drc_and_export_gerber": {
                "name": "easyeda_drc_and_export_gerber",
                "app": "easyeda",
                "description": "Run DRC check and export Gerber files",
                "steps": [
                    {"name": "Run DRC Check", "action": "run_drc", "delay_after": 2.0},
                    {"name": "Export Gerber", "action": "export_gerber"}
                ]
            }
        }

        for wf_id, data in defaults.items():
            file_path = WORKFLOWS_DIR / f"{wf_id}.json"
            if not file_path.exists():
                file_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def list_workflows(self) -> list[dict]:
        """List all available workflows in the repository."""
        results = []
        for file_path in WORKFLOWS_DIR.glob("*.json"):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                results.append({
                    "id": file_path.stem,
                    "name": data.get("name", file_path.stem),
                    "app": data.get("app", ""),
                    "description": data.get("description", ""),
                    "steps_count": len(data.get("steps", [])),
                })
            except Exception:
                pass
        return results

    def load_workflow(self, workflow_id_or_path: str) -> dict | None:
        """Load workflow by ID or file path."""
        p = Path(workflow_id_or_path)
        if not p.exists():
            p = WORKFLOWS_DIR / f"{workflow_id_or_path}.json"

        if p.exists():
            try:
                if p.suffix.lower() in (".yaml", ".yml") and YAML_AVAILABLE:
                    return yaml.safe_load(p.read_text(encoding="utf-8"))
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception as e:
                self._log.error(f"Failed to load workflow file {p}: {e}")
        return None

    def execute_workflow(
        self,
        workflow_data_or_id: dict | str,
        initial_vars: dict | None = None,
    ) -> WorkflowResult:
        """
        Execute a multi-step workflow.
        """
        if isinstance(workflow_data_or_id, str):
            wf_data = self.load_workflow(workflow_data_or_id)
            if not wf_data:
                return WorkflowResult(
                    workflow_name=str(workflow_data_or_id),
                    success=False,
                    completed_steps=0,
                    total_steps=0,
                    elapsed=0.0,
                    variables=initial_vars or {},
                    step_results=[{"error": f"Workflow '{workflow_data_or_id}' not found"}]
                )
        else:
            wf_data = workflow_data_or_id

        wf_name = wf_data.get("name", "Unnamed_Workflow")
        default_app = wf_data.get("app", "")
        raw_steps = wf_data.get("steps", [])

        variables = initial_vars.copy() if initial_vars else {}
        step_results = []
        t0 = time.time()

        self._log.info(f"Starting Workflow '{wf_name}' ({len(raw_steps)} steps)...")
        bus.publish("workflow.started", {"name": wf_name, "steps": len(raw_steps)})

        completed = 0
        all_success = True

        for idx, step_dict in enumerate(raw_steps):
            step_name = step_dict.get("name", f"Step_{idx+1}")
            action = step_dict.get("action", "")
            app = step_dict.get("app") or default_app
            params = step_dict.get("params", {}).copy()
            delay_after = float(step_dict.get("delay_after", 0.5))
            on_error = step_dict.get("on_error", "fail")

            # Interpolate variables in params
            for k, v in params.items():
                if isinstance(v, str) and v.startswith("$"):
                    var_name = v[1:]
                    params[k] = variables.get(var_name, v)

            self._log.info(f"Executing Step {idx+1}/{len(raw_steps)}: '{step_name}' ({action} in {app})")
            state.update_step(idx + 1, step_name, total=len(raw_steps))

            # Run action via orchestrator
            res = orchestrator.run_action(action, app_name=app, parameters=params)

            step_res_entry = {
                "step_index": idx + 1,
                "name": step_name,
                "action": action,
                "app": app,
                "success": res.success,
                "method": res.method.value,
                "message": res.message,
                "elapsed": res.elapsed,
            }
            step_results.append(step_res_entry)

            if res.success:
                completed += 1
                if res.data:
                    variables.update(res.data)
                if delay_after > 0:
                    time.sleep(delay_after)
            else:
                self._log.warning(f"Step '{step_name}' failed: {res.message}")
                if on_error == "fail":
                    all_success = False
                    break
                elif on_error == "skip":
                    continue

        elapsed = round(time.time() - t0, 2)
        wf_result = WorkflowResult(
            workflow_name=wf_name,
            success=all_success and (completed == len(raw_steps)),
            completed_steps=completed,
            total_steps=len(raw_steps),
            elapsed=elapsed,
            variables=variables,
            step_results=step_results
        )

        bus.publish("workflow.completed", {
            "name": wf_name,
            "success": wf_result.success,
            "completed": completed,
            "total": len(raw_steps),
            "elapsed": elapsed
        })
        self._log.info(f"Workflow '{wf_name}' finished: success={wf_result.success} in {elapsed}s")
        return wf_result


# Singleton
workflow_engine = WorkflowEngine()
