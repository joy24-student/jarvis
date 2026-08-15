"""
WireGraphicsItem — bezier curve drawn between two ports.
DragWireItem    — temporary wire shown while user is dragging from a port.
"""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsItem, QGraphicsPathItem, QStyleOptionGraphicsItem, QWidget

from models.edge import WorkflowEdge


def _make_bezier(p1: QPointF, p2: QPointF) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(p1)
    dx = max(40.0, abs(p2.x() - p1.x()) * 0.55)
    path.cubicTo(
        QPointF(p1.x() + dx, p1.y()),
        QPointF(p2.x() - dx, p2.y()),
        p2,
    )
    return path


class WireGraphicsItem(QGraphicsPathItem):
    """Permanent bezier wire connecting two node ports."""

    def __init__(self, edge: WorkflowEdge):
        super().__init__()
        self.edge = edge
        self._p1 = QPointF()
        self._p2 = QPointF()
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setZValue(-1)           # Draw behind nodes
        self.setAcceptHoverEvents(True)
        self._hover = False
        self._update_pen()

    def _update_pen(self):
        if self._hover:
            self.setPen(QPen(QColor("#00ffff"), 3.0))
        elif self.isSelected():
            self.setPen(QPen(QColor("#00d4ff"), 3.0))
        else:
            self.setPen(QPen(QColor("#00d4ff"), 2.2))
        self.setBrush(QBrush(Qt.BrushStyle.NoBrush))

    def update_path(self, p1: QPointF, p2: QPointF):
        self._p1 = p1
        self._p2 = p2
        self.setPath(_make_bezier(p1, p2))

    def hoverEnterEvent(self, event):
        self._hover = True
        self._update_pen()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hover = False
        self._update_pen()
        super().hoverLeaveEvent(event)

    def contextMenuEvent(self, event):
        from PyQt6.QtWidgets import QMenu
        menu = QMenu()
        menu.setStyleSheet(
            "QMenu{background:#000c14;color:#8ffcff;border:1px solid #0d3347;font-size:12px;}"
            "QMenu::item:selected{background:#002d44;}"
        )
        del_act = menu.addAction("🗑  Delete Connection")
        chosen = menu.exec(event.screenPos().toPoint())
        if chosen == del_act and self.scene():
            self.scene().request_delete_edge(self.edge.id)

    def boundingRect(self) -> QRectF:
        r = super().boundingRect()
        return r.adjusted(-5, -5, 5, 5)

    def shape(self):
        # Wider click zone for easier selection
        stroker = QPainterPath()
        stroker.addPath(self.path())
        from PyQt6.QtGui import QPainterPathStroker
        ps = QPainterPathStroker()
        ps.setWidth(12)
        return ps.createStroke(stroker)


class DragWireItem(QGraphicsItem):
    """Temporary wire shown while user is dragging from a port."""

    def __init__(self):
        super().__init__()
        self._p1 = QPointF()
        self._p2 = QPointF()
        self.setZValue(100)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def set_points(self, p1: QPointF, p2: QPointF):
        self.prepareGeometryChange()
        self._p1 = p1
        self._p2 = p2

    def boundingRect(self) -> QRectF:
        x1, y1 = self._p1.x(), self._p1.y()
        x2, y2 = self._p2.x(), self._p2.y()
        return QRectF(
            min(x1, x2) - 50, min(y1, y2) - 50,
            abs(x2 - x1) + 100, abs(y2 - y1) + 100,
        )

    def paint(self, painter: QPainter,
              option: QStyleOptionGraphicsItem, widget: QWidget = None):
        path = _make_bezier(self._p1, self._p2)
        pen = QPen(QColor("#00ff88"), 2.2, Qt.PenStyle.DashLine)
        pen.setDashPattern([6, 4])
        painter.setPen(pen)
        painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPath(path)

        # Endpoint glow dot
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#00ff88")))
        painter.drawEllipse(self._p2, 5, 5)
