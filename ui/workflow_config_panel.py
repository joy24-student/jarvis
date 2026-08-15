"""
WorkflowConfigSidebar — Rich per-node configuration panel.
Opens on double-click of a node. Shows type-specific field widgets.
"""
from __future__ import annotations
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QColor
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea,
    QSizePolicy, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)

from models.node import NodePort, WorkflowNode
from automation_platform.node_registry import NodeRegistry


# ─────────────────────────────────────────────────────────────────────────────
# Field type hints — each node type maps to a dict of {key: field_spec}
# field_spec = ("type", *options)
#   "text"     → single-line
#   "textarea" → multi-line ({{var}} aware)
#   "int"      → spinner (min, max, default)
#   "float"    → float spinner
#   "bool"     → checkbox
#   "select"   → dropdown (choices list)
#   "region"   → [x,y,w,h] region picker
#   "hotkey"   → key capture
# ─────────────────────────────────────────────────────────────────────────────
NODE_FIELD_SPECS: Dict[str, Dict[str, tuple]] = {
    "trigger_timer": {
        "interval_seconds": ("int", 1, 86400, 60),
        "cron":             ("text",),
    },
    "trigger_hotkey": {
        "hotkey": ("text",),
    },
    "trigger_screen": {
        "prompt":       ("textarea",),
        "region":       ("region",),
        "timeout":      ("int", 1, 300, 15),
    },
    "trigger_ai_screen": {
        "prompt":       ("textarea",),
        "region":       ("region",),
        "interval_ms":  ("int", 500, 30000, 2000),
        "timeout":      ("int", 1, 3600, 60),
    },
    "trigger_clipboard": {
        "prompt":       ("textarea",),
        "output_var":   ("text",),
    },
    "macro_run": {
        "macro_name": ("text",),
        "speed":      ("float", 0.1, 10.0, 1.0),
    },
    "mouse_click": {
        "x":          ("int", 0, 7680, 500),
        "y":          ("int", 0, 4320, 500),
        "button":     ("select", ["left", "right", "middle"]),
        "click_type": ("select", ["single", "double"]),
    },
    "vision_click": {
        "target":     ("text",),
        "mode":       ("select", ["auto", "text", "icon", "tab"]),
        "wait_after": ("float", 0.0, 60.0, 1.0),
    },
    "type_text": {
        "text": ("textarea",),
        "mode": ("select", ["paste", "type"]),
    },
    "screen_capture": {
        "region":   ("region",),
        "save_var": ("text",),
    },
    "ai_vision": {
        "prompt":     ("textarea",),
        "region":     ("region",),
        "output_var": ("text",),
    },
    "ai_text": {
        "prompt":     ("textarea",),
        "output_var": ("text",),
    },
    "file_read": {
        "file_path":  ("text",),
        "output_var": ("text",),
    },
    "file_write": {
        "file_path": ("text",),
        "content":   ("textarea",),
        "append":    ("bool",),
    },
    "http_request": {
        "url":        ("text",),
        "method":     ("select", ["GET", "POST", "PUT", "DELETE", "PATCH"]),
        "body":       ("textarea",),
        "headers":    ("textarea",),
        "output_var": ("text",),
    },
    "notify_telegram": {
        "message": ("textarea",),
    },
    "set_variable": {
        "var_name":   ("text",),
        "expression": ("textarea",),
    },
    "create_variable": {
        "var_name":  ("text",),
        "var_value": ("textarea",),
        "var_type":  ("select", ["string", "int", "float", "bool", "list", "dict"]),
    },
    "condition_if": {
        "expression": ("textarea",),
    },
    "smart_wait": {
        "watcher": ("select", ["chatgpt", "vision", "ocr", "pixel",
                                "browser", "form_submit", "window", "file"]),
        "prompt":  ("textarea",),
        "region":  ("region",),
        "timeout": ("int", 1, 600, 15),
    },
    "wait_fixed": {
        "seconds": ("float", 0.1, 3600.0, 2.0),
    },
    "loop": {
        "count":        ("int", 1, 10000, 5),
        "array_var":    ("text",),
    },
    "browser_reader": {
        "target_element": ("text",),
        "output_var":     ("text",),
    },
    "form_load_waiter": {
        "form_id": ("text",),
        "timeout": ("int", 1, 300, 15),
    },
    "user_response_collector": {
        "prompt":     ("textarea",),
        "output_var": ("text",),
    },
    "ai_action_receiver": {
        "channel":    ("text",),
        "output_var": ("text",),
    },
    "ai_action_executor": {
        "action_var": ("text",),
    },
    "json_parse": {
        "input_var":  ("text",),
        "json_path":  ("text",),
        "output_var": ("text",),
    },
    "screen_region_picker": {
        "region":     ("region",),
        "output_var": ("text",),
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# WorkflowConfigSidebar
# ─────────────────────────────────────────────────────────────────────────────
class WorkflowConfigSidebar(QWidget):
    config_changed = pyqtSignal(str, dict)  # node_id, new_config
    node_deleted   = pyqtSignal(str)        # node_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(310)
        self.setStyleSheet(
            "QWidget{background:#010d14;color:#8ffcff;font-family:'Segoe UI';}"
            "QLabel{color:#8ffcff;font-size:12px;}"
            "QLineEdit,QTextEdit{background:#001f2e;color:#d8f8ff;"
            "border:1px solid #0d3347;border-radius:4px;padding:4px;font-size:11px;}"
            "QLineEdit:focus,QTextEdit:focus{border:1px solid #00d4ff;}"
            "QComboBox{background:#001f2e;color:#d8f8ff;border:1px solid #0d3347;"
            "border-radius:4px;padding:3px 6px;font-size:11px;}"
            "QSpinBox,QDoubleSpinBox{background:#001f2e;color:#d8f8ff;"
            "border:1px solid #0d3347;border-radius:4px;padding:3px;}"
            "QCheckBox{color:#8ffcff;font-size:11px;}"
            "QPushButton{background:#011520;color:#00d4ff;border:1px solid #0d3347;"
            "border-radius:4px;padding:4px 8px;font-size:11px;}"
            "QPushButton:hover{background:#012436;border-color:#00d4ff;}"
        )
        self._node: Optional[WorkflowNode] = None
        self._widgets: Dict[str, QWidget] = {}
        self._build_ui()
        self.hide()

    def _build_ui(self):
        from ui.icon_manager import TablerIcon
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        # Header
        hdr = QHBoxLayout()
        self._title = QLabel("⚙ NODE CONFIG")
        self._title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self._title.setStyleSheet("color:#00d4ff;")
        hdr.addWidget(self._title, stretch=1)
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet(
            "background:#1a0005;color:#ff3355;border:1px solid #660018;"
            "border-radius:12px;font-weight:bold;")
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#0d3347;")
        lay.addWidget(sep)

        # Doc label
        self._doc = QLabel("")
        self._doc.setWordWrap(True)
        self._doc.setFont(QFont("Segoe UI", 8))
        self._doc.setStyleSheet(
            "color:#5ab8cc;background:#001520;padding:6px;border-radius:4px;")
        lay.addWidget(self._doc)

        # Scroll area for fields
        self._form_w  = QWidget()
        self._form_lay = QFormLayout(self._form_w)
        self._form_lay.setSpacing(7)
        self._form_lay.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        scroll = QScrollArea()
        scroll.setWidget(self._form_w)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;}")
        lay.addWidget(scroll, stretch=1)

        # Actions
        act_row = QHBoxLayout()
        from ui.icon_manager import TablerIcon
        apply_btn = QPushButton("Apply")
        apply_btn.setIcon(TablerIcon.get_icon("check", 14, "#00ff88"))
        apply_btn.setStyleSheet(
            "background:#003a25;color:#00ff88;border:1px solid #00aa55;"
            "border-radius:4px;padding:4px 10px;")
        apply_btn.clicked.connect(self._apply)
        act_row.addWidget(apply_btn)

        del_btn = QPushButton("Delete Node")
        del_btn.setIcon(TablerIcon.get_icon("trash", 14, "#ff3355"))
        del_btn.setStyleSheet(
            "background:#1a0005;color:#ff3355;border:1px solid #660018;"
            "border-radius:4px;padding:4px 10px;")
        del_btn.clicked.connect(self._delete)
        act_row.addWidget(del_btn)
        lay.addLayout(act_row)

    def load_node(self, node: WorkflowNode):
        self._node = node
        spec = NodeRegistry.get(node.node_type)
        self._title.setText(f"⚙  {node.title}")
        self._doc.setText(spec.description if spec else node.node_type)

        # Clear form
        while self._form_lay.rowCount():
            self._form_lay.removeRow(0)
        self._widgets.clear()

        field_specs = NODE_FIELD_SPECS.get(node.node_type, {})

        for key, val in node.config.items():
            spec_tuple = field_specs.get(key, ("text",))
            w = self._make_widget(key, val, spec_tuple, node)
            if w:
                lbl = QLabel(key.replace("_", " ").title() + ":")
                lbl.setFont(QFont("Segoe UI", 8))
                self._form_lay.addRow(lbl, w)
                self._widgets[key] = w

        self.show()
        self.raise_()

    def _make_widget(self, key: str, val: Any, spec: tuple,
                     node: WorkflowNode) -> Optional[QWidget]:
        ftype = spec[0]

        if ftype == "text":
            w = QLineEdit(str(val))
            w.setToolTip("Supports {{variable}} syntax")
            return w

        elif ftype == "textarea":
            w = QTextEdit()
            w.setPlainText(str(val))
            w.setMinimumHeight(70)
            w.setMaximumHeight(140)
            w.setToolTip("Supports {{variable}} syntax")
            return w

        elif ftype == "int":
            _, lo, hi, default = (spec + (0, 999999, 0))[:4]
            w = QSpinBox()
            w.setRange(int(lo), int(hi))
            try:
                w.setValue(int(val))
            except Exception:
                w.setValue(int(default))
            return w

        elif ftype == "float":
            _, lo, hi, default = (spec + (0.0, 9999.0, 1.0))[:4]
            w = QDoubleSpinBox()
            w.setRange(float(lo), float(hi))
            w.setSingleStep(0.1)
            try:
                w.setValue(float(val))
            except Exception:
                w.setValue(float(default))
            return w

        elif ftype == "bool":
            w = QCheckBox()
            w.setChecked(bool(val))
            return w

        elif ftype == "select":
            choices = list(spec[1]) if len(spec) > 1 else []
            w = QComboBox()
            w.addItems(choices)
            if str(val) in choices:
                w.setCurrentText(str(val))
            return w

        elif ftype == "region":
            return RegionWidget(val, node)

        return QLineEdit(str(val))

    def _read_widget(self, w: QWidget) -> Any:
        if isinstance(w, QLineEdit):
            return w.text().strip()
        if isinstance(w, QTextEdit):
            return w.toPlainText().strip()
        if isinstance(w, QSpinBox):
            return w.value()
        if isinstance(w, QDoubleSpinBox):
            return w.value()
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if isinstance(w, QComboBox):
            return w.currentText()
        if isinstance(w, RegionWidget):
            return w.region()
        return str(w.text() if hasattr(w, "text") else "")

    def _apply(self):
        if not self._node:
            return
        new_cfg: Dict[str, Any] = {}
        for key, w in self._widgets.items():
            new_cfg[key] = self._read_widget(w)
        self._node.config = new_cfg
        self.config_changed.emit(self._node.id, new_cfg)

    def _delete(self):
        if self._node:
            self.node_deleted.emit(self._node.id)
            self.hide()


# ─────────────────────────────────────────────────────────────────────────────
# RegionWidget — [x, y, w, h] editor + screen pick button
# ─────────────────────────────────────────────────────────────────────────────
class RegionWidget(QWidget):
    def __init__(self, value: Any, node: WorkflowNode, parent=None):
        super().__init__(parent)
        self._node = node
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        self._edit = QLineEdit()
        self._edit.setToolTip("Format: x,y,w,h  (leave empty for full screen)")
        if isinstance(value, (list, tuple)) and len(value) == 4:
            self._edit.setText(",".join(str(int(v)) for v in value))
        elif isinstance(value, str):
            self._edit.setText(value)
        lay.addWidget(self._edit, stretch=1)

        pick_btn = QPushButton("Pick")
        pick_btn.setFixedWidth(44)
        pick_btn.setStyleSheet(
            "background:#002d44;color:#00d4ff;border:1px solid #0d6680;"
            "border-radius:4px;padding:2px 4px;")
        pick_btn.setToolTip("Click to draw a region on screen (Ctrl+Shift+S)")
        pick_btn.clicked.connect(self._pick)
        lay.addWidget(pick_btn)

    def _pick(self):
        try:
            from ui.screen_overlay import ScreenAreaCaptureOverlay
            self._overlay = ScreenAreaCaptureOverlay()
            self._overlay.region_captured.connect(self._on_captured)
            self._overlay.start_capture()
        except Exception:
            pass

    def _on_captured(self, region: tuple):
        if region and len(region) == 4:
            self._edit.setText(",".join(str(int(v)) for v in region))

    def region(self) -> Any:
        txt = self._edit.text().strip()
        if not txt:
            return None
        try:
            parts = [int(p.strip()) for p in txt.split(",")]
            if len(parts) == 4:
                return parts
        except ValueError:
            pass
        return txt
