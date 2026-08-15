import uuid
from typing import Any, Dict, List, Optional

class NodePort:
    def __init__(self, name: str, port_type: str = "flow", label: str = ""):
        self.name = name          # e.g., 'in', 'out', 'true', 'false'
        self.port_type = port_type# 'flow', 'data', 'string', 'boolean'
        self.label = label or name

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "port_type": self.port_type, "label": self.label}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NodePort":
        return cls(data["name"], data.get("port_type", "flow"), data.get("label", ""))


class WorkflowNode:
    """Represents an executable node in a visual workflow."""
    def __init__(
        self,
        node_type: str,
        title: str,
        x: float = 100.0,
        y: float = 100.0,
        node_id: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        inputs: Optional[List[NodePort]] = None,
        outputs: Optional[List[NodePort]] = None,
        category: str = "General",
        icon: str = "⚡"
    ):
        self.id = node_id or f"node_{str(uuid.uuid4())[:8]}"
        self.node_type = node_type
        self.title = title
        self.x = x
        self.y = y
        self.category = category
        self.icon = icon
        self.config = config or {}
        
        # Ports
        self.inputs = inputs if inputs is not None else [NodePort("in", "flow", "In")]
        self.outputs = outputs if outputs is not None else [NodePort("out", "flow", "Out")]
        
        # Execution State (transient)
        self.status = "idle"  # 'idle', 'running', 'success', 'error', 'breakpoint'
        self.error_msg = ""
        self.last_output: Any = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.node_type,
            "title": self.title,
            "x": self.x,
            "y": self.y,
            "category": self.category,
            "icon": self.icon,
            "config": self.config,
            "inputs": [p.to_dict() for p in self.inputs],
            "outputs": [p.to_dict() for p in self.outputs],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowNode":
        inputs = [NodePort.from_dict(p) for p in data.get("inputs", [])]
        outputs = [NodePort.from_dict(p) for p in data.get("outputs", [])]
        
        return cls(
            node_type=data.get("type", "unknown"),
            title=data.get("title", "Node"),
            x=float(data.get("x", 100.0)),
            y=float(data.get("y", 100.0)),
            node_id=data.get("id"),
            config=data.get("config", {}),
            inputs=inputs if inputs else None,
            outputs=outputs if outputs else None,
            category=data.get("category", "General"),
            icon=data.get("icon", "⚡")
        )
