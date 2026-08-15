"""
NodeGraphicsItem and PortItem — QGraphicsItem-based workflow node cards.
Replaces RenderableNodeWidget with proper QGraphicsScene integration.
"""
from __future__ import annotations
from typing import List, Optional

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush, QColor, QFont, QLinearGradient,
    QPainter, QPainterPath, QPen, QPixmap,
)
from PyQt6.QtWidgets import (
    QGraphicsItem, QGraphicsEllipseItem,
    QGraphicsTextItem, QMenu, QStyleOptionGraphicsItem, QWidget,
)

from models.node import WorkflowNode

# ---------------------------------------------------------------------------
# Category colour palette
# ---------------------------------------------------------------------------
CATEGORY_COLORS: dict[str, str] = {
    "Triggers":          "#ff6b35",
    "Automation":        "#00d4ff",
    "AI & Intelligence": "#9b59ff",
    "File System":       "#00e673",
    "Network":           "#ffd700",
    "Logic":             "#ff4488",
    "General":           "#5ab8cc",
    "Browser":           "#ff8c00",
    "Data":              "#22e0c8",
}

# Map category → Tabler icon alias
CATEGORY_ICONS: dict[str, str] = {
    "Triggers":          "bolt",
    "Automation":        "robot",
    "AI & Intelligence": "brain",
    "File System":       "folder",
    "Network":           "world",
    "Logic":             "branch",
    "General":           "sparkles",
    "Browser":           "world",
    "Data":              "database",
}

# Layout constants
PORT_R     = 7.0
NODE_W     = 210.0
HEADER_H   = 36.0
ROW_H      = 26.0
MIN_BODY_H = 30.0


# ---------------------------------------------------------------------------
# Signals carrier (QGraphicsItem can't inherit QObject)
# ---------------------------------------------------------------------------
class NodeSignals(QObject):
    node_selected     = pyqtSignal(str)                   # node_id
    node_moved        = pyqtSignal(str, float, float)     # node_id, x, y
    port_drag_started = pyqtSignal(str, str, bool, QPointF)  # node_id, port_name, is_output, scene_pos
    open_config       = pyqtSignal(str)                   # node_id → open config panel
    delete_requested  = pyqtSignal(str)                   # node_id
    duplicate_requested = pyqtSignal(str)                 # node_id


# ---------------------------------------------------------------------------
# PortItem — interactive port circle
# ---------------------------------------------------------------------------
class PortItem(QGraphicsEllipseItem):
    """Coloured circle representing one connection port on a node."""

    def __init__(
        self,
        port_name: str,
        is_output: bool,
        port_label: str,
        color: QColor,
        parent: "NodeGraphicsItem",
    ):
        super().__init__(parent)
        self.port_name  = port_name
        self.is_output  = is_output
        self.port_label = port_label
        self._color     = color
        self._hover     = False

        self.setRect(-PORT_R, -PORT_R, PORT_R * 2, PORT_R * 2)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self._refresh()

    def _refresh(self):
        if self._hover:
            pen_col  = self._color.lighter(140)
            fill_col = self._color
        else:
            pen_col  = self._color
            fill_col = QColor(
                self._color.red() // 5,
                self._color.green() // 5,
                self._color.blue() // 5,
            )
        self.setPen(QPen(pen_col, 2.0))
        self.setBrush(QBrush(fill_col))

    def hoverEnterEvent(self, event):
        self._hover = True
        self._refresh()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hover = False
        self._refresh()
        super().hoverLeaveEvent(event)

    def scene_center(self) -> QPointF:
        return self.mapToScene(QPointF(0, 0))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            parent = self.parentItem()
            if isinstance(parent, NodeGraphicsItem):
                parent._dragging_port = True
                parent.signals.port_drag_started.emit(
                    parent.node.id, self.port_name, self.is_output, self.scene_center()
                )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        sc = self.scene()
        if sc and hasattr(sc, "on_mouse_move_scene"):
            sc.on_mouse_move_scene(event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            parent = self.parentItem()
            if isinstance(parent, NodeGraphicsItem):
                parent._dragging_port = False
            sc = self.scene()
            if sc and hasattr(sc, "on_mouse_release_scene"):
                sc.on_mouse_release_scene(event.scenePos())
                event.accept()
                return
        super().mouseReleaseEvent(event)


# ---------------------------------------------------------------------------
# NodeGraphicsItem — full draggable node card
# ---------------------------------------------------------------------------
class NodeGraphicsItem(QGraphicsItem):
    """Draggable, painted workflow node used inside FlowGraphScene."""

    def __init__(self, node: WorkflowNode):
        super().__init__()
        self.node    = node
        self.signals = NodeSignals()
        self._ports: List[PortItem] = []
        self._hover  = False
        self._dragging_port = False

        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable,            True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable,         True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.setPos(node.x, node.y)
        self._rebuild_ports()

    # ------------------------------------------------------------------
    # Geometry helpers
    # ------------------------------------------------------------------
    def _body_height(self) -> float:
        n = max(len(self.node.inputs), len(self.node.outputs), 1)
        return max(MIN_BODY_H, n * ROW_H) + 8

    def total_height(self) -> float:
        return HEADER_H + self._body_height()

    def boundingRect(self) -> QRectF:
        return QRectF(-PORT_R, 0, NODE_W + PORT_R * 2, self.total_height())

    # ------------------------------------------------------------------
    # Port management
    # ------------------------------------------------------------------
    def _rebuild_ports(self):
        for p in self._ports:
            p.setParentItem(None)
        self._ports.clear()

        h = self.total_height()

        # Input ports — left side
        n_in = len(self.node.inputs)
        for i, port in enumerate(self.node.inputs):
            py = HEADER_H + self._body_height() * (i + 1) / (n_in + 1)
            pi = PortItem(port.name, False, port.label or port.name,
                          QColor("#00d4ff"), self)
            pi.setPos(0, py)
            self._ports.append(pi)

        # Output ports — right side
        n_out = len(self.node.outputs)
        for i, port in enumerate(self.node.outputs):
            py = HEADER_H + self._body_height() * (i + 1) / (n_out + 1)
            if port.name == "true":
                col = QColor("#00ff88")
            elif port.name == "false":
                col = QColor("#ff4488")
            elif port.name in ("loop", "each"):
                col = QColor("#9b59ff")
            else:
                col = QColor("#ffd700")
            pi = PortItem(port.name, True, port.label or port.name, col, self)
            pi.setPos(NODE_W, py)
            self._ports.append(pi)

    def get_input_port_scene_pos(self, port_name: str = "in") -> QPointF:
        for p in self._ports:
            if not p.is_output and p.port_name == port_name:
                return p.scene_center()
        return self.mapToScene(QPointF(0, self.total_height() / 2))

    def get_output_port_scene_pos(self, port_name: str = "out") -> QPointF:
        for p in self._ports:
            if p.is_output and p.port_name == port_name:
                return p.scene_center()
        for p in self._ports:
            if p.is_output:
                return p.scene_center()
        return self.mapToScene(QPointF(NODE_W, self.total_height() / 2))

    def notify_status_update(self):
        """Called externally when node.status changes — triggers repaint."""
        self.update()

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def paint(self, painter: QPainter,
              option: QStyleOptionGraphicsItem, widget: QWidget = None):
        h   = self.total_height()
        cat = CATEGORY_COLORS.get(self.node.category, "#5ab8cc")
        cat_col = QColor(cat)

        # ── Status / selection glow ──────────────────────────────────
        st = self.node.status
        if st == "running":
            border_col, pen_w = QColor("#00ffff"), 3.0
        elif st == "success":
            border_col, pen_w = QColor("#00ff88"), 2.5
        elif st == "error":
            border_col, pen_w = QColor("#ff3355"), 2.5
        elif self.isSelected():
            border_col, pen_w = QColor("#00d4ff"), 2.5
        else:
            border_col, pen_w = QColor("#1a3a50"), 1.5

        body = QRectF(0, 0, NODE_W, h)

        # ── Drop shadow ──────────────────────────────────────────────
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 70)))
        painter.drawRoundedRect(body.adjusted(4, 4, 4, 4), 10, 10)

        # ── Card background ──────────────────────────────────────────
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#0e2233"))
        bg.setColorAt(1.0, QColor("#07131c"))
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border_col, pen_w))
        painter.drawRoundedRect(body, 10, 10)

        # ── Header background ─────────────────────────────────────────
        hdr_path = QPainterPath()
        hdr_path.addRoundedRect(QRectF(0, 0, NODE_W, HEADER_H), 10, 10)
        # Flatten bottom of header shape
        hdr_path.addRect(QRectF(0, HEADER_H / 2, NODE_W, HEADER_H / 2))
        hdr_grad = QLinearGradient(0, 0, NODE_W, 0)
        hdr_grad.setColorAt(0.0, cat_col.darker(170))
        hdr_grad.setColorAt(1.0, cat_col.darker(230))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillPath(hdr_path, QBrush(hdr_grad))

        # ── Left accent bar ───────────────────────────────────────────
        accent_path = QPainterPath()
        accent_path.addRoundedRect(QRectF(0, 0, 4, h), 3, 3)
        painter.fillPath(accent_path, QBrush(cat_col))

        # ── Category icon + title ─────────────────────────────────────
        icon_x = 10
        try:
            from ui.icon_manager import TablerIcon
            icon_key = CATEGORY_ICONS.get(self.node.category, "sparkles")
            pm: QPixmap = TablerIcon.get_pixmap(icon_key, 16, cat)
            if not pm.isNull():
                painter.drawPixmap(icon_x, int(HEADER_H / 2 - 8), pm)
                icon_x += 22
        except Exception:
            pass

        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.setPen(QColor("#ffffff"))
        painter.drawText(
            QRectF(icon_x, 0, NODE_W - icon_x - 6, HEADER_H),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self.node.title,
        )

        # ── Config summary / status ───────────────────────────────────
        painter.setFont(QFont("Segoe UI", 7))
        if st == "running":
            painter.setPen(QColor("#00ffff"))
            sub = "● RUNNING"
        elif st == "success":
            painter.setPen(QColor("#00ff88"))
            sub = "✔ SUCCESS"
        elif st == "error":
            painter.setPen(QColor("#ff3355"))
            sub = f"✕ {self.node.error_msg[:22]}" if self.node.error_msg else "✕ ERROR"
        else:
            painter.setPen(QColor("#5a8fa3"))
            parts = [f"{k}: {str(v)[:14]}" for k, v in list(self.node.config.items())[:2]]
            sub = "  ·  ".join(parts) if parts else self.node.node_type

        painter.drawText(
            QRectF(10, HEADER_H + 4, NODE_W - 20, 18),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            sub,
        )

        # ── Output port labels ────────────────────────────────────────
        painter.setFont(QFont("Segoe UI", 7))
        n_out = len(self.node.outputs)
        for i, port in enumerate(self.node.outputs):
            py = HEADER_H + self._body_height() * (i + 1) / (n_out + 1)
            if port.name == "true":
                painter.setPen(QColor("#00ff88"))
            elif port.name == "false":
                painter.setPen(QColor("#ff4488"))
            else:
                painter.setPen(QColor("#ffd700"))
            painter.drawText(
                QRectF(NODE_W - 62, py - 8, 54, 16),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                port.label or port.name,
            )

        # ── Input port labels ─────────────────────────────────────────
        painter.setPen(QColor("#4a8fa3"))
        n_in = len(self.node.inputs)
        for i, port in enumerate(self.node.inputs):
            py = HEADER_H + self._body_height() * (i + 1) / (n_in + 1)
            painter.drawText(
                QRectF(10, py - 8, 60, 16),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                port.label or port.name,
            )

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def hoverEnterEvent(self, event):
        self._hover = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hover = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        # Check port hit first
        sp = event.scenePos()
        for pi in self._ports:
            if (pi.scene_center() - sp).manhattanLength() < PORT_R * 2.5:
                self._dragging_port = True
                self.signals.port_drag_started.emit(
                    self.node.id, pi.port_name, pi.is_output, pi.scene_center()
                )
                event.accept()
                return
        self._dragging_port = False
        self.signals.node_selected.emit(self.node.id)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if getattr(self, "_dragging_port", False):
            if self.scene() and hasattr(self.scene(), "on_mouse_move_scene"):
                self.scene().on_mouse_move_scene(event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if getattr(self, "_dragging_port", False):
            self._dragging_port = False
            if self.scene() and hasattr(self.scene(), "on_mouse_release_scene"):
                self.scene().on_mouse_release_scene(event.scenePos())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.signals.open_config.emit(self.node.id)
        event.accept()

    def contextMenuEvent(self, event):
        from PyQt6.QtWidgets import QMenu
        try:
            from ui.icon_manager import TablerIcon as TI
            def _ic(k, c): return TI.get_icon(k, 14, c)
        except Exception:
            def _ic(k, c): return None

        menu = QMenu()
        menu.setStyleSheet(
            "QMenu{background:#000c14;color:#8ffcff;border:1px solid #0d3347;font-family:'Segoe UI';font-size:12px;}"
            "QMenu::item:selected{background:#002d44;color:#00d4ff;}"
        )
        cfg_act = menu.addAction("⚙  Configure")
        dup_act = menu.addAction("⧉  Duplicate")
        menu.addSeparator()
        del_act = menu.addAction("🗑  Delete Node")

        chosen = menu.exec(event.screenPos().toPoint())
        if chosen == cfg_act:
            self.signals.open_config.emit(self.node.id)
        elif chosen == dup_act:
            self.signals.duplicate_requested.emit(self.node.id)
        elif chosen == del_act:
            self.signals.delete_requested.emit(self.node.id)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.node.x = value.x()
            self.node.y = value.y()
            self.signals.node_moved.emit(self.node.id, value.x(), value.y())
            # Recalculate connected bezier wire paths dynamically as node moves
            sc = self.scene()
            if sc:
                if hasattr(sc, "refresh_wires"):
                    sc.refresh_wires()
                sc.update()
        return super().itemChange(change, value)
