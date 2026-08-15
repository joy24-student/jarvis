# actions/vision/actions/permission_gate.py
from __future__ import annotations

class PermissionGate:
    """Security Trust Boundary Gate for high-trust visual actions (purchases, deletions, system settings)."""
    
    HIGH_TRUST_KEYWORDS = ["delete", "remove", "buy", "purchase", "confirm order", "format", "shutdown"]

    def requires_confirmation(self, action_description: str) -> bool:
        desc_lower = action_description.lower()
        return any(k in desc_lower for k in self.HIGH_TRUST_KEYWORDS)

permission_gate = PermissionGate()
