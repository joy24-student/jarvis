from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QTextEdit, QVBoxLayout, QWidget
)

from automation_platform.templates import TemplateRegistry
from models.workflow import Workflow

class TemplateGalleryDialog(QDialog):
    """Modal dialog allowing users to load pre-built industrial workflow templates."""
    template_selected = pyqtSignal(object) # Workflow

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("[TEMPLATES] Template Marketplace & Gallery")
        self.setMinimumSize(540, 360)
        self.setStyleSheet("""
            QDialog { background: #000a12; color: #8ffcff; font-family: 'Courier New'; }
            QLabel { color: #8ffcff; }
            QPushButton { background: #011520; color: #00d4ff; border: 1px solid #0d3347; border-radius: 4px; padding: 6px 12px; font-family: 'Courier New'; font-weight: bold; }
            QPushButton:hover { background: #012436; border: 1px solid #00d4ff; }
            QListWidget { background: #010d14; border: 1px solid #0d3347; border-radius: 4px; color: #d8f8ff; font-size: 11px; }
            QTextEdit { background: #001f2e; color: #8ffcff; border: 1px solid #0d3347; border-radius: 4px; padding: 6px; }
        """)

        self._templates = TemplateRegistry.get_templates()
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        hdr = QLabel("[TEMPLATES] PRE-BUILT INDUSTRIAL WORKFLOW TEMPLATES")
        hdr.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        lay.addWidget(hdr)

        body = QHBoxLayout()
        self._list_widget = QListWidget()
        for t in self._templates:
            item = QListWidgetItem(f"{t['name']}")
            item.setData(Qt.ItemDataRole.UserRole, t)
            self._list_widget.addItem(item)
        self._list_widget.currentRowChanged.connect(self._on_template_changed)
        body.addWidget(self._list_widget, stretch=2)

        self._desc_edit = QTextEdit()
        self._desc_edit.setReadOnly(True)
        body.addWidget(self._desc_edit, stretch=3)

        lay.addLayout(body, stretch=1)

        foot = QHBoxLayout()
        load_btn = QPushButton("[LOAD] Load Selected Template")
        load_btn.setStyleSheet("background: #003a25; color: #00ff88; border: 1px solid #00aa55;")
        load_btn.clicked.connect(self._load_selected)
        foot.addWidget(load_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        foot.addWidget(cancel_btn)

        lay.addLayout(foot)
        if self._templates:
            self._list_widget.setCurrentRow(0)

    def _on_template_changed(self, row: int):
        if 0 <= row < len(self._templates):
            t = self._templates[row]
            self._desc_edit.setPlainText(f"Template: {t['name']}\n\nDescription:\n{t['description']}")

    def _load_selected(self):
        row = self._list_widget.currentRow()
        if 0 <= row < len(self._templates):
            t_id = self._templates[row]["id"]
            wf = TemplateRegistry.load_template(t_id)
            self.template_selected.emit(wf)
            self.accept()
