import datetime
import uuid
from typing import Any, Dict, List, Optional

from .node import WorkflowNode
from .edge import WorkflowEdge

class WorkflowVariable:
    def __init__(self, name: str, value: Any, var_type: str = "string", description: str = ""):
        self.name = name
        self.value = value
        self.var_type = var_type
        self.description = description

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "var_type": self.var_type,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowVariable":
        return cls(
            name=data.get("name", "var"),
            value=data.get("value", ""),
            var_type=data.get("var_type", "string"),
            description=data.get("description", "")
        )


class Workflow:
    """Represents a complete visual automation workflow graph."""
    def __init__(
        self,
        name: str = "New Workflow",
        workflow_id: Optional[str] = None,
        description: str = "",
        enabled: bool = True,
        nodes: Optional[List[WorkflowNode]] = None,
        edges: Optional[List[WorkflowEdge]] = None,
        variables: Optional[List[WorkflowVariable]] = None,
        version: int = 1
    ):
        self.id = workflow_id or str(uuid.uuid4())
        self.name = name
        self.description = description
        self.enabled = enabled
        self.version = version
        self.created_at = datetime.datetime.now().isoformat()
        self.updated_at = self.created_at
        
        self.nodes: Dict[str, WorkflowNode] = {n.id: n for n in (nodes or [])}
        self.edges: List[WorkflowEdge] = edges or []
        self.variables: Dict[str, WorkflowVariable] = {v.name: v for v in (variables or [])}

    def add_node(self, node: WorkflowNode):
        self.nodes[node.id] = node
        self.updated_at = datetime.datetime.now().isoformat()

    def remove_node(self, node_id: str):
        if node_id in self.nodes:
            del self.nodes[node_id]
            # Remove associated edges
            self.edges = [e for e in self.edges if e.from_node != node_id and e.to_node != node_id]
            self.updated_at = datetime.datetime.now().isoformat()

    def add_edge(self, edge: WorkflowEdge):
        # Prevent duplicate edges
        for e in self.edges:
            if (e.from_node == edge.from_node and e.from_port == edge.from_port and
                e.to_node == edge.to_node and e.to_port == edge.to_port):
                return
        self.edges.append(edge)
        self.updated_at = datetime.datetime.now().isoformat()

    def remove_edge(self, edge_id: str):
        self.edges = [e for e in self.edges if e.id != edge_id]
        self.updated_at = datetime.datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "enabled": self.enabled,
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict() for e in self.edges],
            "variables": [v.to_dict() for v in self.variables.values()]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Workflow":
        wf = cls(
            name=data.get("name", "Untitled Workflow"),
            workflow_id=data.get("id"),
            description=data.get("description", ""),
            enabled=data.get("enabled", True),
            version=data.get("version", 1)
        )
        wf.created_at = data.get("created_at", wf.created_at)
        wf.updated_at = data.get("updated_at", wf.updated_at)
        
        for nd in data.get("nodes", []):
            node = WorkflowNode.from_dict(nd)
            wf.nodes[node.id] = node
            
        for ed in data.get("edges", []):
            wf.edges.append(WorkflowEdge.from_dict(ed))
            
        for vd in data.get("variables", []):
            v = WorkflowVariable.from_dict(vd)
            wf.variables[v.name] = v
            
        return wf
