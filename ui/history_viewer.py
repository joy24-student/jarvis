import json
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget
)

from automation_platform.execution_logger import ExecutionLogger

class WorkflowHistoryWindow(QDialog):
    """Window for searching, inspecting, and auditing past workflow execution runs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📜 Workflow Execution Audit Log")
        self.setMinimumSize(680, 480)
        self.setStyleSheet("""
            QDialog { background: #000a12; color: #8ffcff; font-family: 'Courier New'; }
            QLabel { color: #8ffcff; }
            QLineEdit, QTextEdit { background: #001f2e; color: #d8f8ff; border: 1px solid #0d3347; border-radius: 4px; padding: 4px; }
            QPushButton { background: #011520; color: #00d4ff; border: 1px solid #0d3347; border-radius: 4px; padding: 4px 8px; }
            QPushButton:hover { background: #012436; border: 1px solid #00d4ff; }
            QListWidget { background: #010d14; border: 1px solid #0d3347; border-radius: 4px; color: #d8f8ff; }
        """)

        self._history = []
        self._build_ui()
        self._refresh_history()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("📜 WORKFLOW EXECUTION HISTORY")
        title.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        hdr.addWidget(title, stretch=1)

        clear_btn = QPushButton("🗑 Clear History")
        clear_btn.setStyleSheet("color: #ff3355; border: 1px solid #3a0010;")
        clear_btn.clicked.connect(self._clear_history)
        hdr.addWidget(clear_btn)
        lay.addLayout(hdr)

        # Search bar
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Search history by workflow name, status, or date…")
        self._search_input.textChanged.connect(self._filter_history)
        lay.addWidget(self._search_input)

        # Splitter content (List + Inspector)
        body = QHBoxLayout()
        
        self._run_list = QListWidget()
        self._run_list.currentRowChanged.connect(self._on_run_selected)
        body.addWidget(self._run_list, stretch=2)

        # Log inspector panel
        self._inspector = QTextEdit()
        self._inspector.setReadOnly(True)
        body.addWidget(self._inspector, stretch=3)

        lay.addLayout(body, stretch=1)

    def _refresh_history(self):
        self._history = ExecutionLogger.get_history()
        self._filter_history()

    def _filter_history(self):
        query = self._search_input.text().strip().lower()
        self._run_list.clear()

        for idx, entry in enumerate(self._history):
            wname = entry.get("workflow_name", "Workflow")
            status = "✓ SUCCESS" if entry.get("success") else "✗ FAILED"
            ts = entry.get("timestamp", "")[:19].replace("T", " ")
            duration = entry.get("duration", 0.0)

            label = f"[{ts}] {status} — {wname} ({duration}s)"
            if query and query not in label.lower():
                continue

            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            if entry.get("success"):
                item.setForeground(Qt.GlobalColor.green)
            else:
                item.setForeground(Qt.GlobalColor.red)
            self._run_list.addItem(item)

    def _on_run_selected(self, row: int):
        item = self._run_list.item(row)
        if not item:
            self._inspector.clear()
            return
        entry = item.data(Qt.ItemDataRole.UserRole)
        self._inspector.setPlainText(json.dumps(entry, indent=2))

    def _clear_history(self):
        ExecutionLogger.clear_history()
        self._refresh_history()
