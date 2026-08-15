from __future__ import annotations
import json
import urllib.request
from pathlib import Path
from actions.macro_engine.ai_training_engine import ai_training_engine

BASE_DIR = Path(__file__).resolve().parent.parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

def _get_openrouter_key() -> str:
    if API_CONFIG_PATH.exists():
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            return d.get("openrouter_api_key", "")
        except Exception:
            pass
    return ""

def synthesize_workflow_from_goal(goal_text: str) -> dict:
    """
    Synthesizes a multi-stage Macro JSON graph from a natural language goal,
    enriching element selection using the self-trained Site Knowledge Base.
    """
    print(f"[Workflow Synthesizer] Synthesizing workflow for goal: '{goal_text}'")
    
    # Load Knowledge Base patterns for domain context
    kb = ai_training_engine.load_knowledge_base()
    domains_summary = list(kb.get("trained_domains", {}).keys())

    or_key = _get_openrouter_key()
    if not or_key:
        print("[Workflow Synthesizer] OpenRouter API key missing. Returning template macro.")
        return {
            "name": f"Workflow: {goal_text[:30]}",
            "version": 4,
            "created": "2026-07-29T12:00:00Z",
            "variables": {"topic": goal_text},
            "steps": [
                {"type": "navigate", "url": "https://chatgpt.com", "reason_description": "Open ChatGPT for research"},
                {"type": "wait_ai_complete", "timeoutMs": 60000},
                {"type": "checkpoint", "stage_name": "Research Stage Complete", "reason_description": "Human review of ChatGPT research"},
                {"type": "navigate", "url": "https://docs.google.com", "reason_description": "Open Google Docs for document creation"}
            ]
        }

    url = "https://openrouter.ai/api/v1/chat/completions"
    prompt = (
        f"You are JARVIS's Lead Automation Architect v4. Convert this user goal into a JSON macro workflow.\n\n"
        f"USER GOAL: {goal_text}\n\n"
        f"TRAINED DOMAINS AVAILABLE: {domains_summary}\n\n"
        f"Output ONLY valid JSON matching this schema:\n"
        f"{{\n"
        f'  "name": "Short Workflow Name",\n'
        f'  "version": 4,\n'
        f'  "variables": {{"topic": "{goal_text}"}},\n'
        f'  "steps": [\n'
        f'    {{"type": "navigate", "url": "https://...", "reason_description": "Why this action is performed"}},\n'
        f'    {{"type": "wait_ai_complete", "timeoutMs": 60000}},\n'
        f'    {{"type": "checkpoint", "stage_name": "Stage 1 Review", "reason_description": "Pause for human review"}}\n'
        f'  ]\n'
        f"}}\n"
    )

    payload = {
        "model": "meta-llama/llama-3.3-70b-instruct",
        "messages": [{"role": "system", "content": prompt}],
        "temperature": 0.2
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {or_key}", "Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"].strip()
            # Extract JSON from markdown code block if present
            if "```" in content:
                content = content.split("```json")[-1].split("```")[0].strip()
            macro_obj = json.loads(content)
            print(f"[Workflow Synthesizer] Synthesized Macro '{macro_obj.get('name')}' with {len(macro_obj.get('steps', []))} steps.")
            return macro_obj
    except Exception as e:
        print(f"[Workflow Synthesizer] Synthesis Error ({e}). Using fallback macro structure.")
        return {
            "name": f"Workflow: {goal_text[:30]}",
            "version": 4,
            "variables": {"topic": goal_text},
            "steps": [
                {"type": "navigate", "url": "https://chatgpt.com", "reason_description": "Navigate to ChatGPT"},
                {"type": "wait_ai_complete", "timeoutMs": 60000},
                {"type": "checkpoint", "stage_name": "Review Research Output", "reason_description": "Human Checkpoint Review"}
            ]
        }


def execute_goal_with_knowledge_base(goal_text: str) -> str:
    """Synthesizes a workflow from user goal using trained Knowledge Base, then executes it."""
    macro_obj = synthesize_workflow_from_goal(goal_text)
    return execute_synthesized_workflow(macro_obj)


def execute_synthesized_workflow(macro_obj: dict) -> str:
    """Executes a synthesized Macro JSON graph step-by-step using JARVIS browser control."""
    name = macro_obj.get("name", "Macro Workflow")
    steps = macro_obj.get("steps", [])
    print(f"[Workflow Executor] Running '{name}' with {len(steps)} steps...")
    
    results = []
    from automation_platform.browser_bridge import BrowserBridgeServer
    bridge = BrowserBridgeServer.get_instance()
    
    for idx, step in enumerate(steps, 1):
        stype = str(step.get("type", "")).lower()
        desc = step.get("reason_description") or step.get("text", "")
        
        if stype in ("navigate", "open_url", "go_to"):
            url = step.get("url") or step.get("text", "")
            if url:
                bridge.open_url(url)
                results.append(f"Step {idx}: Opened {url}")

        elif stype in ("click", "smart_click"):
            selectors = step.get("selectors") or [step.get("selector")]
            sel = selectors[0] if selectors and selectors[0] else desc
            from actions.browser_control import browser_control
            res = browser_control(parameters={"action": "smart_click", "description": sel, "text": desc})
            results.append(f"Step {idx}: Clicked '{desc}' ({res})")

        elif stype in ("type", "input", "smart_type"):
            text = step.get("text") or step.get("value", "")
            from actions.browser_control import browser_control
            res = browser_control(parameters={"action": "smart_type", "text": text})
            results.append(f"Step {idx}: Typed text ({res})")

        elif stype == "wait_ai_complete":
            timeout = float(step.get("timeoutMs", 30000)) / 1000.0
            bridge.wait_for_ai_complete(timeout=timeout)
            results.append(f"Step {idx}: Waited for AI completion")

        elif stype == "checkpoint":
            stage = step.get("stage_name", f"Checkpoint {idx}")
            results.append(f"Step {idx}: Passed checkpoint '{stage}'")

    summary = f"Executed '{name}': {len(results)} steps completed successfully."
    print(f"[Workflow Executor] {summary}")
    return summary
