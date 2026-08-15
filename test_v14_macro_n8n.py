import sys
import unittest
from PyQt6.QtWidgets import QApplication

from models.workflow import Workflow
from models.node import WorkflowNode
from models.edge import WorkflowEdge
from automation_platform.node_registry import NodeRegistry
from automation_platform.condition_watcher import WatcherRegistry, ChatGPTResponseWatcher, FormSubmitWatcher
from ui.macro_editor import SingleStepEditDialog, MacroStepEditorDialog
from ui.workflow_canvas import WorkflowCanvasWidget

app = QApplication.instance() or QApplication(sys.argv)

class TestV14MacroAndN8NCanvas(unittest.TestCase):

    def test_condition_watchers(self):
        chatgpt_watcher = WatcherRegistry.get("chatgpt")
        self.assertIsNotNone(chatgpt_watcher)
        self.assertTrue(isinstance(chatgpt_watcher, ChatGPTResponseWatcher))

        form_watcher = WatcherRegistry.get("form_submit")
        self.assertIsNotNone(form_watcher)
        self.assertTrue(isinstance(form_watcher, FormSubmitWatcher))

    def test_macro_step_editor(self):
        sample_steps = [
            {"kind": "click", "data": {"x": 100, "y": 200}, "delay": 0.5},
            {"kind": "type", "data": {"text": "hello"}, "delay": 1.0}
        ]
        dlg = MacroStepEditorDialog("TestMacro", sample_steps)
        self.assertEqual(len(dlg._steps), 2)
        
        # Test step deletion
        dlg._step_list.setCurrentRow(0)
        dlg._delete_selected()
        self.assertEqual(len(dlg._steps), 1)

    def test_n8n_canvas_and_wiring(self):
        wf = Workflow("Test N8N Graph")
        spec_trigger = NodeRegistry.get("trigger_timer")
        spec_ai = NodeRegistry.get("ai_text")
        
        n1 = spec_trigger.create_instance(x=100, y=100)
        n2 = spec_ai.create_instance(x=400, y=100)
        
        wf.add_node(n1)
        wf.add_node(n2)
        
        # Add wire connection
        edge = WorkflowEdge(from_node=n1.id, from_port="out", to_node=n2.id, to_port="in")
        wf.edges.append(edge)
        
        canvas = WorkflowCanvasWidget(wf)
        self.assertIn(n1.id, canvas.flow_view.flow_scene._node_items)
        self.assertIn(n2.id, canvas.flow_view.flow_scene._node_items)
        self.assertEqual(len(canvas.workflow.edges), 1)

if __name__ == "__main__":
    unittest.main()
