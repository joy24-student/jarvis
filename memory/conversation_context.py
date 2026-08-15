"""
JARVIS Universal Conversation Context Store
===========================================
Maintains a provider-agnostic, persistent conversation history.
Ensures seamless context continuity even when switching models mid-conversation
between Gemini, Grok, OpenRouter, and Hugging Face.
"""
from __future__ import annotations
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List

BASE_DIR = Path(__file__).resolve().parent.parent
CONTEXT_FILE = BASE_DIR / "config" / "conversation_history.json"
CONTEXT_FILE.parent.mkdir(parents=True, exist_ok=True)


@dataclass
class Message:
    role: str       # "user" | "assistant" | "system"
    content: str
    timestamp: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }


class ConversationContextStore:
    """
    Universal, provider-agnostic conversation context store.
    Formats conversation history for any target LLM API format.
    """

    def __init__(self, max_history: int = 50):
        self.max_history = max_history
        self._history: List[Message] = []
        self._load()

    def _load(self):
        if CONTEXT_FILE.exists():
            try:
                data = json.loads(CONTEXT_FILE.read_text(encoding="utf-8"))
                for msg in data:
                    self._history.append(Message(
                        role=msg["role"],
                        content=msg["content"],
                        timestamp=msg.get("timestamp", time.time()),
                        metadata=msg.get("metadata", {})
                    ))
            except Exception:
                pass

    def save(self):
        try:
            data = [m.to_dict() for m in self._history[-self.max_history:]]
            CONTEXT_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            print(f"[ContextStore] Save error: {e}")

    def add_user_message(self, content: str, metadata: dict | None = None):
        self._history.append(Message(role="user", content=content, metadata=metadata or {}))
        self.save()

    def add_assistant_message(self, content: str, provider: str = "", model: str = "", metadata: dict | None = None):
        meta = metadata or {}
        meta.update({"provider": provider, "model": model})
        self._history.append(Message(role="assistant", content=content, metadata=meta))
        self.save()

    def clear(self):
        self._history.clear()
        self.save()

    def get_messages(self, limit: int | None = None) -> List[Message]:
        if limit:
            return self._history[-limit:]
        return self._history

    # ── API Format Adapters ───────────────────────────────────────────────────
    def to_openai_format(self, system_instruction: str = "") -> List[dict]:
        """Convert history to standard OpenAI / Grok / OpenRouter message format."""
        formatted = []
        if system_instruction:
            formatted.append({"role": "system", "content": system_instruction})
        for msg in self._history:
            formatted.append({"role": msg.role, "content": msg.content})
        return formatted

    def to_gemini_format(self) -> List[dict]:
        """Convert history to Google GenAI Content format."""
        formatted = []
        for msg in self._history:
            role = "user" if msg.role == "user" else "model"
            formatted.append({
                "role": role,
                "parts": [{"text": msg.content}]
            })
        return formatted

    def to_huggingface_prompt(self, system_instruction: str = "") -> str:
        """Convert history to formatted text prompt for HuggingFace models."""
        prompt = ""
        if system_instruction:
            prompt += f"System: {system_instruction}\n\n"
        for msg in self._history:
            role_label = "User" if msg.role == "user" else "Assistant"
            prompt += f"{role_label}: {msg.content}\n"
        prompt += "Assistant: "
        return prompt


# Singleton
context_store = ConversationContextStore()
