"""
FlowGraphScene  — QGraphicsScene managing nodes, wires, and drag interactions.
FlowGraphView   — QGraphicsView with pan, zoom, grid background, and drag-drop.
"""
from __future__ import annotations
import copy
import uuid
from typing import Dict, Optional, Tuple

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush, QColor, QKeySequence, QPainter, QPen, QWheelEvent,
)
from PyQt6.QtWidgets import (
    QGraphicsScene, QGraphicsView, QRubberBand,
)

from models.edge import WorkflowEdge
from models.node import WorkflowNode
from models.workflow import Workflow
from .node_item import NodeGraphicsItem
from .wire_item import DragWireItem, WireGraphicsItem


# ---------------------------------------------------------------------------
# FlowGraphScene
# ---------------------------------------------------------------------------
class FlowGraphScene(QGraphicsScene):
    """
    QGraphicsScene that owns NodeGraphicsItem and WireGraphicsItem objects.
    Handles port-drag wiring, node CRUD, and edge CRUD.
    """

    # Signals
    node_selected     = pyqtSignal(str)          # node_id
    edge_added        = pyqtSignal()
    edge_deleted      = pyqtSignal(str)          # edge_id
    node_deleted      = pyqtSignal(str)          # node_id
    graph_changed     = pyqtSignal()             # any mutation

    def __init__(self, workflow: Workflow, parent=None):
        super().__init__(parent)
        self.workflow = workflow
        self._node_items:  Dict[str, NodeGraphicsItem] = {}
        self._wire_items:  Dict[str, WireGraphicsItem] = {}
        self._drag_wire:   Optional[DragWireItem]      = None

        # Wire-drag state: (node_id, port_name, is_output, scene_pos)
        self._wire_src: Optional[Tuple[str, str, bool, QPointF]] = None

        self.setBackgroundBrush(QBrush(QColor("#00060a")))
        self._rebuild()

    # ------------------------------------------------------------------
    # Build / rebuild
    # ------------------------------------------------------------------
    def _rebuild(self):
        self.clear()
        self._node_items.clear()
        self._wire_items.clear()
        self._drag_wire = None
        self._wire_src  = None

        for node in self.workflow.nodes.values():
            self._add_node_item(node)

        for edge in self.workflow.edges:
            self._add_wire_item(edge)

    def _add_node_item(self, node: WorkflowNode) -> NodeGraphicsItem:
        ni = NodeGraphicsItem(node)
        ni.signals.node_selected.connect(lambda nid: self.node_selected.emit(nid))
        ni.signals.port_drag_started.connect(self._on_port_drag_started)
        ni.signals.open_config.connect(lambda nid: self.node_selected.emit(nid))
        ni.signals.delete_requested.connect(self.request_delete_node)
        ni.signals.duplicate_requested.connect(self.request_duplicate_node)
        self.addItem(ni)
        self._node_items[node.id] = ni
        return ni

    def _add_wire_item(self, edge: WorkflowEdge) -> Optional[WireGraphicsItem]:
        fn = self._node_items.get(edge.from_node)
        tn = self._node_items.get(edge.to_node)
        if not (fn and tn):
            return None
        wi = WireGraphicsItem(edge)
        p1 = fn.get_output_port_scene_pos(edge.from_port)
        p2 = tn.get_input_port_scene_pos(edge.to_port)
        wi.update_path(p1, p2)
        self.addItem(wi)
        self._wire_items[edge.id] = wi
        return wi

    # ------------------------------------------------------------------
    # Wire refresh (called when nodes move)
    # ------------------------------------------------------------------
    def refresh_wires(self):
        for edge in self.workflow.edges:
            wi = self._wire_items.get(edge.id)
            fn = self._node_items.get(edge.from_node)
            tn = self._node_items.get(edge.to_node)
            if wi and fn and tn:
                p1 = fn.get_output_port_scene_pos(edge.from_port)
                p2 = tn.get_input_port_scene_pos(edge.to_port)
                wi.update_path(p1, p2)

    # ------------------------------------------------------------------
    # Node CRUD
    # ------------------------------------------------------------------
    def add_node(self, node: WorkflowNode):
        self.workflow.add_node(node)
        self._add_node_item(node)
        self.graph_changed.emit()

    def request_delete_node(self, node_id: str):
        if node_id not in self.workflow.nodes:
            return
        # Remove wires connected to this node
        edges_to_remove = [
            e for e in self.workflow.edges
            if e.from_node == node_id or e.to_node == node_id
        ]
        for e in edges_to_remove:
            self._remove_wire_item(e.id)
        self.workflow.remove_node(node_id)
        ni = self._node_items.pop(node_id, None)
        if ni:
            self.removeItem(ni)
        self.node_deleted.emit(node_id)
        self.graph_changed.emit()

    def request_duplicate_node(self, node_id: str):
        src = self.workflow.nodes.get(node_id)
        if not src:
            return
        d = src.to_dict()
        d["id"] = f"node_{uuid.uuid4().hex[:8]}"
        d["x"]  = src.x + 240.0
        d["y"]  = src.y + 30.0
        new_node = WorkflowNode.from_dict(d)
        self.add_node(new_node)

    def update_node_status(self, node_id: str, status: str, error_msg: str = ""):
        node = self.workflow.nodes.get(node_id)
        if node:
            node.status = status
            node.error_msg = error_msg
            ni = self._node_items.get(node_id)
            if ni:
                ni.notify_status_update()

    # ------------------------------------------------------------------
    # Edge CRUD
    # ------------------------------------------------------------------
    def _remove_wire_item(self, edge_id: str):
        wi = self._wire_items.pop(edge_id, None)
        if wi:
            self.removeItem(wi)
        self.workflow.edges = [e for e in self.workflow.edges if e.id != edge_id]

    def request_delete_edge(self, edge_id: str):
        self._remove_wire_item(edge_id)
        self.edge_deleted.emit(edge_id)
        self.graph_changed.emit()

    def _try_connect(self, from_nid: str, from_port: str,
                     to_nid: str, to_port: str):
        """Adds edge if not duplicate and nodes are different."""
        if from_nid == to_nid:
            return
        exists = any(
            e.from_node == from_nid and e.from_port == from_port
            and e.to_node == to_nid  and e.to_port  == to_port
            for e in self.workflow.edges
        )
        if exists:
            return
        edge = WorkflowEdge(
            from_node=from_nid, from_port=from_port,
            to_node=to_nid,     to_port=to_port,
        )
        self.workflow.add_edge(edge)
        self._add_wire_item(edge)
        self.edge_added.emit()
        self.graph_changed.emit()

    # ------------------------------------------------------------------
    # Port drag-wire protocol
    # ------------------------------------------------------------------
    def _on_port_drag_started(self, node_id: str, port_name: str,
                               is_output: bool, scene_pos: QPointF):
        self._wire_src = (node_id, port_name, is_output, scene_pos)
        if self._drag_wire is None:
            self._drag_wire = DragWireItem()
            self.addItem(self._drag_wire)
        self._drag_wire.set_points(scene_pos, scene_pos)
        self._drag_wire.setVisible(True)

    def on_mouse_move_scene(self, scene_pos: QPointF):
        if self._wire_src and self._drag_wire:
            self._drag_wire.set_points(self._wire_src[3], scene_pos)
            self._drag_wire.update()

    def on_mouse_release_scene(self, scene_pos: QPointF):
        if not self._wire_src:
            return
        src_nid, src_port, src_is_out, src_pos = self._wire_src

        # Find nearest port within generous snap distance
        best_dist  = 48.0
        best_port  = None
        best_nitem = None

        for nid, ni in self._node_items.items():
            if nid == src_nid:
                continue
            for pi in ni._ports:
                if pi.is_output == src_is_out:
                    continue  # must connect output→input or input→output
                dist = (pi.scene_center() - scene_pos).manhattanLength()
                if dist < best_dist:
                    best_dist  = dist
                    best_port  = pi
                    best_nitem = ni

        # Node-card bounding box snap fallback
        if not best_port:
            for nid, ni in self._node_items.items():
                if nid == src_nid:
                    continue
                node_scene_rect = ni.mapRectToScene(ni.boundingRect()).adjusted(-20, -20, 20, 20)
                if node_scene_rect.contains(scene_pos):
                    # Pick matching port
                    for pi in ni._ports:
                        if pi.is_output != src_is_out:
                            best_port = pi
                            best_nitem = ni
                            break
                    if best_port:
                        break

        if best_port and best_nitem:
            if src_is_out:
                self._try_connect(src_nid, src_port,
                                  best_nitem.node.id, best_port.port_name)
            else:
                self._try_connect(best_nitem.node.id, best_port.port_name,
                                  src_nid, src_port)

        # Clean up drag wire
        self._wire_src = None
        if self._drag_wire:
            self._drag_wire.setVisible(False)

    def cancel_wire_drag(self):
        self._wire_src = None
        if self._drag_wire:
            self._drag_wire.setVisible(False)


# ---------------------------------------------------------------------------
# FlowGraphView
# ---------------------------------------------------------------------------
class FlowGraphView(QGraphicsView):
    """
    QGraphicsView with grid, pan (middle/right mouse), zoom (Ctrl+scroll or
    scroll), and drag-drop from the component palette.
    """

    # Forward scene signals
    node_selected = pyqtSignal(str)
    graph_changed = pyqtSignal()

    # Emitted when user drops a node_type from palette
    palette_drop  = pyqtSignal(str, QPointF)   # node_type, scene_pos

    def __init__(self, workflow: Workflow, parent=None):
        super().__init__(parent)
        self._flow_scene = FlowGraphScene(workflow)
        self.setScene(self._flow_scene)

        self._panning    = False
        self._pan_start  = None
        self._zoom_level = 1.0

        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSceneRect(-5000, -5000, 10000, 10000)
        self.setAcceptDrops(True)

        # Wire forward
        self._flow_scene.node_selected.connect(self.node_selected)
        self._flow_scene.graph_changed.connect(self.graph_changed)

    @property
    def flow_scene(self) -> FlowGraphScene:
        return self._flow_scene

    # ------------------------------------------------------------------
    # Grid painting
    # ------------------------------------------------------------------
    def drawBackground(self, painter: QPainter, rect: QRectF):
        painter.fillRect(rect, QColor("#00060a"))

        grid  = 28
        left  = int(rect.left())  - (int(rect.left())  % grid)
        top   = int(rect.top())   - (int(rect.top())   % grid)

        # Minor grid
        painter.setPen(QPen(QColor("#001520"), 0.8))
        x = left
        while x < rect.right():
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += grid
        y = top
        while y < rect.bottom():
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += grid

        # Major grid (every 5)
        painter.setPen(QPen(QColor("#002030"), 1.2))
        x = left
        while x < rect.right():
            if int(x) % (grid * 5) == 0:
                painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += grid
        y = top
        while y < rect.bottom():
            if int(y) % (grid * 5) == 0:
                painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += grid

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------
    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else 0.87
        new_z  = max(0.25, min(3.0, self._zoom_level * factor))
        self.scale(new_z / self._zoom_level, new_z / self._zoom_level)
        self._zoom_level = new_z

    def reset_zoom(self):
        self.resetTransform()
        self._zoom_level = 1.0

    # ------------------------------------------------------------------
    # Pan (middle mouse or right mouse)
    # ------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._panning   = True
            self._pan_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._panning and self._pan_start is not None:
            delta = event.position() - self._pan_start
            self._pan_start = event.position()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y()))
            event.accept()
            return
        # Forward mouse position for wire dragging
        scene_pos = self.mapToScene(event.position().toPoint())
        self._flow_scene.on_mouse_move_scene(scene_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            scene_pos = self.mapToScene(event.position().toPoint())
            self._flow_scene.on_mouse_release_scene(scene_pos)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._flow_scene.cancel_wire_drag()
        elif event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            for item in self._flow_scene.selectedItems():
                if isinstance(item, WireGraphicsItem):
                    self._flow_scene.request_delete_edge(item.edge.id)
                elif isinstance(item, NodeGraphicsItem):
                    self._flow_scene.request_delete_node(item.node.id)
        super().keyPressEvent(event)

    # ------------------------------------------------------------------
    # Drag-drop from palette
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasText():
            node_type = event.mimeData().text()
            scene_pos = self.mapToScene(event.position().toPoint())
            self.palette_drop.emit(node_type, scene_pos)
            event.acceptProposedAction()
