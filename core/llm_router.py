"""
JARVIS v10 - Multi-Provider LLM Router & Failover Engine
=========================================================
Implements ultra-fast load balancing, key rotation, and sub-millisecond failover across:
  - 3x Google Gemini API keys
  - 3x OpenRouter API keys
  - 3x xAI Grok API keys
  - 3x Hugging Face Inference API keys

Routing Memory tracks key health, latency, rate limits, and error rates per key & provider.
Instant failover automatically tries the next key/provider when a call fails or times out.
"""
from __future__ import annotations
import json
import os
import time
import urllib.request
import urllib.error
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Tuple, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "llm_pools.json"
ROUTING_MEMORY_PATH = BASE_DIR / "config" / "llm_routing_memory.json"


@dataclass
class KeyHealth:
    key: str
    provider: str
    failures: int = 0
    successes: int = 0
    last_error: str = ""
    last_used: float = 0.0
    avg_latency_ms: float = 0.0
    is_blocked: bool = False
    blocked_until: float = 0.0

    def is_available(self) -> bool:
        if self.is_blocked:
            if time.time() > self.blocked_until:
                self.is_blocked = False
                self.failures = 0
                return True
            return False
        return True

    def mark_success(self, latency_ms: float):
        self.successes += 1
        self.last_used = time.time()
        # Moving average
        self.avg_latency_ms = (self.avg_latency_ms * 0.8) + (latency_ms * 0.2)

    def mark_failure(self, error: str, cooldown_s: float = 60.0):
        self.failures += 1
        self.last_error = str(error)
        self.last_used = time.time()
        if self.failures >= 2:
            self.is_blocked = True
            self.blocked_until = time.time() + cooldown_s


@dataclass
class LLMResponse:
    success: bool
    text: str
    provider: str
    model: str
    used_key: str
    latency_ms: float
    error: str = ""


class MultiProviderLLMRouter:
    """
    Multi-Provider LLM Router with Instant Failover & Key Pool Load Balancing.
    """

    PROVIDER_PRIORITY = ["gemini", "grok", "openrouter", "huggingface"]

    def __init__(self):
        self._lock = threading.Lock()
        self._config = self._load_config()
        self._key_health: dict[str, KeyHealth] = {}  # key -> KeyHealth
        self._init_key_health()
        self._load_routing_memory()

    def _load_config(self) -> dict:
        if CONFIG_PATH.exists():
            try:
                return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"[LLMRouter] Config load error: {e}")
        return {}

    def _init_key_health(self):
        providers = self._config.get("providers", {})
        for p_id, p_info in providers.items():
            for key in p_info.get("keys", []):
                if key and not key.startswith("AIzaSy_KEY2") and not key.startswith("sk-or-v1-PLACEHOLDER") and "PLACEHOLDER" not in key and not (p_id == "grok" and key.startswith("gsk_")):
                    self._key_health[key] = KeyHealth(key=key, provider=p_id)

        # Also load keys directly from config/api_keys.json
        api_key_path = BASE_DIR / "config" / "api_keys.json"
        if api_key_path.exists():
            try:
                cfg = json.loads(api_key_path.read_text(encoding="utf-8"))
                self.update_keys_from_config(cfg)
            except Exception:
                pass

    def update_keys_from_config(self, api_config: dict):
        gkeys = list(api_config.get("gemini_api_keys", []))
        gkey = api_config.get("gemini_api_key")
        if gkey and gkey not in gkeys:
            gkeys.insert(0, gkey)
        for k in gkeys:
            if k and not k.startswith("AIzaSy_KEY2") and "PLACEHOLDER" not in k:
                self._key_health[k] = KeyHealth(key=k, provider="gemini")
                if "gemini" in self._config.get("providers", {}):
                    if k not in self._config["providers"]["gemini"]["keys"]:
                        self._config["providers"]["gemini"]["keys"].append(k)

        or_keys = list(api_config.get("openrouter_api_keys", []))
        or_key = api_config.get("openrouter_api_key")
        if or_key and or_key not in or_keys:
            or_keys.insert(0, or_key)
        for k in or_keys:
            if k and not k.startswith("sk-or-v1-PLACEHOLDER") and "PLACEHOLDER" not in k:
                self._key_health[k] = KeyHealth(key=k, provider="openrouter")
                if "openrouter" in self._config.get("providers", {}):
                    if k not in self._config["providers"]["openrouter"]["keys"]:
                        self._config["providers"]["openrouter"]["keys"].append(k)

        grok_key = api_config.get("grok_api_key")
        if grok_key and not grok_key.startswith("xai-PLACEHOLDER") and "PLACEHOLDER" not in grok_key:
            self._key_health[grok_key] = KeyHealth(key=grok_key, provider="grok")
            if "grok" in self._config.get("providers", {}):
                if grok_key not in self._config["providers"]["grok"]["keys"]:
                    self._config["providers"]["grok"]["keys"].insert(0, grok_key)

    def _load_routing_memory(self):
        if ROUTING_MEMORY_PATH.exists():
            try:
                mem = json.loads(ROUTING_MEMORY_PATH.read_text(encoding="utf-8"))
                for k, stats in mem.items():
                    if k in self._key_health:
                        self._key_health[k].failures = stats.get("failures", 0)
                        self._key_health[k].successes = stats.get("successes", 0)
                        self._key_health[k].avg_latency_ms = stats.get("avg_latency_ms", 0.0)
            except Exception:
                pass

    def _save_routing_memory(self):
        try:
            mem = {
                k: {
                    "provider": kh.provider,
                    "failures": kh.failures,
                    "successes": kh.successes,
                    "avg_latency_ms": round(kh.avg_latency_ms, 2),
                    "is_blocked": kh.is_blocked
                }
                for k, kh in self._key_health.items()
            }
            ROUTING_MEMORY_PATH.write_text(json.dumps(mem, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_next_key(self, provider_id: str) -> Optional[str]:
        """Return the next available key for a provider using round-robin / health ranking."""
        p_info = self._config.get("providers", {}).get(provider_id, {})
        keys = p_info.get("keys", [])

        valid_keys = [
            k for k in keys
            if k in self._key_health and self._key_health[k].is_available()
        ]

        if not valid_keys:
            # Fallback to any non-placeholder key
            valid_keys = [k for k in keys if k and "PLACEHOLDER" not in k]

        if not valid_keys:
            return None

        # Sort by lowest latency & fewest failures
        valid_keys.sort(key=lambda k: (self._key_health[k].failures, self._key_health[k].avg_latency_ms))
        return valid_keys[0]

    # ── Master Completion Engine with Sub-Millisecond Failover ────────────────
    def generate(self, prompt: str, system_instruction: str = "", preferred_provider: str | None = None) -> LLMResponse:
        """
        Generate completion using the preferred provider, with automatic sub-millisecond
        failover across all 12 keys & 4 providers (Gemini -> Grok -> OpenRouter -> HuggingFace).
        """
        from memory.conversation_context import context_store

        providers_order = list(self.PROVIDER_PRIORITY)
        active_p = self._config.get("active_provider")
        target_p = preferred_provider or active_p
        if target_p and target_p in providers_order:
            providers_order.remove(target_p)
            providers_order.insert(0, target_p)

        last_error = "No available LLM providers configured."

        for p_id in providers_order:
            p_info = self._config.get("providers", {}).get(p_id, {})
            model = p_info.get("model", "")

            # Try up to 3 keys per provider
            for _ in range(len(p_info.get("keys", []))):
                key = self.get_next_key(p_id)
                if not key:
                    break

                t0 = time.time()
                try:
                    res_text = self._call_provider_api(p_id, key, model, prompt, system_instruction)
                    latency = (time.time() - t0) * 1000

                    if key in self._key_health:
                        self._key_health[key].mark_success(latency)
                        self._save_routing_memory()

                    # Save to conversation context store
                    context_store.add_user_message(prompt)
                    context_store.add_assistant_message(res_text, provider=p_id, model=model)

                    return LLMResponse(
                        success=True,
                        text=res_text,
                        provider=p_id,
                        model=model,
                        used_key=key[:10] + "...",
                        latency_ms=round(latency, 2)
                    )

                except Exception as e:
                    latency = (time.time() - t0) * 1000
                    last_error = f"[{p_id}:{key[:8]}] Error: {e}"
                    print(f"[LLMRouter] [WARN] {last_error} -> Failing over instantly...")

                    if key in self._key_health:
                        self._key_health[key].mark_failure(e)
                        self._save_routing_memory()

        return LLMResponse(
            success=False,
            text="",
            provider="none",
            model="none",
            used_key="none",
            latency_ms=0.0,
            error=last_error
        )

    # ── Provider Adapters ──────────────────────────────────────────────────────
    def _call_provider_api(self, provider_id: str, key: str, model: str, prompt: str, system_instruction: str) -> str:
        """Dispatch API call to specific provider adapter."""
        if provider_id == "gemini":
            return self._call_gemini(key, model, prompt, system_instruction)
        elif provider_id == "grok":
            return self._call_openai_compatible("https://api.x.ai/v1/chat/completions", key, model, prompt, system_instruction)
        elif provider_id == "openrouter":
            return self._call_openai_compatible("https://openrouter.ai/api/v1/chat/completions", key, model, prompt, system_instruction)
        elif provider_id == "huggingface":
            return self._call_huggingface(key, model, prompt, system_instruction)
        else:
            raise ValueError(f"Unknown provider: {provider_id}")

    def _call_gemini(self, key: str, model: str, prompt: str, system_instruction: str) -> str:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=key, http_options={"timeout": 10000})
        g_model = model if model and "2.5-flash" not in model else "gemini-3.6-flash"
        config = types.GenerateContentConfig(system_instruction=system_instruction) if system_instruction else None
        res = client.models.generate_content(model=g_model, contents=prompt, config=config)
        return res.text.strip()

    def _call_openai_compatible(self, endpoint: str, key: str, model: str, prompt: str, system_instruction: str) -> str:
        from memory.conversation_context import context_store
        messages = context_store.to_openai_format(system_instruction)
        messages.append({"role": "user", "content": prompt})

        fallback_models = [model, "nvidia/nemotron-3-super-120b-a12b:free"]
        last_ex = None
        for m in fallback_models:
            payload = {
                "model": m,
                "messages": messages,
                "temperature": 0.7
            }
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {key}",
                    "HTTP-Referer": "https://jarvis.ai",
                    "X-Title": "JARVIS AI Assistant"
                }
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    return data["choices"][0]["message"]["content"].strip()
            except Exception as ex:
                last_ex = ex
                if "404" not in str(ex) and "400" not in str(ex):
                    raise ex
        raise last_ex or Exception("OpenAI compatible API call failed.")

    def _call_huggingface(self, key: str, model: str, prompt: str, system_instruction: str) -> str:
        from memory.conversation_context import context_store
        full_prompt = context_store.to_huggingface_prompt(system_instruction) + prompt + "\nAssistant: "
        url = f"https://api-inference.huggingface.co/models/{model}"

        payload = {
            "inputs": full_prompt,
            "parameters": {"max_new_tokens": 512, "temperature": 0.7, "return_full_text": False}
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}"
            }
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, list) and len(data) > 0:
                return data[0].get("generated_text", "").strip()
            elif isinstance(data, dict):
                return data.get("generated_text", str(data)).strip()
            return str(data)

    def get_routing_stats(self) -> dict:
        """Return memory statistics for all registered keys."""
        return {
            k: {
                "provider": kh.provider,
                "successes": kh.successes,
                "failures": kh.failures,
                "avg_latency_ms": round(kh.avg_latency_ms, 2),
                "is_blocked": kh.is_blocked
            }
            for k, kh in self._key_health.items()
        }


# Singleton
llm_router = MultiProviderLLMRouter()
