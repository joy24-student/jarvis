"""
ui package — exports for the JARVIS Mark XXXIX UI components.
"""
from .macro_editor import MacroStepEditorDialog
from .screen_overlay import ScreenAreaCaptureOverlay
from .workflow_config_panel import WorkflowConfigSidebar
from .workflow_canvas import WorkflowCanvasWidget
from .node_item import NodeGraphicsItem, PortItem, NodeSignals
from .wire_item import WireGraphicsItem, DragWireItem
from .flow_scene import FlowGraphScene, FlowGraphView
from .icon_manager import TablerIcon

from ui_main import (
    JarvisUI,
    MainWindow,
    FloatingJarvisWidget,
    FloatingMacroRecorderWidget,
    SetupOverlay,
    HudCanvas,
    LogWidget,
    FileDropZone
)

__all__ = [
    # Main UI
    "JarvisUI",
    "MainWindow",
    "FloatingJarvisWidget",
    "FloatingMacroRecorderWidget",
    "SetupOverlay",
    "HudCanvas",
    "LogWidget",
    "FileDropZone",
    # Canvas
    "WorkflowCanvasWidget",
    "WorkflowConfigSidebar",
    "FlowGraphScene",
    "FlowGraphView",
    "NodeGraphicsItem",
    "PortItem",
    "NodeSignals",
    "WireGraphicsItem",
    "DragWireItem",
    # Utilities
    "MacroStepEditorDialog",
    "ScreenAreaCaptureOverlay",
    "TablerIcon",
]
