from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from models.node import WorkflowNode

CATEGORY_COLORS = {
    "Triggers": "#ff6b00",
    "Automation": "#00d4ff",
    "AI & Intelligence": "#9933ff",
    "File System": "#00ff88",
    "Network": "#ffcc00",
    "Logic": "#ff3366",
    "General": "#5ab8cc"
}

class RenderableNodeWidget(QWidget):
    """Custom-painted node card on the visual workflow canvas."""
    node_selected = pyqtSignal(str)
    node_moved = pyqtSignal(str, float, float)
    port_clicked = pyqtSignal(str, str, bool) # node_id, port_name, is_output

    NODE_W = 180
    NODE_H = 100

    def __init__(self, node: WorkflowNode, parent=None):
        super().__init__(parent)
        self.node = node
        self._is_dragging = False
        self._drag_start = QPointF()
        self.update_geometry()
        self.move(int(node.x), int(node.y))

    def update_geometry(self):
        num_out = len(self.node.outputs) if self.node.outputs else 1
        calc_h = max(100, 40 + num_out * 28)
        if self.height() != calc_h:
            self.setFixedHeight(calc_h)

    def get_input_port_pos(self) -> QPointF:
        return QPointF(self.x() + 4, self.y() + self.height() / 2)

    def get_output_port_pos(self, port_name: str = "out") -> QPointF:
        for idx, out_port in enumerate(self.node.outputs):
            if out_port.name == port_name:
                py = (self.height() / (len(self.node.outputs) + 1)) * (idx + 1)
                return QPointF(self.x() + self.width() - 4, self.y() + py)
        return QPointF(self.x() + self.width() - 4, self.y() + self.height() / 2)

    def mousePressEvent(self, event):
        pos = event.position()
        in_y = self.height() / 2

        # Check Input Port [+] click (Left edge, expanded hitbox)
        if pos.x() <= 32 and abs(pos.y() - in_y) <= 22:
            if event.button() == Qt.MouseButton.LeftButton:
                self.port_clicked.emit(self.node.id, "in", False)
                event.accept()
                return

        # Check Output Ports [+] click (Right edge, expanded hitbox)
        num_outputs = len(self.node.outputs) if self.node.outputs else 1
        for idx, out_port in enumerate(self.node.outputs):
            py = (self.height() / (num_outputs + 1)) * (idx + 1)
            if pos.x() >= self.width() - 32 and abs(pos.y() - py) <= 22:
                if event.button() == Qt.MouseButton.LeftButton:
                    self.port_clicked.emit(self.node.id, out_port.name, True)
                    event.accept()
                    return
                elif event.button() == Qt.MouseButton.RightButton:
                    self._show_port_context_menu(out_port.name)
                    event.accept()
                    return

        # Allow dragging node with Left OR Right mouse button
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._is_dragging = True
            self._drag_start = event.position()
            self.node_selected.emit(self.node.id)
            event.accept()

    def _show_port_context_menu(self, port_name: str):
        from PyQt6.QtWidgets import QMenu, QInputDialog
        from models.node import NodePort
        from ui.icon_manager import TablerIcon

        menu = QMenu(self)
        menu.setStyleSheet("background: #000c14; color: #8ffcff; border: 1px solid #0d3347;")

        act_add_port = menu.addAction("Add Output Port")
        act_add_port.setIcon(TablerIcon.get_icon("plus", 14, "#00d4ff"))

        act_spawn_node = menu.addAction("Create & Connect Output Node...")
        act_spawn_node.setIcon(TablerIcon.get_icon("bolt", 14, "#00ff88"))

        act_set_count = menu.addAction("Set Output Port Count...")
        act_set_count.setIcon(TablerIcon.get_icon("settings", 14, "#ffcc00"))

        action = menu.exec(self.cursor().pos())
        if action == act_add_port:
            new_port_name = f"out_{len(self.node.outputs) + 1}"
            self.node.outputs.append(NodePort(new_port_name, "flow", f"Out {len(self.node.outputs) + 1}"))
            self.update_geometry()
            self.update()
            canvas = self.window()
            if hasattr(canvas, "_rebuild_canvas"):
                canvas._rebuild_canvas()

        elif action == act_spawn_node:
            canvas = self.window()
            if hasattr(canvas, "_spawn_and_connect_menu"):
                canvas._spawn_and_connect_menu(self.node.id, port_name)

        elif action == act_set_count:
            count, ok = QInputDialog.getInt(self, "Output Ports", "How many output ports for this component?", len(self.node.outputs), 1, 10)
            if ok and count > 0:
                self.node.outputs = [NodePort(f"out_{i+1}", "flow", f"Out {i+1}") for i in range(count)]
                self.update_geometry()
                self.update()
                canvas = self.window()
                if hasattr(canvas, "_rebuild_canvas"):
                    canvas._rebuild_canvas()

    def mouseMoveEvent(self, event):
        canvas = self.window()
        if hasattr(canvas, "_wire_start") and canvas._wire_start:
            canvas.update()
        if self._is_dragging and event.buttons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton):
            new_pos = self.mapToParent(event.position() - self._drag_start)
            self.move(int(new_pos.x()), int(new_pos.y()))
            self.node_moved.emit(self.node.id, new_pos.x(), new_pos.y())
            event.accept()

    def mouseReleaseEvent(self, event):
        self._is_dragging = False

    def paintEvent(self, event):
        self.update_geometry()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0, 0, self.width(), self.height())
        cat_color = QColor(CATEGORY_COLORS.get(self.node.category, "#5ab8cc"))

        # Status border glow
        if self.node.status == "running":
            pen_color = QColor("#00ffff")
            pen_w = 3.0
        elif self.node.status == "success":
            pen_color = QColor("#00ff88")
            pen_w = 2.0
        elif self.node.status == "error":
            pen_color = QColor("#ff3355")
            pen_w = 2.5
        else:
            pen_color = QColor("#0d3347")
            pen_w = 1.5

        # Background Card
        p.setBrush(QBrush(QColor("#010f18")))
        p.setPen(QPen(pen_color, pen_w))
        p.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 8, 8)

        # Header Title Bar
        header_rect = QRectF(4, 4, self.width() - 8, 26)
        path = QPainterPath()
        path.addRoundedRect(header_rect, 8, 8)
        p.fillPath(path, QBrush(cat_color.darker(150)))

        # Header Text
        p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        p.setPen(QColor("#ffffff"))
        p.drawText(header_rect.adjusted(8, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   f"{self.node.icon} {self.node.title}")

        # Config Summary / Status Subtitle
        p.setFont(QFont("Courier New", 7))
        p.setPen(QColor("#8ffcff"))
        sub_text = self.node.status.upper() if self.node.status != "idle" else f"Type: {self.node.node_type}"
        p.drawText(QRectF(10, 36, self.width() - 20, 20), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, sub_text)

        # Draw Port (+) Plus Connectors
        # Input Port [+]
        in_y = self.height() / 2
        p.setBrush(QBrush(QColor("#001a29")))
        p.setPen(QPen(QColor("#00d4ff"), 1.5))
        p.drawEllipse(QPointF(6, in_y), 7, 7)
        p.setPen(QPen(QColor("#00ff88"), 2.0))
        p.drawLine(QPointF(3, in_y), QPointF(9, in_y))
        p.drawLine(QPointF(6, in_y - 3), QPointF(6, in_y + 3))

        # Output Ports [+]
        num_outputs = len(self.node.outputs) if self.node.outputs else 1
        for idx, out_port in enumerate(self.node.outputs):
            py = (self.height() / (num_outputs + 1)) * (idx + 1)
            port_color = QColor("#00ff88") if out_port.name == "true" else QColor("#ff3355") if out_port.name == "false" else QColor("#00d4ff")
            p.setBrush(QBrush(QColor("#001a29")))
            p.setPen(QPen(port_color, 1.5))
            p.drawEllipse(QPointF(self.width() - 6, py), 7, 7)
            p.setPen(QPen(port_color, 2.0))
            p.drawLine(QPointF(self.width() - 9, py), QPointF(self.width() - 3, py))
            p.drawLine(QPointF(self.width() - 6, py - 3), QPointF(self.width() - 6, py + 3))
