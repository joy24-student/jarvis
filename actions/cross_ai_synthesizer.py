from __future__ import annotations
import json
import urllib.request
import urllib.error
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

def _get_openrouter_key() -> str:
    if API_CONFIG_PATH.exists():
        try:
            d = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            return d.get("openrouter_api_key", "")
        except Exception:
            pass
    return ""

def synthesize_super_prompt(task_context: str, model_name: str = "meta-llama/llama-3.3-70b-instruct") -> str:
    """
    Cross-queries OpenRouter models (Claude / Llama / DeepSeek) to formulate an optimal super-prompt for AI Studio.
    """
    or_key = _get_openrouter_key()
    if not or_key:
        print("[Cross-AI Synthesizer] OpenRouter API key missing. Using fallback prompt template.")
        return (
            f"Based on the task requirements:\n\n{task_context}\n\n"
            f"Please provide the next complete implementation step with full code blocks."
        )

    url = "https://openrouter.ai/api/v1/chat/completions"
    payload = {
        "model": model_name,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are JARVIS's Lead AI Architect. Analyze the current project state and output a "
                    "high-precision, actionable prompt for Google AI Studio. Output ONLY the prompt text."
                )
            },
            {
                "role": "user",
                "content": f"Task Context & Previous Output:\n{task_context[:3000]}"
            }
        ],
        "temperature": 0.3
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {or_key}",
            "Content-Type": "application/json"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            super_prompt = data["choices"][0]["message"]["content"].strip()
            print(f"[Cross-AI Synthesizer] Synthesis complete via {model_name} ({len(super_prompt)} chars)")
            return super_prompt
    except Exception as e:
        print(f"[Cross-AI Synthesizer] Synthesis Error ({e}). Falling back to direct task prompt.")
        return (
            f"Based on previous progress:\n\n{task_context}\n\n"
            f"Please proceed with the next feature implementation and include code files."
        )
