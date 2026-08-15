import concurrent.futures
import time
from typing import Any, Callable, Dict, List, Optional, Set

from models.workflow import Workflow
from models.node import WorkflowNode
from .variable_context import VariableContext
from .node_executor import NodeExecutor

class WorkflowEngine:
    """Event-driven engine that executes Workflow graph DAGs with parallel execution, breakpoint debugging, variable context, and speed control."""
    def __init__(self, speed_multiplier: float = 1.0):
        self.speed_multiplier = speed_multiplier
        self.paused = False
        self.cancelled = False
        self.breakpoints: Set[str] = set()

    def toggle_breakpoint(self, node_id: str):
        if node_id in self.breakpoints:
            self.breakpoints.remove(node_id)
        else:
            self.breakpoints.add(node_id)

    def execute_workflow(
        self,
        workflow: Workflow,
        start_node_id: Optional[str] = None,
        context: Optional[VariableContext] = None,
        on_node_start: Optional[Callable[[str], None]] = None,
        on_node_finish: Optional[Callable[[str, bool, str], None]] = None,
        on_breakpoint_hit: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """Executes a workflow graph with parallel execution, breakpoint pause, and variable context."""
        ctx = context or VariableContext()
        for vname, vobj in workflow.variables.items():
            ctx.set(vname, vobj.value)

        if start_node_id and start_node_id in workflow.nodes:
            queue = [start_node_id]
        else:
            incoming = {e.to_node for e in workflow.edges}
            queue = [nid for nid in workflow.nodes if nid not in incoming]
            if not queue and workflow.nodes:
                queue = [list(workflow.nodes.keys())[0]]

        visited: Set[str] = set()
        thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4)

        while queue and not self.cancelled:
            while self.paused and not self.cancelled:
                time.sleep(0.1)

            curr_id = queue.pop(0)
            if curr_id in visited or curr_id not in workflow.nodes:
                continue

            node = workflow.nodes[curr_id]
            visited.add(curr_id)

            # Check if breakpoint hit
            if curr_id in self.breakpoints or getattr(node, "has_breakpoint", False):
                self.paused = True
                if on_breakpoint_hit:
                    on_breakpoint_hit(curr_id)
                while self.paused and not self.cancelled:
                    time.sleep(0.1)

            if on_node_start:
                on_node_start(curr_id)

            delay = 0.25 / max(0.1, self.speed_multiplier)
            time.sleep(delay)

            # Execute node
            success, out_port, result = NodeExecutor.execute(node, ctx)

            if on_node_finish:
                on_node_finish(curr_id, success, str(result))

            # ── Loop node: repeat via 'loop' port, exit via 'done' ──────────
            if node.node_type == "loop" and success:
                loop_key = f"__loop_{curr_id}"
                count    = int(node.config.get("count", 1))
                iteration = ctx.get(loop_key, 0) + 1
                ctx.set(loop_key, iteration)
                if iteration < count:
                    out_port = "loop"    # stay in loop
                else:
                    ctx.set(loop_key, 0)  # reset
                    out_port = "done"     # exit loop
                    visited.discard(curr_id)  # allow re-entry if nested

            # ── Find next edges matching the resolved output port ────────────
            next_edges = [
                e for e in workflow.edges
                if e.from_node == curr_id and (
                    e.from_port == out_port          # exact match (true/false/loop/done)
                    or (e.from_port == "out" and out_port not in ("true", "false", "loop", "done"))
                )
            ]

            # Support parallel branch execution for multi-output nodes
            if len(next_edges) > 1:
                futures = []
                for edge in next_edges:
                    if edge.to_node not in visited:
                        target_node = workflow.nodes.get(edge.to_node)
                        if target_node:
                            futures.append(
                                thread_pool.submit(NodeExecutor.execute, target_node, ctx))
                            visited.add(edge.to_node)
                concurrent.futures.wait(futures)
            else:
                for edge in next_edges:
                    # Loop 'loop' port: don't add to visited so it can re-run
                    if out_port == "loop":
                        queue.insert(0, edge.to_node)
                    elif edge.to_node not in visited:
                        queue.append(edge.to_node)

        thread_pool.shutdown(wait=False)
        return ctx.all_vars()
