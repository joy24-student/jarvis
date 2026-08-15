import json
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget
)

class SingleStepEditDialog(QDialog):
    """Dialog for editing individual step parameters (coordinates, delay, text, keys)."""
    def __init__(self, step: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Edit Step — {step.get('kind', 'step').upper()}")
        self.setMinimumWidth(360)
        self.setStyleSheet("""
            QDialog { background: #000c14; color: #8ffcff; }
            QLabel { color: #8ffcff; font-family: 'Courier New'; }
            QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background: #001f2e; color: #8ffcff; border: 1px solid #0d3347; border-radius: 4px; padding: 4px; font-family: 'Courier New';
            }
            QPushButton { background: #011520; color: #00d4ff; border: 1px solid #0d3347; border-radius: 4px; padding: 6px 12px; font-family: 'Courier New'; }
            QPushButton:hover { background: #012436; border: 1px solid #00d4ff; }
        """)

        self.step = dict(step)
        self.data = dict(step.get("data", {}))
        
        lay = QFormLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        self.kind_combo = QComboBox()
        self.kind_combo.addItems(["click", "dblclick", "rclick", "type", "scroll", "drag", "wait", "key", "ai_wait", "comment"])
        self.kind_combo.setCurrentText(self.step.get("kind", "click"))
        lay.addRow("Step Action:", self.kind_combo)

        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0.0, 60.0)
        self.delay_spin.setSingleStep(0.1)
        self.delay_spin.setValue(float(self.step.get("delay", 0.5)))
        lay.addRow("Delay (seconds):", self.delay_spin)

        self.x_spin = QSpinBox()
        self.x_spin.setRange(0, 3840)
        self.x_spin.setValue(int(self.data.get("x", 500)))
        lay.addRow("X Position (px):", self.x_spin)

        self.y_spin = QSpinBox()
        self.y_spin.setRange(0, 2160)
        self.y_spin.setValue(int(self.data.get("y", 500)))
        lay.addRow("Y Position (px):", self.y_spin)

        self.text_edit = QLineEdit()
        self.text_edit.setText(str(self.data.get("text", "")))
        lay.addRow("Text / Value:", self.text_edit)

        self.key_edit = QLineEdit()
        self.key_edit.setText(str(self.data.get("key", "")))
        lay.addRow("Key Name:", self.key_edit)

        btn_box = QHBoxLayout()
        save_btn = QPushButton("✓ Save Step")
        save_btn.setStyleSheet("background: #003a25; color: #00ff88; border: 1px solid #00aa55;")
        save_btn.clicked.connect(self._save)
        btn_box.addWidget(save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_box.addWidget(cancel_btn)

        lay.addRow(btn_box)

    def _save(self):
        self.step["kind"] = self.kind_combo.currentText()
        self.step["delay"] = round(self.delay_spin.value(), 2)
        self.data["x"] = self.x_spin.value()
        self.data["y"] = self.y_spin.value()
        if self.text_edit.text():
            self.data["text"] = self.text_edit.text()
        if self.key_edit.text():
            self.data["key"] = self.key_edit.text()
        self.step["data"] = self.data
        self.accept()


class MacroStepEditorDialog(QDialog):
    """Dialog for inspecting, editing, reordering, adding, and deleting macro steps with Undo/Redo support."""
    steps_updated = pyqtSignal(list)

    def __init__(self, macro_name: str, steps: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Edit Macro — {macro_name}")
        self.setMinimumSize(560, 420)
        self.setStyleSheet("""
            QDialog { background: #00080e; color: #ffffff; }
            QLabel { color: #8ffcff; font-family: 'Courier New'; font-weight: bold; }
            QPushButton { background: #002b40; color: #00d4ff; border: 1px solid #0088cc; border-radius: 4px; padding: 5px 10px; font-family: 'Courier New'; font-weight: bold; }
            QPushButton:hover { background: #004466; color: #ffffff; border: 1px solid #00d4ff; }
            QListWidget { background: #000000; border: 1.5px solid #0088cc; border-radius: 6px; color: #ffffff; font-family: 'Courier New'; font-weight: bold; }
            QListWidget::item { padding: 4px; border-bottom: 1px solid #1a1a1a; }
            QListWidget::item:selected { background: #003a52; color: #00ff9d; }
            QLineEdit, QSpinBox, QComboBox { background: #0a0a0a; color: #ffffff; border: 1px solid #0088cc; border-radius: 4px; padding: 4px; font-family: 'Courier New'; font-weight: bold; }
        """)

        self._macro_name = macro_name
        self._steps = list(steps)
        self._history = [list(steps)]
        self._history_idx = 0

        self._build_ui()
        self._setup_shortcuts()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        # Header toolbar
        hdr = QHBoxLayout()
        title = QLabel(f"▸ MACRO STEPS ({len(self._steps)})")
        title.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        hdr.addWidget(title, stretch=1)

        undo_btn = QPushButton("↶ Undo (Ctrl+Z)")
        undo_btn.clicked.connect(self._undo)
        hdr.addWidget(undo_btn)

        redo_btn = QPushButton("↷ Redo (Ctrl+Y)")
        redo_btn.clicked.connect(self._redo)
        hdr.addWidget(redo_btn)

        lay.addLayout(hdr)

        # Step list widget
        self._step_list = QListWidget()
        self._step_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._step_list.model().rowsMoved.connect(self._on_rows_moved)
        lay.addWidget(self._step_list, stretch=1)

        # Action bar
        act_row = QHBoxLayout()
        
        add_combo = QComboBox()
        add_combo.addItems([
            "Click", "Double Click", "Right Click", "Type Text",
            "Scroll", "Drag", "Wait", "Key Press", "AI Wait", "Comment"
        ])
        act_row.addWidget(add_combo)

        add_btn = QPushButton("➕ Add Step")
        add_btn.setStyleSheet("background: #007a99; color: #ffffff; border: 1px solid #00d4ff; font-weight: bold;")
        add_btn.clicked.connect(lambda: self._add_step(add_combo.currentText()))
        act_row.addWidget(add_btn)

        edit_btn = QPushButton("✏ Edit Selected")
        edit_btn.setStyleSheet("background: #007a99; color: #ffffff; border: 1px solid #00d4ff; font-weight: bold;")
        edit_btn.clicked.connect(self._edit_selected)
        act_row.addWidget(edit_btn)

        del_btn = QPushButton("✕ Delete Selected")
        del_btn.setStyleSheet("background: #cc1f3d; color: #ffffff; border: 1px solid #ff3b5c; font-weight: bold;")
        del_btn.clicked.connect(self._delete_selected)
        act_row.addWidget(del_btn)

        lay.addLayout(act_row)

        # Footer Save / Cancel
        foot = QHBoxLayout()
        save_btn = QPushButton("💾 Save Changes")
        save_btn.setStyleSheet("background: #00a865; color: #ffffff; border: 1px solid #00ff9d; font-weight: bold;")
        save_btn.clicked.connect(self._save)
        foot.addWidget(save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("background: #334155; color: #ffffff; border: 1px solid #64748b; font-weight: bold;")
        cancel_btn.clicked.connect(self.reject)
        foot.addWidget(cancel_btn)

        lay.addLayout(foot)
        self._refresh_list()

    def _setup_shortcuts(self):
        sc_undo = QShortcut(QKeySequence("Ctrl+Z"), self)
        sc_undo.activated.connect(self._undo)
        sc_redo = QShortcut(QKeySequence("Ctrl+Y"), self)
        sc_redo.activated.connect(self._redo)

    def _push_history(self):
        self._history = self._history[:self._history_idx + 1]
        self._history.append(list(self._steps))
        self._history_idx = len(self._history) - 1

    def _undo(self):
        if self._history_idx > 0:
            self._history_idx -= 1
            self._steps = list(self._history[self._history_idx])
            self._refresh_list()

    def _redo(self):
        if self._history_idx < len(self._history) - 1:
            self._history_idx += 1
            self._steps = list(self._history[self._history_idx])
            self._refresh_list()

    def _refresh_list(self):
        self._step_list.clear()
        for idx, step in enumerate(self._steps):
            kind = step.get("kind", "step")
            data = step.get("data", {})
            delay = step.get("delay", 0.0)
            
            icon = "🖱" if "click" in kind else "⌨" if kind in ("type", "key") else "⏳" if kind == "wait" else "⚙"
            desc = f"☰ [{idx+1}] {icon} {kind.upper()}: {json.dumps(data)} (delay: {delay}s)"
            
            item = QListWidgetItem(desc)
            self._step_list.addItem(item)

    def _on_rows_moved(self):
        new_steps = []
        for i in range(self._step_list.count()):
            txt = self._step_list.item(i).text()
            # Find matching step
            idx_str = txt.split("]")[0].replace("☰ [", "").strip()
            if idx_str.isdigit():
                orig_idx = int(idx_str) - 1
                if 0 <= orig_idx < len(self._steps):
                    new_steps.append(self._steps[orig_idx])
        if len(new_steps) == len(self._steps):
            self._steps = new_steps
            self._push_history()

    def _add_step(self, step_type: str):
        kind = step_type.lower().replace(" ", "_")
        new_step = {"kind": kind, "data": {"text": "sample", "x": 500, "y": 500}, "delay": 0.5}
        dlg = SingleStepEditDialog(new_step, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._steps.append(dlg.step)
            self._push_history()
            self._refresh_list()

    def _edit_selected(self):
        row = self._step_list.currentRow()
        if 0 <= row < len(self._steps):
            dlg = SingleStepEditDialog(self._steps[row], parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self._steps[row] = dlg.step
                self._push_history()
                self._refresh_list()

    def _delete_selected(self):
        row = self._step_list.currentRow()
        if 0 <= row < len(self._steps):
            self._steps.pop(row)
            self._push_history()
            self._refresh_list()

    def _save(self):
        self.steps_updated.emit(self._steps)
        self.accept()
