import threading
from PyQt6.QtCore import QObject, pyqtSignal

from models.workflow import Workflow
from .workflow_engine import WorkflowEngine
from .variable_context import VariableContext

class WorkflowRunner(QObject):
    """PyQt6 wrapper to run WorkflowEngine asynchronously and report progress signals."""
    node_started = pyqtSignal(str)              # node_id
    node_finished = pyqtSignal(str, bool, str)   # node_id, success, message
    workflow_finished = pyqtSignal(bool, dict)  # success, final_variables

    def __init__(self, parent=None):
        super().__init__(parent)
        self.engine = WorkflowEngine()
        self._thread: threading.Thread | None = None

    def set_speed(self, speed: float):
        self.engine.speed_multiplier = speed

    def pause(self, paused: bool):
        self.engine.paused = paused

    def stop(self):
        self.engine.cancelled = True

    def run_workflow(self, workflow: Workflow, context: VariableContext = None):
        self.engine.cancelled = False
        self.engine.paused = False

        def _worker():
            try:
                vars_res = self.engine.execute_workflow(
                    workflow=workflow,
                    context=context,
                    on_node_start=lambda nid: self.node_started.emit(nid),
                    on_node_finish=lambda nid, ok, msg: self.node_finished.emit(nid, ok, msg)
                )
                self.workflow_finished.emit(True, vars_res)
            except Exception as e:
                self.workflow_finished.emit(False, {"error": str(e)})

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()
