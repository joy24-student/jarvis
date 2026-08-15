import uuid
from typing import Any, Dict, Optional

class WorkflowEdge:
    """Represents a directional connection between two nodes in the workflow canvas."""
    def __init__(
        self,
        from_node: str,
        from_port: str,
        to_node: str,
        to_port: str,
        edge_id: Optional[str] = None,
        label: Optional[str] = None
    ):
        self.id = edge_id or str(uuid.uuid4())[:8]
        self.from_node = from_node
        self.from_port = from_port
        self.to_node = to_node
        self.to_port = to_port
        self.label = label or ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "from_node": self.from_node,
            "from_port": self.from_port,
            "to_node": self.to_node,
            "to_port": self.to_port,
            "label": self.label
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowEdge":
        return cls(
            from_node=data.get("from_node", ""),
            from_port=data.get("from_port", "out"),
            to_node=data.get("to_node", ""),
            to_port=data.get("to_port", "in"),
            edge_id=data.get("id"),
            label=data.get("label", "")
        )
