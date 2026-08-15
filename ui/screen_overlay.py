from PyQt6.QtCore import QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget

class ScreenAreaCaptureOverlay(QWidget):
    """Full-screen interactive selection overlay for capturing screen regions (Ctrl+Shift+S)."""
    area_captured   = pyqtSignal(int, int, int, int)  # x, y, width, height (legacy)
    region_captured = pyqtSignal(tuple)               # (x, y, w, h) — used by canvas / config panel

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        screen_geom = QApplication.primaryScreen().geometry()
        self.setGeometry(screen_geom)
        
        self._start_pos: QPoint | None = None
        self._current_pos: QPoint | None = None
        self._is_selecting = False
        self._auto_close = QTimer(self)
        self._auto_close.setSingleShot(True)
        self._auto_close.timeout.connect(self.cancel_capture)

    def start_capture(self):
        self._start_pos = None
        self._current_pos = None
        self._is_selecting = False
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self._auto_close.start(15000)

    def cancel_capture(self):
        self._auto_close.stop()
        self._is_selecting = False
        self._start_pos = None
        self._current_pos = None
        self.hide()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.cancel_capture()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._start_pos = event.pos()
            self._current_pos = event.pos()
            self._is_selecting = True
            self.update()

    def mouseMoveEvent(self, event):
        if self._is_selecting:
            self._current_pos = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._start_pos and self._current_pos:
            self._is_selecting = False
            rect = QRect(self._start_pos, self._current_pos).normalized()
            self.cancel_capture()
            if rect.width() > 5 and rect.height() > 5:
                self.area_captured.emit(rect.x(), rect.y(), rect.width(), rect.height())
                self.region_captured.emit((rect.x(), rect.y(), rect.width(), rect.height()))


    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancel_capture()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Keep the desktop visible. A heavy black dimmer can look like a hung
        # full-screen window and makes visual automation target the overlay.
        p.fillRect(self.rect(), QColor(0, 80, 120, 24))
        
        if self._start_pos and self._current_pos:
            rect = QRect(self._start_pos, self._current_pos).normalized()
            
            # Clear selected rectangle
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            p.fillRect(rect, Qt.GlobalColor.transparent)
            
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setPen(QPen(QColor("#00d4ff"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(rect)
            
            # Dimensions label
            p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            p.setPen(QColor("#00ff88"))
            lbl = f"{rect.width()} x {rect.height()} px"
            p.drawText(rect.x() + 5, max(20, rect.y() - 5), lbl)
        else:
            p.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
            p.setPen(QColor("#8ffcff"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Click & Drag to Capture Screen Area (Esc to Cancel)")
