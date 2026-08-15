import json
import re
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent.parent
KNOWLEDGE_BASE_FILE = BASE_DIR / "config" / "site_knowledge_base.json"

class AITrainingEngine:
    def __init__(self):
        self._ensure_knowledge_base()

    def _ensure_knowledge_base(self):
        if not KNOWLEDGE_BASE_FILE.exists():
            KNOWLEDGE_BASE_FILE.parent.mkdir(parents=True, exist_ok=True)
            initial_data = {
                "version": 4,
                "trained_domains": {},
                "global_patterns": {
                    "common_buttons": {
                        "submit": ["run", "submit", "send", "generate", "execute"],
                        "cancel": ["stop", "cancel", "pause"],
                        "copy": ["copy", "clipboard"]
                    }
                }
            }
            KNOWLEDGE_BASE_FILE.write_text(json.dumps(initial_data, indent=2), encoding="utf-8")

    def load_knowledge_base(self) -> dict:
        self._ensure_knowledge_base()
        try:
            return json.loads(KNOWLEDGE_BASE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {"version": 4, "trained_domains": {}, "global_patterns": {}}

    def train_from_macro_session(self, macro_data: dict) -> dict:
        """
        Ingests a recorded macro session with steps and user action reasoning descriptions.
        Trains domain-specific button locators, scroll offsets, and action intentions.
        """
        kb = self.load_knowledge_base()
        steps = macro_data.get("steps", [])
        
        trained_count = 0
        for step in steps:
            url = step.get("url", "")
            if not url:
                continue

            # Extract domain e.g. aistudio.google.com, chatgpt.com, docs.google.com
            domain_match = re.search(r'https?://([^/]+)', url)
            if not domain_match:
                continue

            domain = domain_match.group(1).lower()
            if domain not in kb["trained_domains"]:
                kb["trained_domains"][domain] = {
                    "last_trained": datetime.now().isoformat(),
                    "total_patterns": 0,
                    "action_patterns": []
                }

            # Ingest step action, selectors, scroll offset, and human reason description
            pattern_entry = {
                "type": step.get("type"),
                "selectors": step.get("selectors"),
                "text": step.get("text"),
                "scroll_offset": step.get("scroll_offset", 0),
                "reason_description": step.get("reason_description", step.get("text", "")),
                "timestamp": datetime.now().isoformat()
            }

            kb["trained_domains"][domain]["action_patterns"].append(pattern_entry)
            kb["trained_domains"][domain]["total_patterns"] += 1
            kb["trained_domains"][domain]["last_trained"] = datetime.now().isoformat()
            trained_count += 1

        KNOWLEDGE_BASE_FILE.write_text(json.dumps(kb, indent=2), encoding="utf-8")
        print(f"[AI Training Engine] Trained {trained_count} new action reason patterns across domains!")
        return kb

    def query_domain_knowledge(self, domain: str, intention_text: str = "") -> list[dict]:
        """
        Queries trained knowledge base for a specific domain and action intention.
        """
        kb = self.load_knowledge_base()
        domain = domain.lower()
        if domain not in kb["trained_domains"]:
            return []

        patterns = kb["trained_domains"][domain]["action_patterns"]
        if not intention_text:
            return patterns

        # Perform semantic/keyword matching against action reasons
        matched = []
        words = set(re.findall(r'\w+', intention_text.lower()))
        for p in patterns:
            reason = (p.get("reason_description") or "").lower()
            text = (p.get("text") or "").lower()
            score = sum(1 for w in words if w in reason or w in text)
            if score > 0:
                matched.append((score, p))

        matched.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in matched]

ai_training_engine = AITrainingEngine()
