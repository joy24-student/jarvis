"""
WorkflowCanvasWidget — Full N8N-style visual automation canvas.

Layout:
  ┌─────────────────────────────────────────────────────┐
  │  Toolbar (buttons, workflow name, run/stop)          │
  ├──────────────┬────────────────────────┬─────────────┤
  │ Component    │ FlowGraphView          │ Saved       │
  │ Palette      │ (nodes + bezier wires) │ Macros      │
  │ (searchable) │ ← always interactive → │ (drag-add)  │
  └──────────────┴────────────────────────┴─────────────┘
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Dict, Optional

from PyQt6.QtCore import QMimeData, QPointF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QDrag, QFont, QKeySequence, QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from models.edge import WorkflowEdge
from models.node import NodePort, WorkflowNode
from models.workflow import Workflow, WorkflowVariable
from automation_platform.node_registry import NodeRegistry, NodeSpec
from automation_platform.workflow_runner import WorkflowRunner
from .flow_scene import FlowGraphScene, FlowGraphView
from .node_item import CATEGORY_ICONS, NodeGraphicsItem
from .wire_item import WireGraphicsItem

WORKFLOW_DIR = Path("config/workflows")


class WorkflowCanvasWidget(QWidget):
    """N8N-style interactive visual workflow canvas."""
    workflow_updated = pyqtSignal()

    def __init__(self, workflow: Optional[Workflow] = None, parent=None):
        super().__init__(parent)
        self.workflow = workflow or Workflow("New Automation")
        self.runner   = WorkflowRunner(self)

        self._build_ui()
        self._setup_shortcuts()
        self._populate_palette()
        self._refresh_saved_macros()

        self.runner.node_started.connect(self._on_node_started)
        self.runner.node_finished.connect(self._on_node_finished)
        self.runner.workflow_finished.connect(self._on_workflow_finished)

    # ──────────────────────────────────────────────────────────────────
    # UI Construction
    # ──────────────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Create flow_view FIRST so toolbar zoom buttons can reference it
        self.flow_view = FlowGraphView(self.workflow)
        self.flow_view.node_selected.connect(self._on_node_selected)
        self.flow_view.graph_changed.connect(self._on_graph_changed)
        self.flow_view.palette_drop.connect(self._on_palette_drop)
        self.flow_view.flow_scene.graph_changed.connect(self._refresh_wires_timer)

        root.addWidget(self._build_toolbar())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet("QSplitter::handle{background:#0d3347;width:2px;}")
        splitter.addWidget(self._build_palette())
        splitter.addWidget(self.flow_view)
        splitter.addWidget(self._build_macros_panel())
        splitter.setSizes([200, 800, 200])
        root.addWidget(splitter, stretch=1)

        # Config sidebar (overlay inside the canvas widget)
        from .workflow_config_panel import WorkflowConfigSidebar
        self.config_sidebar = WorkflowConfigSidebar(self)
        self.config_sidebar.config_changed.connect(self._on_config_changed)
        self.config_sidebar.node_deleted.connect(
            self.flow_view.flow_scene.request_delete_node)
        self.config_sidebar.hide()

        # Wire refresh timer (coalesce rapid redraws)
        self._wire_timer = QTimer(self)
        self._wire_timer.setSingleShot(True)
        self._wire_timer.setInterval(30)
        self._wire_timer.timeout.connect(
            self.flow_view.flow_scene.refresh_wires)

    def _build_toolbar(self) -> QWidget:
        tb = QWidget()
        tb.setFixedHeight(44)
        tb.setStyleSheet("background:#000c14;border-bottom:1px solid #0d3347;")
        lay = QHBoxLayout(tb)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(6)

        from ui.icon_manager import TablerIcon

        def _btn(label: str, icon_key: str, color: str, bg: str, border: str) -> QPushButton:
            b = QPushButton(f"  {label}")
            b.setIcon(TablerIcon.get_icon(icon_key, 14, color))
            b.setStyleSheet(
                f"QPushButton{{background:{bg};color:{color};border:1px solid {border};"
                f"border-radius:4px;font-family:'Segoe UI';font-size:11px;padding:3px 8px;}}"
                f"QPushButton:hover{{border:1px solid {color};}}"
            )
            return b

        # Workflow name
        self._name_edit = QLineEdit(self.workflow.name)
        self._name_edit.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self._name_edit.setMaximumWidth(180)
        self._name_edit.setStyleSheet(
            "background:#001520;color:#00d4ff;border:1px solid #0d3347;"
            "border-radius:4px;padding:3px 6px;")
        self._name_edit.editingFinished.connect(self._rename_workflow)
        lay.addWidget(self._name_edit)
        lay.addWidget(_make_sep())

        add_btn = _btn("Add Node", "plus", "#00d4ff", "#002d44", "#0d6680")
        add_btn.clicked.connect(self._show_add_node_menu)
        lay.addWidget(add_btn)

        run_btn = _btn("Run", "play", "#00ff88", "#002a1a", "#00aa55")
        run_btn.clicked.connect(self.run_workflow)
        lay.addWidget(run_btn)

        stop_btn = _btn("Stop", "stop", "#ff3355", "#1a0005", "#660018")
        stop_btn.clicked.connect(self.stop_workflow)
        lay.addWidget(stop_btn)

        lay.addWidget(_make_sep())

        # Speed
        lay.addWidget(QLabel("Speed:"))
        speed_cb = QComboBox()
        speed_cb.addItems(["0.25x", "0.5x", "1x", "2x", "4x", "Max"])
        speed_cb.setCurrentText("1x")
        speed_cb.setStyleSheet(
            "background:#001520;color:#8ffcff;border:1px solid #0d3347;"
            "border-radius:4px;padding:2px 6px;font-family:'Segoe UI';")
        speed_cb.currentTextChanged.connect(self._on_speed_changed)
        lay.addWidget(speed_cb)
        lay.addWidget(_make_sep())

        save_btn = _btn("Save", "save", "#8ffcff", "#011520", "#0d3347")
        save_btn.clicked.connect(self._save_workflow)
        lay.addWidget(save_btn)

        hist_btn = _btn("History", "clock", "#ffcc00", "#181000", "#7a5e00")
        hist_btn.clicked.connect(self._open_history_dialog)
        lay.addWidget(hist_btn)

        imp_btn = _btn("Import", "folder", "#cc88ff", "#120028", "#5500aa")
        imp_btn.clicked.connect(self._import_workflow)
        lay.addWidget(imp_btn)

        exp_btn = _btn("Export", "file", "#88ffcc", "#001a10", "#00aa66")
        exp_btn.clicked.connect(self._export_workflow)
        lay.addWidget(exp_btn)

        lay.addWidget(_make_sep())

        zoom_in_btn = _btn("", "plus", "#5ab8cc", "#001520", "#0d3347")
        zoom_in_btn.setFixedWidth(30)
        zoom_in_btn.setToolTip("Zoom In")
        zoom_in_btn.clicked.connect(lambda: self._zoom(1.2))
        lay.addWidget(zoom_in_btn)

        zoom_out_btn = _btn("", "minus", "#5ab8cc", "#001520", "#0d3347")
        zoom_out_btn.setFixedWidth(30)
        zoom_out_btn.setToolTip("Zoom Out")
        zoom_out_btn.clicked.connect(lambda: self._zoom(1 / 1.2))
        lay.addWidget(zoom_out_btn)

        zoom_reset_btn = _btn("1:1", "refresh", "#5ab8cc", "#001520", "#0d3347")
        zoom_reset_btn.setFixedWidth(36)
        zoom_reset_btn.setToolTip("Reset Zoom")
        zoom_reset_btn.clicked.connect(self.flow_view.reset_zoom)
        lay.addWidget(zoom_reset_btn)

        lay.addStretch()

        # Variables button
        var_btn = _btn("Variables", "database", "#9b59ff", "#0d0028", "#5500cc")
        var_btn.clicked.connect(self._open_variables_dialog)
        lay.addWidget(var_btn)

        return tb

    def _build_palette(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(180)
        panel.setMaximumWidth(230)
        panel.setStyleSheet("background:#000a12;border-right:1px solid #0d3347;")
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        hdr = QLabel("COMPONENTS")
        hdr.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        hdr.setStyleSheet("color:#00d4ff;")
        lay.addWidget(hdr)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Search nodes…")
        self._search.setStyleSheet(
            "background:#001520;color:#8ffcff;border:1px solid #0d3347;"
            "border-radius:4px;padding:4px;font-family:'Segoe UI';")
        self._search.textChanged.connect(self._filter_palette)
        lay.addWidget(self._search)

        self._palette_tree = QTreeWidget()
        self._palette_tree.setHeaderHidden(True)
        self._palette_tree.setFont(QFont("Segoe UI", 8))
        self._palette_tree.setDragEnabled(True)
        self._palette_tree.setStyleSheet(
            "QTreeWidget{background:#00060a;border:1px solid #0d3347;color:#d8f8ff;}"
            "QTreeWidget::item{padding:4px;border-radius:3px;}"
            "QTreeWidget::item:hover{background:#001a29;color:#00d4ff;}"
            "QTreeWidget::item:selected{background:#002d44;color:#00ff88;}"
        )
        self._palette_tree.itemDoubleClicked.connect(self._palette_double_clicked)
        self._palette_tree.startDrag = self._start_palette_drag
        lay.addWidget(self._palette_tree, stretch=1)

        return panel

    def _build_macros_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(170)
        panel.setMaximumWidth(220)
        panel.setStyleSheet("background:#000a12;border-left:1px solid #0d3347;")
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        hdr = QLabel("SAVED MACROS")
        hdr.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        hdr.setStyleSheet("color:#ff3355;")
        lay.addWidget(hdr)

        self._macros_container = QWidget()
        self._macros_container.setStyleSheet("background:#000000;")
        self._macros_vlay      = QVBoxLayout(self._macros_container)
        self._macros_vlay.setContentsMargins(2, 2, 2, 2)
        self._macros_vlay.setSpacing(4)

        scroll = QScrollArea()
        scroll.setWidget(self._macros_container)
        scroll.setWidgetResizable(True)
        scroll.viewport().setStyleSheet("background:#000000;")
        scroll.setStyleSheet("QScrollArea{background:#000000;border:1px solid #0088cc;} QScrollArea > QWidget > QWidget{background:#000000;}")
        lay.addWidget(scroll, stretch=1)

        ref_btn = QPushButton("⟳  Refresh")
        ref_btn.setStyleSheet(
            "background:#002b40;color:#ffffff;border:1px solid #00d4ff;"
            "border-radius:4px;padding:4px 8px;font-family:'Segoe UI';font-weight:bold;")
        ref_btn.clicked.connect(self._refresh_saved_macros)
        lay.addWidget(ref_btn)
        return panel

    # ──────────────────────────────────────────────────────────────────
    # Palette population
    # ──────────────────────────────────────────────────────────────────
    def _populate_palette(self):
        from ui.icon_manager import TablerIcon
        self._palette_tree.clear()
        filter_txt = (self._search.text() if hasattr(self, "_search") else "").lower()
        by_cat = NodeRegistry.by_category()

        for cat, specs in by_cat.items():
            cat_item = QTreeWidgetItem(self._palette_tree, [f"  {cat}"])
            cat_item.setFont(0, QFont("Segoe UI", 8, QFont.Weight.Bold))
            from PyQt6.QtGui import QBrush, QColor
            cat_item.setForeground(0, QBrush(QColor("#00d4ff")))
            cat_item.setExpanded(True)
            icon_key = CATEGORY_ICONS.get(cat, "sparkles")
            try:
                cat_item.setIcon(0, TablerIcon.get_icon(icon_key, 14, "#00d4ff"))
            except Exception:
                pass
            has_any = False
            for spec in specs:
                if filter_txt and filter_txt not in spec.title.lower():
                    continue
                child = QTreeWidgetItem(cat_item, [f"  {spec.title}"])
                child.setData(0, Qt.ItemDataRole.UserRole, spec.node_type)
                child.setToolTip(0, spec.description)
                try:
                    child.setIcon(0, TablerIcon.get_icon(
                        CATEGORY_ICONS.get(cat, "sparkles"), 14, "#5a8fa3"))
                except Exception:
                    pass
                has_any = True
            if not has_any:
                cat_item.setHidden(True)

    def _filter_palette(self):
        self._populate_palette()

    def _palette_double_clicked(self, item: QTreeWidgetItem, _col: int):
        node_type = item.data(0, Qt.ItemDataRole.UserRole)
        if node_type:
            spec = NodeRegistry.get(node_type)
            if spec:
                self._add_from_spec(spec)

    def _start_palette_drag(self, _actions):
        item = self._palette_tree.currentItem()
        if not item:
            return
        node_type = item.data(0, Qt.ItemDataRole.UserRole)
        if not node_type:
            return
        drag = QDrag(self._palette_tree)
        mime = QMimeData()
        mime.setText(node_type)
        drag.setMimeData(mime)
        # Small pixmap label
        pm = QPixmap(120, 28)
        pm.fill(QColor("#002d44"))
        drag.setPixmap(pm)
        drag.exec(Qt.DropAction.CopyAction)

    # ──────────────────────────────────────────────────────────────────
    # Macros panel
    # ──────────────────────────────────────────────────────────────────
    def _refresh_saved_macros(self):
        while self._macros_vlay.count():
            w = self._macros_vlay.takeAt(0)
            if w.widget():
                w.widget().deleteLater()

        macro_file = Path("config/macros.json")
        macros: dict = {}
        if macro_file.exists():
            try:
                macros = json.loads(macro_file.read_text("utf-8")).get("macros", {})
            except Exception:
                pass

        if not macros:
            lbl = QLabel("No saved macros.\nRecord via ⏺ button.")
            lbl.setFont(QFont("Segoe UI", 7))
            lbl.setStyleSheet("color:#3a8a9a;padding:6px;")
            self._macros_vlay.addWidget(lbl)
            return

        for name, data in macros.items():
            steps = data.get("steps", []) if isinstance(data, dict) else []
            card = QWidget()
            card.setStyleSheet(
                "background:#0d131a;border:1px solid #1e2d3d;border-radius:4px;padding:4px;")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(6, 6, 6, 6)
            cl.setSpacing(3)
            t = QLabel(f"◈ {name}")
            t.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            t.setStyleSheet("color:#ffffff;")
            cl.addWidget(t)
            s = QLabel(f"{len(steps)} steps")
            s.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
            s.setStyleSheet("color:#8ffcff;")
            cl.addWidget(s)
            row = QHBoxLayout()
            add_b = QPushButton("+ Add")
            add_b.setStyleSheet(
                "background:#00a865;color:#ffffff;border:1px solid #00ff9d;"
                "border-radius:3px;padding:3px 8px;font-family:'Segoe UI';font-weight:bold;")
            add_b.clicked.connect(lambda _, n=name: self._add_macro_node(n))
            row.addWidget(add_b)
            cl.addLayout(row)
            self._macros_vlay.addWidget(card)
        self._macros_vlay.addStretch()

    def _add_macro_node(self, macro_name: str):
        spec = NodeRegistry.get("macro_run")
        if spec:
            node = spec.create_instance(x=200.0, y=200.0)
            node.config["macro_name"] = macro_name
            self.flow_view.flow_scene.add_node(node)
            self.workflow_updated.emit()

    # ──────────────────────────────────────────────────────────────────
    # Shortcuts
    # ──────────────────────────────────────────────────────────────────
    def _setup_shortcuts(self):
        from PyQt6.QtGui import QShortcut
        QShortcut(QKeySequence("Ctrl+0"), self, self.flow_view.reset_zoom)
        QShortcut(QKeySequence("Ctrl+="), self, lambda: self._zoom(1.2))
        QShortcut(QKeySequence("Ctrl+-"), self, lambda: self._zoom(1 / 1.2))
        QShortcut(QKeySequence("Ctrl+S"), self, self._save_workflow)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, self._screen_capture_shortcut)

    def _zoom(self, factor: float):
        self.flow_view.scale(factor, factor)

    # ──────────────────────────────────────────────────────────────────
    # Node addition helpers
    # ──────────────────────────────────────────────────────────────────
    def _show_add_node_menu(self):
        from ui.icon_manager import TablerIcon
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu{background:#000c14;color:#8ffcff;border:1px solid #0d3347;"
            "font-family:'Segoe UI';font-size:12px;}"
            "QMenu::item:selected{background:#002d44;color:#00d4ff;}")
        by_cat = NodeRegistry.by_category()
        for cat, specs in by_cat.items():
            sub = menu.addMenu(cat)
            sub.setStyleSheet(menu.styleSheet())
            for spec in specs:
                act = sub.addAction(spec.title)
                act.triggered.connect(
                    lambda _, s=spec: self._add_from_spec(s))
        menu.exec(self.cursor().pos())

    def _add_from_spec(self, spec: NodeSpec, x: float = None, y: float = None):
        if x is None or y is None:
            x = 200.0 + (len(self.workflow.nodes) * 50.0) % 400
            y = 150.0 + (len(self.workflow.nodes) * 40.0) % 300
        node = spec.create_instance(x=x, y=y)
        self.flow_view.flow_scene.add_node(node)
        self.workflow_updated.emit()

    def _on_palette_drop(self, node_type: str, scene_pos: QPointF):
        spec = NodeRegistry.get(node_type)
        if spec:
            self._add_from_spec(spec, x=scene_pos.x(), y=scene_pos.y())

    # ──────────────────────────────────────────────────────────────────
    # Event handlers
    # ──────────────────────────────────────────────────────────────────
    def _on_node_selected(self, node_id: str):
        node = self.workflow.nodes.get(node_id)
        if node:
            self.config_sidebar.load_node(node)
            self.config_sidebar.move(
                self.flow_view.x() + self.flow_view.width() - 300, 0)
            self.config_sidebar.setFixedHeight(self.flow_view.height())
            self.config_sidebar.show()
            self.config_sidebar.raise_()

    def _on_graph_changed(self):
        self.workflow_updated.emit()

    def _refresh_wires_timer(self):
        self._wire_timer.start()

    def _on_config_changed(self, node_id: str, new_config: dict):
        ni = self.flow_view.flow_scene._node_items.get(node_id)
        if ni:
            ni.update()
        self.workflow_updated.emit()

    def _rename_workflow(self):
        name = self._name_edit.text().strip()
        if name:
            self.workflow.name = name

    # ──────────────────────────────────────────────────────────────────
    # Run / Stop
    # ──────────────────────────────────────────────────────────────────
    def run_workflow(self):
        for node in self.workflow.nodes.values():
            node.status = "idle"
            node.error_msg = ""
        for ni in self.flow_view.flow_scene._node_items.values():
            ni.update()
        self.runner.run_workflow(self.workflow)

    def stop_workflow(self):
        self.runner.stop()

    def _on_node_started(self, node_id: str):
        self.flow_view.flow_scene.update_node_status(node_id, "running")

    def _on_node_finished(self, node_id: str, success: bool, msg: str):
        status = "success" if success else "error"
        err = "" if success else msg[:40]
        self.flow_view.flow_scene.update_node_status(node_id, status, err)

    def _on_workflow_finished(self, success: bool, final_vars: dict):
        from automation_platform.execution_logger import ExecutionLogger
        executed = [nid for nid, n in self.workflow.nodes.items()
                    if n.status != "idle"]
        ExecutionLogger.log_run(
            workflow_id=self.workflow.id,
            workflow_name=self.workflow.name,
            success=success,
            duration=1.0,
            executed_nodes=executed,
            final_vars=final_vars,
        )

    def _on_speed_changed(self, txt: str):
        try:
            val = 1.0 if txt == "Max" else float(txt.replace("x", ""))
            self.runner.set_speed(val)
        except ValueError:
            pass

    # ──────────────────────────────────────────────────────────────────
    # Save / Load / History / Import / Export
    # ──────────────────────────────────────────────────────────────────
    def _save_workflow(self):
        WORKFLOW_DIR.mkdir(parents=True, exist_ok=True)
        name = self.workflow.name or "workflow"
        safe = "".join(c for c in name if c.isalnum() or c in "_ -")
        path = WORKFLOW_DIR / f"{safe}.json"
        path.write_text(
            json.dumps(self.workflow.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        self.workflow_updated.emit()

    def load_workflow(self, wf: Workflow):
        self.workflow = wf
        self._name_edit.setText(wf.name)
        self.flow_view.flow_scene.workflow = wf
        self.flow_view.flow_scene._rebuild()

    def _import_workflow(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Workflow", str(WORKFLOW_DIR), "JSON Files (*.json)")
        if path:
            try:
                data = json.loads(Path(path).read_text("utf-8"))
                wf = Workflow.from_dict(data)
                self.load_workflow(wf)
            except Exception as e:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.critical(self, "Import Error", str(e))

    def _export_workflow(self):
        name = self.workflow.name or "workflow"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Workflow", f"{name}.json", "JSON Files (*.json)")
        if path:
            Path(path).write_text(
                json.dumps(self.workflow.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

    def _open_history_dialog(self):
        dlg = WorkflowHistoryDialog(self)
        dlg.workflow_selected.connect(self.load_workflow)
        dlg.exec()

    # ──────────────────────────────────────────────────────────────────
    # Variables dialog
    # ──────────────────────────────────────────────────────────────────
    def _open_variables_dialog(self):
        from PyQt6.QtWidgets import (QDialog, QFormLayout, QDialogButtonBox,
                                     QTableWidget, QTableWidgetItem, QHeaderView)
        dlg = QDialog(self)
        dlg.setWindowTitle("Workflow Variables")
        dlg.setMinimumSize(500, 380)
        dlg.setStyleSheet(
            "QDialog{background:#00060a;color:#8ffcff;font-family:'Segoe UI';}"
            "QTableWidget{background:#001520;color:#d8f8ff;border:1px solid #0d3347;}"
            "QHeaderView::section{background:#001f2e;color:#00d4ff;border:none;padding:4px;}"
            "QPushButton{background:#001f2e;color:#00d4ff;border:1px solid #0d3347;"
            "border-radius:4px;padding:4px 10px;}"
            "QPushButton:hover{border-color:#00d4ff;}"
        )
        lay = QVBoxLayout(dlg)
        tbl = QTableWidget(0, 3)
        tbl.setHorizontalHeaderLabels(["Name", "Value", "Type"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for v in self.workflow.variables.values():
            r = tbl.rowCount(); tbl.insertRow(r)
            tbl.setItem(r, 0, QTableWidgetItem(v.name))
            tbl.setItem(r, 1, QTableWidgetItem(str(v.value)))
            tbl.setItem(r, 2, QTableWidgetItem(v.var_type))
        lay.addWidget(tbl)
        btn_row = QHBoxLayout()
        add_b = QPushButton("+ Add Variable")
        add_b.clicked.connect(lambda: tbl.insertRow(tbl.rowCount()))
        btn_row.addWidget(add_b)
        ok_b = QPushButton("Save")
        def _save():
            self.workflow.variables.clear()
            for r in range(tbl.rowCount()):
                n_item = tbl.item(r, 0)
                v_item = tbl.item(r, 1)
                t_item = tbl.item(r, 2)
                if n_item and n_item.text().strip():
                    from models.workflow import WorkflowVariable
                    v = WorkflowVariable(
                        n_item.text().strip(),
                        v_item.text() if v_item else "",
                        t_item.text() if t_item else "string",
                    )
                    self.workflow.variables[v.name] = v
            dlg.accept()
        ok_b.clicked.connect(_save)
        btn_row.addWidget(ok_b)
        lay.addLayout(btn_row)
        dlg.exec()

    # ──────────────────────────────────────────────────────────────────
    # Screen capture shortcut
    # ──────────────────────────────────────────────────────────────────
    def _screen_capture_shortcut(self):
        try:
            from ui.screen_overlay import ScreenAreaCaptureOverlay
            overlay = ScreenAreaCaptureOverlay()
            overlay.region_captured.connect(self._on_region_captured)
            overlay.start_capture()
        except Exception:
            pass

    def _on_region_captured(self, region: tuple):
        if region:
            from models.workflow import WorkflowVariable
            v = WorkflowVariable(
                "captured_region", list(region), "list",
                "Screen region captured by Ctrl+Shift+S")
            self.workflow.variables["captured_region"] = v


# ──────────────────────────────────────────────────────────────────────────
# Workflow History Dialog
# ──────────────────────────────────────────────────────────────────────────
class WorkflowHistoryDialog(QDialog):
    workflow_selected = pyqtSignal(object)  # Workflow

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Workflow History — Saved Files")
        self.setMinimumSize(520, 400)
        self.setStyleSheet(
            "QDialog{background:#00060a;color:#8ffcff;font-family:'Segoe UI';}"
            "QListWidget{background:#001520;color:#d8f8ff;border:1px solid #0d3347;"
            "border-radius:4px;}"
            "QListWidget::item{padding:6px;border-radius:3px;}"
            "QListWidget::item:hover{background:#001a29;color:#00d4ff;}"
            "QListWidget::item:selected{background:#002d44;color:#00ff88;}"
            "QPushButton{background:#001f2e;color:#00d4ff;border:1px solid #0d3347;"
            "border-radius:4px;padding:4px 12px;}"
            "QPushButton:hover{border-color:#00d4ff;}"
        )
        lay = QVBoxLayout(self)
        hdr = QLabel("Select a saved workflow to load onto the canvas:")
        hdr.setFont(QFont("Segoe UI", 9))
        hdr.setStyleSheet("color:#5ab8cc;")
        lay.addWidget(hdr)

        self._list = QListWidget()
        lay.addWidget(self._list, stretch=1)

        WORKFLOW_DIR.mkdir(parents=True, exist_ok=True)
        for p in sorted(WORKFLOW_DIR.glob("*.json")):
            item = QListWidgetItem(p.stem)
            item.setData(Qt.ItemDataRole.UserRole, str(p))
            self._list.addItem(item)

        row = QHBoxLayout()
        load_b = QPushButton("Load Selected")
        load_b.clicked.connect(self._load_selected)
        row.addWidget(load_b)
        del_b = QPushButton("Delete")
        del_b.setStyleSheet(
            "background:#1a0005;color:#ff3355;border:1px solid #660018;"
            "border-radius:4px;padding:4px 12px;")
        del_b.clicked.connect(self._delete_selected)
        row.addWidget(del_b)
        row.addStretch()
        cancel_b = QPushButton("Cancel")
        cancel_b.clicked.connect(self.reject)
        row.addWidget(cancel_b)
        lay.addLayout(row)

    def _load_selected(self):
        item = self._list.currentItem()
        if not item:
            return
        try:
            p = Path(item.data(Qt.ItemDataRole.UserRole))
            wf = Workflow.from_dict(json.loads(p.read_text("utf-8")))
            self.workflow_selected.emit(wf)
            self.accept()
        except Exception as e:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Load Error", str(e))

    def _delete_selected(self):
        item = self._list.currentItem()
        if item:
            try:
                Path(item.data(Qt.ItemDataRole.UserRole)).unlink()
                self._list.takeItem(self._list.row(item))
            except Exception:
                pass


# ──────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────
def _make_sep() -> QWidget:
    s = QWidget()
    s.setFixedSize(1, 28)
    s.setStyleSheet("background:#0d3347;")
    return s
