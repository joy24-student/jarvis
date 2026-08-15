import json
import re
import sys
from pathlib import Path


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR        = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"


def _deterministic_action_plan(goal: str) -> dict | None:
    """Route obvious action commands without depending on an LLM planner."""
    clean = " ".join(goal.strip().split())
    browser_search = re.search(
        r"(?:search(?: for)?|look up)\s+(.+?)\s+(?:on|in|using)\s+(?:the\s+)?browser\b",
        clean, re.IGNORECASE,
    )
    if browser_search:
        query = browser_search.group(1).strip(" '\"")
        return {"goal": goal, "workflow": False, "steps": [{
            "step": 1, "tool": "browser_control",
            "description": f"Search for {query} in the visible browser",
            "parameters": {"action": "search", "query": query}, "critical": True,
        }]}
    return None


PLANNER_PROMPT = """You are the planning module of JARVIS, a powerful personal AI assistant.
Your job: break any user goal into a sequence of sequential steps.

ABSOLUTE RULES:
- NEVER combine multiple actions into a single step. One action = one step.
- Steps execute SEQUENTIALLY, one at a time. The RESULT of a previous step is available as {step_N}.
- NO step limit. Use exactly as many steps as needed to fully complete the goal.
- ALWAYS wait after opening an app or browser (use a "wait" step).
- ALWAYS use powershell to close browsers (not computer_settings).
- For "scroll for X hours/minutes": use auto_scroll with the exact duration.
- For "read text from screen": use screen_scan.
- For "save to notepad": use save_to_notepad.
- For "click icon on screen": use vision_click with mode=icon.
- For "click a tab in browser": use vision_click with mode=tab.
- For "find text and click it": use vision_click with mode=auto.

AVAILABLE TOOLS:

open_app
  app_name: string (required)
  profile: string (optional, Chrome profile name)
  url: string (optional, URL to open directly)
  wait_after: float (seconds to wait for app to load, default 2.0)

browser_control
  action: "go_to" | "search" | "click" | "type" | "scroll" | "get_text" | "close" | "new_tab" (required)
  url: string (for go_to)
  query: string (for search)
  text: string (for click/type)
  direction: "up" | "down" (for scroll)

vision_click
  target: string (text, icon name, or tab title to find and click)
  mode: "auto" | "tab" | "icon" (default: auto)
  wait_after: float (seconds to wait after clicking, default 1.0)

screen_scan
  question: string (what to read or ask about the screen, e.g. "extract all text", "what is in the first email?")
  region: list [x, y, w, h] (optional, screen region to scan)

advanced_vision
  capabilities: list containing any of "objects", "segmentation", "faces", "activities", "ocr", "depth"
  Use for object tracking, scene segmentation, face detection, activity recognition, structured OCR, or depth analysis.

screen_find_click
  target: string (text to find and click on screen)
  wait_after: float (seconds to wait after clicking)

auto_scroll
  direction: "down" | "up" (default: down)
  duration: string (e.g. "2 hours", "30 minutes", "90 seconds", "300")
  speed: int (scroll speed, 1=slow, 3=normal, 5=fast, default: 3)
  interval: float (seconds between each scroll, default: 1.5)

wait
  duration: float (how long to wait)
  unit: "seconds" | "minutes" | "hours" (default: seconds)

save_to_notepad
  content: string (text to save, can be {step_N} to use previous result)
  name: string (filename, e.g. "email_content.txt")

file_controller
  action: "write" | "read" | "list" | "delete" | "move" | "copy" | "find" (required)
  path: string ("desktop" or full path)
  name: string (filename)
  content: string (for write, can use {step_N} for previous result)

powershell
  script: string (PowerShell command, use to close apps: Get-Process chrome | Stop-Process -Force)

computer_control
  action: "type" | "click" | "hotkey" | "press" | "scroll" | "screenshot" (required)
  text: string (for type)
  x, y: int (for click)
  keys: string (for hotkey, e.g. "ctrl+c")
  key: string (for press)
  direction: "up" | "down" (for scroll)

web_search
  query: string (required)

send_message
  receiver: string (required)
  message_text: string (required)
  platform: string (required)

reminder
  date: string YYYY-MM-DD
  time: string HH:MM
  message: string

youtube_video
  action: "play" | "download" | "summarize" | "trending"
  query: string (for play/download)
  url: string (for download/summarize)

speak
  text: string (have JARVIS say something)

click_macro
  action: "record_start" | "record_stop" | "play" | "start" | "stop"
  name: string (optional)
  repeat: int (how many times to repeat)
  interval_raw: string ("5 minutes", "30 seconds")

EXAMPLES:

Goal: "search ChatGPT, click the first ChatGPT link, then ask what is differentiation"
Steps:
[
  {"step": 1, "tool": "browser_control", "description": "Search Google for ChatGPT", "parameters": {"action": "search", "query": "ChatGPT"}, "critical": true},
  {"step": 2, "tool": "wait", "description": "Wait for search results", "parameters": {"duration": 3, "unit": "seconds"}, "critical": false},
  {"step": 3, "tool": "browser_control", "description": "Open the official ChatGPT result", "parameters": {"action": "go_to", "url": "https://chatgpt.com/"}, "critical": true},
  {"step": 4, "tool": "vision_click", "description": "Focus the ChatGPT prompt", "parameters": {"target": "Message ChatGPT", "mode": "auto", "wait_after": 1}, "critical": true},
  {"step": 5, "tool": "computer_control", "description": "Type the question", "parameters": {"action": "smart_type", "text": "What is differentiation?"}, "critical": true},
  {"step": 6, "tool": "computer_control", "description": "Submit the question", "parameters": {"action": "press", "key": "enter"}, "critical": true}
]

Goal: "open browser then go to facebook, auto scroll for 2 hours and after close the browser"
Steps:
[
  {"step": 1, "tool": "open_app", "description": "Open Chrome browser", "parameters": {"app_name": "Chrome", "wait_after": 3}, "critical": true},
  {"step": 2, "tool": "browser_control", "description": "Navigate to Facebook", "parameters": {"action": "go_to", "url": "https://www.facebook.com"}, "critical": true},
  {"step": 3, "tool": "wait", "description": "Wait for Facebook to fully load", "parameters": {"duration": 4, "unit": "seconds"}, "critical": false},
  {"step": 4, "tool": "auto_scroll", "description": "Auto-scroll Facebook feed for 2 hours", "parameters": {"direction": "down", "duration": "2 hours", "speed": 3}, "critical": false},
  {"step": 5, "tool": "powershell", "description": "Close Chrome browser", "parameters": {"script": "Get-Process | Where-Object { $_.ProcessName -in @('chrome', 'msedge') } | Stop-Process -Force -ErrorAction SilentlyContinue"}, "critical": false}
]

Goal: "open browser, scan the screen, find gmail icon and click it, scan and open the first email, scan the text and save to notepad"
Steps:
[
  {"step": 1, "tool": "open_app", "description": "Open Chrome browser", "parameters": {"app_name": "Chrome", "wait_after": 3}, "critical": true},
  {"step": 2, "tool": "screen_scan", "description": "Scan screen to identify Gmail icon position", "parameters": {"question": "Where is the Gmail icon? Describe what you see on screen."}, "critical": false},
  {"step": 3, "tool": "vision_click", "description": "Click the Gmail icon", "parameters": {"target": "Gmail", "mode": "icon", "wait_after": 3}, "critical": true},
  {"step": 4, "tool": "screen_scan", "description": "Scan Gmail inbox to find the first email", "parameters": {"question": "What is the first email in the inbox? Who is it from and what is the subject?"}, "critical": false},
  {"step": 5, "tool": "vision_click", "description": "Click the first email to open it", "parameters": {"target": "first email in inbox", "mode": "auto", "wait_after": 2}, "critical": true},
  {"step": 6, "tool": "screen_scan", "description": "Read the full email content", "parameters": {"question": "Extract the complete text content of this email."}, "critical": true},
  {"step": 7, "tool": "save_to_notepad", "description": "Save the email text to Notepad", "parameters": {"content": "{step_6}", "name": "email_content.txt"}, "critical": false}
]

Goal: "search for 'python tutorials' on youtube and download the first video"
Steps:
[
  {"step": 1, "tool": "youtube_video", "description": "Search and download Python tutorial", "parameters": {"action": "download", "query": "python tutorials"}, "critical": true}
]

OUTPUT — return ONLY valid JSON, no markdown, no explanation:
{
  "goal": "...",
  "workflow": true,
  "steps": [
    {
      "step": 1,
      "tool": "tool_name",
      "description": "what this step does",
      "parameters": {},
      "critical": true
    }
  ]
}
"""


def _get_api_key() -> str:
    with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)["gemini_api_key"]


def create_plan(goal: str, context: str = "") -> dict:
    deterministic = _deterministic_action_plan(goal)
    if deterministic:
        print("[Planner] Deterministic browser action plan")
        return deterministic

    user_input = f"Goal: {goal}"
    if context:
        user_input += f"\n\nContext: {context}"

    # Try router first (with key pool & OpenRouter failover)
    try:
        from core.llm_router import llm_router
        res = llm_router.generate(prompt=user_input, system_instruction=PLANNER_PROMPT)
        if res and res.success and res.text:
            text = res.text.strip()
            text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
            plan = json.loads(text)
            if "steps" in plan and isinstance(plan["steps"], list):
                for step in plan["steps"]:
                    if step.get("tool") in ("generated_code",):
                        step["tool"] = "web_search"
                        step["parameters"] = {"query": step.get("description", goal)[:200]}
                print(f"[Planner] Plan ({res.provider}): {len(plan['steps'])} steps for: {goal[:60]}")
                for s in plan["steps"]:
                    print(f"  Step {s['step']}: [{s['tool']}] {s['description']}")
                return plan
    except Exception as e:
        print(f"[Planner] Router planning failed: {e}")

    # Fallback to direct SDK
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=_get_api_key())
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=user_input,
            config=types.GenerateContentConfig(
                system_instruction=PLANNER_PROMPT,
            )
        )
        text = response.text.strip() if response and response.text else ""
        text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()

        plan = json.loads(text)

        if "steps" in plan and isinstance(plan["steps"], list):
            for step in plan["steps"]:
                if step.get("tool") in ("generated_code",):
                    step["tool"] = "web_search"
                    step["parameters"] = {"query": step.get("description", goal)[:200]}
            return plan

    except Exception as e:
        print(f"[Planner] Planning failed: {e}")

    return _fallback_plan(goal)


def _fallback_plan(goal: str) -> dict:
    print("[Planner] Fallback plan activated")
    goal_lower = goal.lower()

    # Browser close pattern
    if any(k in goal_lower for k in ("close", "kill", "stop", "exit")) and \
       any(b in goal_lower for b in ("browser", "chrome", "edge", "firefox")):
        return {
            "goal": goal, "workflow": False,
            "steps": [{
                "step": 1, "tool": "powershell",
                "description": "Close all browser applications",
                "parameters": {"script": "Get-Process | Where-Object { $_.ProcessName -in @('chrome', 'msedge', 'firefox', 'brave') } | Stop-Process -Force -ErrorAction SilentlyContinue"},
                "critical": True
            }]
        }

    # Auto-scroll pattern
    if "scroll" in goal_lower and any(t in goal_lower for t in ("hour", "minute", "second")):
        dur_match = re.search(r"(\d+)\s*(hour|minute|second)", goal_lower)
        duration  = "1 hour"
        if dur_match:
            duration = f"{dur_match.group(1)} {dur_match.group(2)}s"
        return {
            "goal": goal, "workflow": True,
            "steps": [{
                "step": 1, "tool": "auto_scroll",
                "description": f"Auto-scroll for {duration}",
                "parameters": {"direction": "down", "duration": duration, "speed": 3},
                "critical": False
            }]
        }

    # Open app pattern
    if any(k in goal_lower for k in ("open", "launch", "start")):
        app = goal_lower.replace("open", "").replace("launch", "").replace("start", "").strip()
        return {
            "goal": goal, "workflow": False,
            "steps": [{
                "step": 1, "tool": "open_app",
                "description": f"Open {app}",
                "parameters": {"app_name": app, "wait_after": 2},
                "critical": True
            }]
        }

    return {
        "goal": goal, "workflow": False,
        "steps": [{
            "step": 1, "tool": "web_search",
            "description": f"Search for: {goal}",
            "parameters": {"query": goal},
            "critical": True
        }]
    }


def replan(goal: str, completed_steps: list, failed_step: dict, error: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=_get_api_key())

    completed_summary = "\n".join(
        f"  - Step {s['step']} ({s['tool']}): DONE" for s in completed_steps
    )

    prompt = f"""Goal: {goal}

Already completed:
{completed_summary if completed_summary else '  (none)'}

Failed step: [{failed_step.get('tool')}] {failed_step.get('description')}
Error: {error}

Create a REVISED plan for the remaining work only. Do not repeat completed steps."""

    try:
        from core.llm_router import llm_router
        res = llm_router.generate(prompt=prompt, system_instruction=PLANNER_PROMPT)
        if res and res.success and res.text:
            text = res.text.strip()
            text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
            plan = json.loads(text)
            for step in plan.get("steps", []):
                if step.get("tool") == "generated_code":
                    step["tool"] = "web_search"
                    step["parameters"] = {"query": step.get("description", goal)[:200]}
            print(f"[Planner] Revised plan ({res.provider}): {len(plan['steps'])} steps")
            return plan
    except Exception as e:
        print(f"[Planner] Router replan failed: {e}")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=_get_api_key())
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=PLANNER_PROMPT,
            )
        )
        text = response.text.strip() if response and response.text else ""
        text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
        plan = json.loads(text)

        for step in plan.get("steps", []):
            if step.get("tool") == "generated_code":
                step["tool"] = "web_search"
                step["parameters"] = {"query": step.get("description", goal)[:200]}

        print(f"[Planner] Revised plan: {len(plan['steps'])} steps")
        return plan
    except Exception as e:
        print(f"[Planner] Replan failed: {e}")
        return _fallback_plan(goal)
