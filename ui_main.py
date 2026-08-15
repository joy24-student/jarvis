from __future__ import annotations

import os
os.environ["QT_LOGGING_RULES"] = "qt.qpa.window.warning=false"

import datetime
import json
import math
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

from PyQt6.QtCore import (
    QEasingCurve, QMimeData, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt,
    QTimer, QUrl, pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush, QColor, QDragEnterEvent, QDropEvent, QFont, QFontDatabase,
    QCursor, QIcon, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
    QRadialGradient, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QTextEdit,
    QVBoxLayout, QWidget, QProgressBar,
)

from avatar_emotion import MOODS, infer_mood, visible_subtitle

def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR   = _base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE   = CONFIG_DIR / "api_keys.json"

_DEFAULT_W, _DEFAULT_H = 980, 700
_MIN_W,     _MIN_H     = 820, 580
_LEFT_W  = 148
_RIGHT_W = 340

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"


class C:
    IS_LIGHT  = False

    # Ultra-Professional Premium Dark Theme Tokens
    BG        = "#050b14"
    PANEL     = "#0a1322"
    PANEL2    = "#0f1c30"
    BORDER    = "#1e3a5f"
    BORDER_B  = "#0088cc"
    BORDER_A  = "#2a4a75"
    PRI       = "#00d4ff"
    PRI_DIM   = "#007a99"
    PRI_GHO   = "#002438"
    ACC       = "#ff6b00"
    ACC2      = "#ffcc00"
    GREEN     = "#00ff9d"
    GREEN_D   = "#00a865"
    RED       = "#ff3b5c"
    MUTED_C   = "#e11d48"
    TEXT      = "#e2f1f8"
    TEXT_DIM  = "#64748b"
    TEXT_MED  = "#94a3b8"
    WHITE     = "#f8fafc"
    DARK      = "#080e18"
    BAR_BG    = "#0c1829"

    @classmethod
    def set_theme(cls, light_mode: bool):
        cls.IS_LIGHT = light_mode
        if light_mode:
            cls.BG        = "#f1f5f9"
            cls.PANEL     = "#ffffff"
            cls.PANEL2    = "#f8fafc"
            cls.BORDER    = "#cbd5e1"
            cls.BORDER_B  = "#94a3b8"
            cls.BORDER_A  = "#b0bec5"
            cls.PRI       = "#0284c7"
            cls.PRI_DIM   = "#0369a1"
            cls.PRI_GHO   = "#e0f2fe"
            cls.ACC       = "#ea580c"
            cls.ACC2      = "#d97706"
            cls.GREEN     = "#16a34a"
            cls.GREEN_D   = "#15803d"
            cls.RED       = "#dc2626"
            cls.MUTED_C   = "#ef4444"
            cls.TEXT      = "#0f172a"
            cls.TEXT_DIM  = "#475569"
            cls.TEXT_MED  = "#334155"
            cls.WHITE     = "#0f172a"
            cls.DARK      = "#ffffff"
            cls.BAR_BG    = "#e2e8f0"
        else:
            cls.BG        = "#050b14"
            cls.PANEL     = "#0a1322"
            cls.PANEL2    = "#0f1c30"
            cls.BORDER    = "#1e3a5f"
            cls.BORDER_B  = "#0088cc"
            cls.BORDER_A  = "#2a4a75"
            cls.PRI       = "#00d4ff"
            cls.PRI_DIM   = "#007a99"
            cls.PRI_GHO   = "#002438"
            cls.ACC       = "#ff6b00"
            cls.ACC2      = "#ffcc00"
            cls.GREEN     = "#00ff9d"
            cls.GREEN_D   = "#00a865"
            cls.RED       = "#ff3b5c"
            cls.MUTED_C   = "#e11d48"
            cls.TEXT      = "#e2f1f8"
            cls.TEXT_DIM  = "#64748b"
            cls.TEXT_MED  = "#94a3b8"
            cls.WHITE     = "#f8fafc"
            cls.DARK      = "#080e18"
            cls.BAR_BG    = "#0c1829"

    @classmethod
    def get_global_qss(cls) -> str:
        if cls.IS_LIGHT:
            return f"""
                /* Universal Light Theme */
                QMainWindow, QDialog {{
                    background-color: {cls.BG};
                    color: {cls.TEXT};
                    font-family: 'Segoe UI', 'SF Pro Text', system-ui, sans-serif;
                }}
                QWidget {{
                    color: {cls.TEXT};
                    font-family: 'Segoe UI', 'SF Pro Text', system-ui, sans-serif;
                }}
                QFrame {{
                    border-color: {cls.BORDER};
                }}
                QLabel {{
                    color: {cls.TEXT};
                    background: transparent;
                }}
                QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox {{
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    padding: 6px 10px;
                    selection-background-color: {cls.PRI};
                    selection-color: #ffffff;
                }}
                QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
                    border: 1.5px solid {cls.PRI};
                }}
                QPushButton {{
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background-color: {cls.PRI_GHO};
                    border-color: {cls.PRI};
                    color: {cls.PRI};
                }}
                QPushButton:pressed {{
                    background-color: {cls.BAR_BG};
                }}
                QComboBox {{
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    padding: 4px 10px;
                }}
                QComboBox QAbstractItemView {{
                    background-color: #ffffff;
                    color: #0f172a;
                    selection-background-color: {cls.PRI_GHO};
                    selection-color: {cls.PRI};
                    border: 1px solid {cls.BORDER};
                }}
                QListWidget, QTreeWidget, QTableWidget {{
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    gridline-color: {cls.BORDER};
                }}
                QListWidget::item:hover, QTreeWidget::item:hover {{
                    background-color: {cls.PRI_GHO};
                }}
                QListWidget::item:selected, QTreeWidget::item:selected {{
                    background-color: {cls.PRI};
                    color: #ffffff;
                }}
                QScrollBar:vertical {{
                    background: {cls.BG};
                    width: 10px;
                    margin: 0px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:vertical {{
                    background: {cls.BORDER_B};
                    min-height: 20px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:vertical:hover {{
                    background: {cls.PRI};
                }}
                QScrollBar:horizontal {{
                    background: {cls.BG};
                    height: 10px;
                    margin: 0px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:horizontal {{
                    background: {cls.BORDER_B};
                    min-width: 20px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:horizontal:hover {{
                    background: {cls.PRI};
                }}
                QScrollBar::add-line, QScrollBar::sub-line {{
                    height: 0px; width: 0px;
                }}
                QProgressBar {{
                    background-color: {cls.BAR_BG};
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    text-align: center;
                    color: {cls.TEXT};
                }}
                QProgressBar::chunk {{
                    background-color: {cls.PRI};
                    border-radius: 5px;
                }}
                QMenu {{
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid {cls.BORDER};
                    border-radius: 8px;
                    padding: 4px;
                }}
                QMenu::item {{
                    padding: 6px 16px;
                    border-radius: 4px;
                }}
                QMenu::item:selected {{
                    background-color: {cls.PRI_GHO};
                    color: {cls.PRI};
                }}
                QToolTip {{
                    background-color: #0f172a;
                    color: #ffffff;
                    border: 1px solid {cls.BORDER};
                    border-radius: 4px;
                    padding: 4px 8px;
                }}
            """
        else:
            return f"""
                /* Universal Ultra-Premium Dark Theme */
                QMainWindow, QDialog {{
                    background-color: {cls.BG};
                    color: {cls.TEXT};
                    font-family: 'Segoe UI', 'Inter', system-ui, sans-serif;
                }}
                QWidget {{
                    color: {cls.TEXT};
                    font-family: 'Segoe UI', 'Inter', system-ui, sans-serif;
                }}
                QFrame {{
                    border-color: {cls.BORDER};
                }}
                QLabel {{
                    color: {cls.TEXT};
                    background: transparent;
                }}
                QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox {{
                    background-color: #040c17;
                    color: {cls.TEXT};
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    padding: 6px 10px;
                    selection-background-color: {cls.PRI_DIM};
                    selection-color: #ffffff;
                }}
                QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
                    border: 1.5px solid {cls.PRI};
                    background-color: #071526;
                }}
                QPushButton {{
                    background-color: #0a1628;
                    color: {cls.TEXT};
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    padding: 6px 14px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background-color: #0f233f;
                    border-color: {cls.PRI};
                    color: {cls.PRI};
                }}
                QPushButton:pressed {{
                    background-color: #06101e;
                }}
                QComboBox {{
                    background-color: #040c17;
                    color: {cls.TEXT};
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    padding: 4px 10px;
                }}
                QComboBox QAbstractItemView {{
                    background-color: #081220;
                    color: {cls.TEXT};
                    selection-background-color: #0f233f;
                    selection-color: {cls.PRI};
                    border: 1px solid {cls.BORDER};
                }}
                QListWidget, QTreeWidget, QTableWidget {{
                    background-color: #040c17;
                    color: {cls.TEXT};
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    gridline-color: {cls.BORDER};
                }}
                QListWidget::item:hover, QTreeWidget::item:hover {{
                    background-color: #0c1c33;
                    color: {cls.PRI};
                }}
                QListWidget::item:selected, QTreeWidget::item:selected {{
                    background-color: #0f2647;
                    color: {cls.GREEN};
                }}
                QScrollBar:vertical {{
                    background: {cls.BG};
                    width: 10px;
                    margin: 0px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:vertical {{
                    background: {cls.BORDER};
                    min-height: 20px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:vertical:hover {{
                    background: {cls.PRI_DIM};
                }}
                QScrollBar:horizontal {{
                    background: {cls.BG};
                    height: 10px;
                    margin: 0px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:horizontal {{
                    background: {cls.BORDER};
                    min-width: 20px;
                    border-radius: 5px;
                }}
                QScrollBar::handle:horizontal:hover {{
                    background: {cls.PRI_DIM};
                }}
                QScrollBar::add-line, QScrollBar::sub-line {{
                    height: 0px; width: 0px;
                }}
                QProgressBar {{
                    background-color: #081220;
                    border: 1px solid {cls.BORDER};
                    border-radius: 6px;
                    text-align: center;
                    color: {cls.TEXT};
                }}
                QProgressBar::chunk {{
                    background-color: {cls.PRI};
                    border-radius: 5px;
                }}
                QMenu {{
                    background-color: #081220;
                    color: {cls.TEXT};
                    border: 1px solid {cls.BORDER};
                    border-radius: 8px;
                    padding: 4px;
                }}
                QMenu::item {{
                    padding: 6px 16px;
                    border-radius: 4px;
                }}
                QMenu::item:selected {{
                    background-color: #0f233f;
                    color: {cls.PRI};
                }}
                QToolTip {{
                    background-color: #081220;
                    color: {cls.PRI};
                    border: 1px solid {cls.BORDER};
                    border-radius: 4px;
                    padding: 4px 8px;
                }}
            """


def qcol(h: str, a: int = 255) -> QColor:
    c = QColor(h); c.setAlpha(a); return c

class _SysMetrics:
    def __init__(self):
        self.cpu  = 0.0
        self.mem  = 0.0
        self.net  = 0.0   
        self.gpu  = -1.0  
        self.tmp  = -1.0  
        self._lock = threading.Lock()
        self._last_net = psutil.net_io_counters()
        self._last_net_t = time.time()
        self._running = True
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()

    def _loop(self):
        while self._running:
            try:
                self._update()
            except Exception:
                pass
            time.sleep(1.5)

    def _update(self):
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent

        nc  = psutil.net_io_counters()
        now = time.time()
        dt  = now - self._last_net_t
        if dt > 0:
            sent = (nc.bytes_sent - self._last_net.bytes_sent) / dt
            recv = (nc.bytes_recv - self._last_net.bytes_recv) / dt
            net  = (sent + recv) / (1024 * 1024)
        else:
            net = 0.0
        self._last_net   = nc
        self._last_net_t = now

        gpu = self._get_gpu()

        tmp = self._get_temp()

        with self._lock:
            self.cpu = cpu
            self.mem = mem
            self.net = net
            self.gpu = gpu
            self.tmp = tmp

    def _get_gpu(self) -> float:
        # NVIDIA
        try:
            r = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=2
            )
            if r.returncode == 0:
                vals = [float(v.strip()) for v in r.stdout.strip().split("\n") if v.strip()]
                if vals:
                    return sum(vals) / len(vals)
        except Exception:
            pass

        # AMD (Linux)
        if _OS == "Linux":
            try:
                r = subprocess.run(
                    ["rocm-smi", "--showuse", "--csv"],
                    capture_output=True, text=True, timeout=2
                )
                if r.returncode == 0:
                    for line in r.stdout.strip().split("\n"):
                        parts = line.split(",")
                        if len(parts) >= 2:
                            try:
                                return float(parts[1].strip().replace("%", ""))
                            except ValueError:
                                pass
            except Exception:
                pass

            # Intel GPU (Linux)
            try:
                r = subprocess.run(
                    ["intel_gpu_top", "-J", "-s", "500"],
                    capture_output=True, text=True, timeout=1
                )
                if r.returncode == 0 and "Render/3D" in r.stdout:
                    import re
                    m = re.search(r'"busy":\s*([\d.]+)', r.stdout)
                    if m:
                        return float(m.group(1))
            except Exception:
                pass

        # macOS — powermetrics (GPU Engine)
        if _OS == "Darwin":
            try:
                r = subprocess.run(
                    ["sudo", "-n", "powermetrics", "-n", "1", "-i", "500",
                     "--samplers", "gpu_power"],
                    capture_output=True, text=True, timeout=2
                )
                if r.returncode == 0 and "GPU" in r.stdout:
                    import re
                    m = re.search(r'GPU\s+Active:\s+([\d.]+)%', r.stdout)
                    if m:
                        return float(m.group(1))
            except Exception:
                pass

        return -1.0

    def _get_temp(self) -> float:
        try:
            temps = psutil.sensors_temperatures()
            candidates = ["coretemp", "k10temp", "cpu_thermal", "acpitz",
                          "cpu-thermal", "zenpower", "it8688"]
            for name in candidates:
                if name in temps:
                    entries = temps[name]
                    if entries:
                        return entries[0].current
            for entries in temps.values():
                if entries:
                    return entries[0].current
        except Exception:
            pass
        if _OS == "Darwin":
            try:
                r = subprocess.run(
                    ["osx-cpu-temp"], capture_output=True, text=True, timeout=2
                )
                if r.returncode == 0:
                    import re
                    m = re.search(r"([\d.]+)", r.stdout)
                    if m:
                        return float(m.group(1))
            except Exception:
                pass

        if _OS == "Windows":
            try:
                r = subprocess.run(
                    ["powershell", "-Command",
                     "(Get-WmiObject MSAcpi_ThermalZoneTemperature -Namespace root/wmi).CurrentTemperature"],
                    capture_output=True, text=True, timeout=3
                )
                if r.returncode == 0 and r.stdout.strip():
                    raw = float(r.stdout.strip().split("\n")[0])
                    return (raw / 10.0) - 273.15
            except Exception:
                pass

        return -1.0

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "cpu": self.cpu,
                "mem": self.mem,
                "net": self.net,
                "gpu": self.gpu,
                "tmp": self.tmp,
            }


_metrics = _SysMetrics()


MOTIVATION_QUOTES = [
    "✨ 'The best way to predict the future is to invent it.'",
    "🚀 'Jarvis Online. Great things never came from comfort zones.'",
    "⚡ 'Stay curious, keep building, change the world.'",
    "🌟 'Your potential is infinite. Push through the limits.'",
    "💡 'Small daily improvements create massive long-term success.'",
    "🔥 'Believe in yourself and you are halfway there.'",
    "🤖 'Stark Protocol Activated: Innovation leads the way.'"
]


class DesktopMotivationWidget(QWidget):
    """Vibrant desktop overlay widget displaying colorful ambient lighting gradients and rotating motivational quotes on the desktop home screen."""
    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(520, 68)
        self._quote_idx = 0
        self._tick = 0
        
        screen = QApplication.primaryScreen().availableGeometry()
        self.move((screen.width() - 520) // 2, 18)
        
        # Cross Button to close/hide desktop advice card
        close_btn = QPushButton("✕", self)
        close_btn.setToolTip("Close Desktop Advice Card")
        close_btn.setGeometry(self.width() - 34, 12, 22, 22)
        close_btn.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 51, 85, 0.25);
                color: #ff3355;
                border: 1px solid #ff3355;
                border-radius: 11px;
                padding: 0px;
                line-height: 20px;
            }
            QPushButton:hover {
                background: #ff3355;
                color: #ffffff;
            }
        """)
        close_btn.clicked.connect(self.hide)

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(40)
        
        self._quote_tmr = QTimer(self)
        self._quote_tmr.timeout.connect(self._rotate_quote)
        self._quote_tmr.start(10000)

    def _step(self):
        self._tick += 1
        self.update()

    def _rotate_quote(self):
        self._quote_idx = (self._quote_idx + 1) % len(MOTIVATION_QUOTES)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        
        rad = math.radians(self._tick * 1.5)
        cx, cy = W / 2, H / 2
        grad = QLinearGradient(QPointF(cx + math.cos(rad) * W, cy), QPointF(cx - math.cos(rad) * W, cy))
        grad.setColorAt(0.0, QColor(0, 240, 255, 180))
        grad.setColorAt(0.33, QColor(255, 0, 128, 180))
        grad.setColorAt(0.66, QColor(128, 0, 255, 180))
        grad.setColorAt(1.0, QColor(0, 255, 136, 180))
        
        rect = QRectF(2, 2, W - 4, H - 4)
        p.setBrush(QBrush(QColor(0, 8, 16, 215)))
        p.setPen(QPen(QBrush(grad), 1.8))
        p.drawRoundedRect(rect, 20, 20)
        
        p.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        p.setPen(QPen(QColor("#d8f8ff"), 1))
        quote = MOTIVATION_QUOTES[self._quote_idx]
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, quote)


def get_global_remote_url() -> str:
    try:
        from actions.remote_desktop.global_tunnel_manager import get_active_tunnel_url
        tunnel = get_active_tunnel_url()
        if tunnel:
            return tunnel.rstrip("/") + "/remote/"
    except Exception:
        pass
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return f"http://{ip}:5050/remote/"
    except Exception:
        return "http://127.0.0.1:5050/remote/"


class AdviceCardWidget(QFrame):
    """Dynamic glowing Advice & Motivation Card widget with Global Remote Link, quote refresh & speech readout."""
    QUOTES = [
        ("The best way to predict the future is to create it.", "Peter Drucker"),
        ("Do what you can, with what you have, where you are.", "Teddy Roosevelt"),
        ("Success is not final, failure is not fatal: it is the courage to continue that counts.", "Winston Churchill"),
        ("Your time is limited, so don't waste it living someone else's life.", "Steve Jobs"),
        ("Act as if what you do makes a difference. It does.", "William James"),
        ("Small daily improvements over time lead to stunning results.", "Robin Sharma"),
        ("Focus on being productive instead of busy.", "Tim Ferriss"),
        ("Quality is not an act, it is a habit.", "Aristotle"),
    ]
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #001524, stop:1 #002b47);
                border: 1.5px solid {C.PRI_DIM};
                border-radius: 8px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)
        
        top_row = QHBoxLayout()
        hdr = QLabel("💡 DAILY MOTIVATION & ADVICE")
        hdr.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.ACC2}; background: transparent; border: none;")
        top_row.addWidget(hdr)
        top_row.addStretch()
        
        ref_btn = QPushButton("🔄 Next")
        ref_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ref_btn.setFont(QFont("Courier New", 7))
        ref_btn.setStyleSheet(f"""
            QPushButton {{ background: #002233; color: {C.PRI}; border: 1px solid {C.PRI_DIM}; border-radius: 3px; padding: 2px 6px; }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        ref_btn.clicked.connect(self.next_quote)
        top_row.addWidget(ref_btn)

        close_btn = QPushButton("✕")
        close_btn.setToolTip("Close / Hide Daily Advice Card")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        close_btn.setStyleSheet("""
            QPushButton { background: rgba(255, 51, 85, 0.2); color: #ff3355; border: 1px solid #ff3355; border-radius: 3px; padding: 2px 6px; }
            QPushButton:hover { background: #ff3355; color: #ffffff; }
        """)
        close_btn.clicked.connect(self.hide)
        top_row.addWidget(close_btn)

        lay.addLayout(top_row)
        
        self.quote_lbl = QLabel()
        self.quote_lbl.setWordWrap(True)
        self.quote_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.quote_lbl.setStyleSheet(f"color: #e6f7ff; background: transparent; border: none;")
        lay.addWidget(self.quote_lbl)
        
        self.author_lbl = QLabel()
        self.author_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.author_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        self.author_lbl.setStyleSheet(f"color: {C.PRI}; background: transparent; border: none;")
        lay.addWidget(self.author_lbl)
        
        # 🌐 Global Remote Link Card Box
        remote_box = QFrame()
        remote_box.setStyleSheet(f"""
            QFrame {{
                background: rgba(0, 40, 70, 0.85);
                border: 1px dashed {C.ACC2};
                border-radius: 6px;
            }}
        """)
        rem_lay = QVBoxLayout(remote_box)
        rem_lay.setContentsMargins(6, 4, 6, 4)
        rem_lay.setSpacing(2)

        rem_hdr_lay = QHBoxLayout()
        rem_hdr = QLabel("🌐 GLOBAL REMOTE LINK")
        rem_hdr.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        rem_hdr.setStyleSheet(f"color: {C.ACC2}; background: transparent; border: none;")
        rem_hdr_lay.addWidget(rem_hdr)

        self.status_dot = QLabel("🟢 Active")
        self.status_dot.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        self.status_dot.setStyleSheet("color: #00ff88; background: transparent; border: none;")
        rem_hdr_lay.addWidget(self.status_dot)
        rem_hdr_lay.addStretch()

        rem_lay.addLayout(rem_hdr_lay)

        rem_btn_lay = QHBoxLayout()
        self.remote_url_lbl = QLabel()
        self.remote_url_lbl.setOpenExternalLinks(True)
        self.remote_url_lbl.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self.remote_url_lbl.setStyleSheet(f"color: #55ffff; background: transparent; border: none;")
        rem_btn_lay.addWidget(self.remote_url_lbl, stretch=1)

        copy_btn = QPushButton("📋 Copy")
        copy_btn.setToolTip("Copy Global Remote URL to Clipboard")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        copy_btn.setStyleSheet(f"""
            QPushButton {{ background: #003344; color: #55ffff; border: 1px solid #00aaaa; border-radius: 3px; padding: 2px 6px; }}
            QPushButton:hover {{ background: #005577; color: #ffffff; }}
        """)
        copy_btn.clicked.connect(self.copy_remote_url)
        rem_btn_lay.addWidget(copy_btn)

        open_btn = QPushButton("🔗 Open")
        open_btn.setToolTip("Open Remote Hub in Browser")
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
        open_btn.setStyleSheet(f"""
            QPushButton {{ background: #004422; color: #00ff88; border: 1px solid #00aa55; border-radius: 3px; padding: 2px 6px; }}
            QPushButton:hover {{ background: #007733; color: #ffffff; }}
        """)
        open_btn.clicked.connect(self.open_remote_url)
        rem_btn_lay.addWidget(open_btn)

        rem_lay.addLayout(rem_btn_lay)
        lay.addWidget(remote_box)

        self._curr_idx = 0
        self.next_quote()
        self.update_remote_url()

    def next_quote(self):
        q, a = self.QUOTES[self._curr_idx % len(self.QUOTES)]
        self._curr_idx += 1
        self.quote_lbl.setText(f'"{q}"')
        self.author_lbl.setText(f"— {a}")

    def update_remote_url(self):
        url = self.get_global_url()
        self._current_remote_url = url
        self.remote_url_lbl.setText(f'<a href="{url}" style="color: #55ffff; text-decoration: underline;">{url}</a>')

    def get_global_url(self) -> str:
        try:
            from actions.remote_desktop.global_tunnel_manager import get_active_tunnel_url
            tunnel = get_active_tunnel_url()
            if tunnel:
                return tunnel.rstrip("/") + "/remote/"
        except Exception:
            pass
        import socket
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return f"http://{ip}:5050/remote/"
        except Exception:
            return "http://127.0.0.1:5050/remote/"

    def copy_remote_url(self):
        cb = QApplication.clipboard()
        if cb:
            cb.setText(self._current_remote_url)
            self.status_dot.setText("📋 Copied!")
            QTimer.singleShot(2000, lambda: self.status_dot.setText("🟢 Active"))

    def open_remote_url(self):
        import webbrowser
        webbrowser.open(self._current_remote_url)


class OnboardingWizardWindow(QDialog):
    """Animated 4-Step First-Time Setup Wizard with Skip button for SMTP, Google Workspace, YouTube & Gemini APIs."""
    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(540, 520)
        self.step_idx = 0
        
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(0, 0, 0, 0)
        
        box = QWidget()
        box.setObjectName("OnboardBox")
        box.setStyleSheet(f"""
            QWidget#OnboardBox {{
                background: #020b18;
                border: 2px solid {C.PRI};
                border-radius: 12px;
            }}
        """)
        box_lay = QVBoxLayout(box)
        box_lay.setContentsMargins(20, 16, 20, 16)
        
        hdr_row = QHBoxLayout()
        title = QLabel("🚀 J.A.R.V.I.S SETUP WIZARD")
        title.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        hdr_row.addWidget(title)
        hdr_row.addStretch()
        
        skip_btn = QPushButton("⏩ SKIP SETUP")
        skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        skip_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        skip_btn.setStyleSheet(f"""
            QPushButton {{ background: #281800; color: #ffaa00; border: 1px solid #aa6600; border-radius: 4px; padding: 4px 8px; }}
            QPushButton:hover {{ background: #482800; border: 1px solid #ffbb00; }}
        """)
        skip_btn.clicked.connect(self.accept)
        hdr_row.addWidget(skip_btn)
        box_lay.addLayout(hdr_row)
        
        self.stack = QStackedWidget()
        
        def _lbl(text, font=None, style_sheet=None):
            w = QLabel(text)
            if font:
                w.setFont(font)
            if style_sheet:
                w.setStyleSheet(style_sheet)
            return w
        
        p1 = QWidget(); l1 = QVBoxLayout(p1)
        l1.addWidget(_lbl("Step 1 of 4: Live Voice Core & Gemini API Key", font=QFont("Segoe UI", 10, QFont.Weight.Bold), style_sheet=f"color: {C.ACC2};"))
        self.input_gemini_key = QLineEdit()
        self.input_gemini_key.setPlaceholderText("Enter Gemini Live API Key (AI_STUDIO_KEY)...")
        self.input_gemini_key.setStyleSheet(f"background: #00121c; color: #d8f8ff; border: 1px solid {C.PRI_DIM}; border-radius: 4px; padding: 6px;")
        l1.addWidget(_lbl("Gemini Live API Key:", style_sheet="color: #bbb;"))
        l1.addWidget(self.input_gemini_key)
        l1.addStretch()
        self.stack.addWidget(p1)
        
        p2 = QWidget(); l2 = QVBoxLayout(p2)
        l2.addWidget(_lbl("Step 2 of 4: SMTP Mail Server Credentials", font=QFont("Segoe UI", 10, QFont.Weight.Bold), style_sheet=f"color: {C.ACC2};"))
        self.input_smtp_host = QLineEdit(); self.input_smtp_host.setPlaceholderText("smtp.gmail.com")
        self.input_smtp_port = QLineEdit(); self.input_smtp_port.setPlaceholderText("587")
        self.input_smtp_user = QLineEdit(); self.input_smtp_user.setPlaceholderText("your_email@gmail.com")
        self.input_smtp_pass = QLineEdit(); self.input_smtp_pass.setPlaceholderText("App Password...")
        self.input_smtp_pass.setEchoMode(QLineEdit.EchoMode.Password)
        for w_inp in [self.input_smtp_host, self.input_smtp_port, self.input_smtp_user, self.input_smtp_pass]:
            w_inp.setStyleSheet(f"background: #00121c; color: #d8f8ff; border: 1px solid {C.PRI_DIM}; border-radius: 4px; padding: 6px;")
        l2.addWidget(_lbl("SMTP Server Host & Port:", style_sheet="color: #bbb;"))
        l2.addWidget(self.input_smtp_host)
        l2.addWidget(self.input_smtp_port)
        l2.addWidget(_lbl("User Email & App Password:", style_sheet="color: #bbb;"))
        l2.addWidget(self.input_smtp_user)
        l2.addWidget(self.input_smtp_pass)
        l2.addStretch()
        self.stack.addWidget(p2)
        
        p3 = QWidget(); l3 = QVBoxLayout(p3)
        l3.addWidget(_lbl("Step 3 of 4: Google Workspace (Drive, Calendar, Sheets)", font=QFont("Segoe UI", 10, QFont.Weight.Bold), style_sheet=f"color: {C.ACC2};"))
        self.input_drive_token = QLineEdit(); self.input_drive_token.setPlaceholderText("Google Drive Token / JSON Path...")
        self.input_calendar_id = QLineEdit(); self.input_calendar_id.setPlaceholderText("Google Calendar ID (e.g. primary)...")
        self.input_sheets_key  = QLineEdit(); self.input_sheets_key.setPlaceholderText("Google Sheets API Key...")
        for w_inp in [self.input_drive_token, self.input_calendar_id, self.input_sheets_key]:
            w_inp.setStyleSheet(f"background: #00121c; color: #d8f8ff; border: 1px solid {C.PRI_DIM}; border-radius: 4px; padding: 6px;")
        l3.addWidget(_lbl("Google Drive Access Token Path:", style_sheet="color: #bbb;"))
        l3.addWidget(self.input_drive_token)
        l3.addWidget(_lbl("Google Calendar Sync ID:", style_sheet="color: #bbb;"))
        l3.addWidget(self.input_calendar_id)
        l3.addWidget(_lbl("Google Sheets API Key:", style_sheet="color: #bbb;"))
        l3.addWidget(self.input_sheets_key)
        l3.addStretch()
        self.stack.addWidget(p3)
        
        p4 = QWidget(); l4 = QVBoxLayout(p4)
        l4.addWidget(_lbl("Step 4 of 4: YouTube Data API Key", font=QFont("Segoe UI", 10, QFont.Weight.Bold), style_sheet=f"color: {C.ACC2};"))
        self.input_youtube_key = QLineEdit(); self.input_youtube_key.setPlaceholderText("YouTube Data API v3 Key...")
        self.input_youtube_key.setStyleSheet(f"background: #00121c; color: #d8f8ff; border: 1px solid {C.PRI_DIM}; border-radius: 4px; padding: 6px;")
        l4.addWidget(_lbl("YouTube API Key:", style_sheet="color: #bbb;"))
        l4.addWidget(self.input_youtube_key)
        l4.addStretch()
        self.stack.addWidget(p4)
        
        box_lay.addWidget(self.stack)
        
        nav_row = QHBoxLayout()
        self.back_btn = QPushButton("◀ Back")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self._prev_step)
        self.back_btn.setEnabled(False)
        nav_row.addWidget(self.back_btn)
        
        nav_row.addStretch()
        
        self.next_btn = QPushButton("Next ▶")
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.setStyleSheet(f"""
            QPushButton {{ background: #003d22; color: {C.GREEN}; border: 1.5px solid {C.GREEN}; border-radius: 4px; padding: 6px 16px; font-weight: bold; }}
            QPushButton:hover {{ background: #005f33; }}
        """)
        self.next_btn.clicked.connect(self._next_step)
        nav_row.addWidget(self.next_btn)
        box_lay.addLayout(nav_row)
        
        main_lay.addWidget(box)

    def _next_step(self):
        if self.step_idx < self.stack.count() - 1:
            self.step_idx += 1
            self.stack.setCurrentIndex(self.step_idx)
            self.back_btn.setEnabled(True)
            if self.step_idx == self.stack.count() - 1:
                self.next_btn.setText("🎉 Finish & Launch")
        else:
            self.accept()

    def _prev_step(self):
        if self.step_idx > 0:
            self.step_idx -= 1
            self.stack.setCurrentIndex(self.step_idx)
            self.next_btn.setText("Next ▶")
            if self.step_idx == 0:
                self.back_btn.setEnabled(False)


class AnimatedGlowTextEdit(QTextEdit):
    """Custom QTextEdit with multi-color animated glowing border gradient that automatically resizes in BOTH width and height as text is entered."""
    returnPressed = pyqtSignal()

    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFont(QFont("Courier New", 10))
        self._glow_angle = 0
        self._glow_timer = QTimer(self)
        self._glow_timer.timeout.connect(self._rotate_glow)
        self._glow_timer.start(35)
        self.textChanged.connect(self._auto_size)
        self.setStyleSheet("""
            QTextEdit {
                background: #000a12;
                color: #d8f8ff;
                border: 2px solid transparent;
                border-radius: 8px;
                padding: 6px 10px;
                selection-background-color: #003344;
            }
        """)
        self._auto_size()

    def _auto_size(self):
        doc = self.document()
        w = self.viewport().width() if self.viewport().width() > 0 else 240
        doc.setTextWidth(w)
        calc_h = max(38, min(160, int(doc.size().height()) + 14))
        self.setFixedHeight(calc_h)
        self.updateGeometry()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Return and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            event.accept()
            self.returnPressed.emit()
        else:
            super().keyPressEvent(event)

    def _rotate_glow(self):
        self._glow_angle = (self._glow_angle + 4) % 360
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.viewport().rect()).adjusted(1, 1, -1, -1)
        
        rad = math.radians(self._glow_angle)
        cx, cy = rect.center().x(), rect.center().y()
        w, h = rect.width(), rect.height()
        
        x1 = cx + math.cos(rad) * w
        y1 = cy + math.sin(rad) * h
        x2 = cx - math.cos(rad) * w
        y2 = cy - math.sin(rad) * h
        
        grad = QLinearGradient(QPointF(x1, y1), QPointF(x2, y2))
        if self.hasFocus():
            grad.setColorAt(0.0, QColor("#00ffff"))
            grad.setColorAt(0.33, QColor("#ff007f"))
            grad.setColorAt(0.66, QColor("#7f00ff"))
            grad.setColorAt(1.0, QColor("#00ff88"))
            pen_width = 2.2
        else:
            grad.setColorAt(0.0, QColor("#007a99"))
            grad.setColorAt(0.5, QColor("#ff6b00"))
            grad.setColorAt(1.0, QColor("#00d4ff"))
            pen_width = 1.2
            
        p.setPen(QPen(QBrush(grad), pen_width))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, 8, 8)


class AnimatedGlowLineEdit(QLineEdit):
    """Custom QLineEdit with an eye-catching animated multi-color glowing border gradient and stable container sizing."""
    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self._glow_angle = 0
        self._glow_timer = QTimer(self)
        self._glow_timer.timeout.connect(self._rotate_glow)
        self._glow_timer.start(35)
        self.setStyleSheet("""
            QLineEdit {
                background: #000a12;
                color: #d8f8ff;
                border: 2px solid transparent;
                border-radius: 8px;
                padding: 5px 10px;
                font-family: 'Courier New', monospace;
                font-size: 13px;
            }
        """)

    def _auto_size(self):
        pass  # Sizing managed by layout manager without keystroke width jitter

    def _rotate_glow(self):
        self._glow_angle = (self._glow_angle + 4) % 360
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        
        rad = math.radians(self._glow_angle)
        cx, cy = rect.center().x(), rect.center().y()
        w, h = rect.width(), rect.height()
        
        x1 = cx + math.cos(rad) * w
        y1 = cy + math.sin(rad) * h
        x2 = cx - math.cos(rad) * w
        y2 = cy - math.sin(rad) * h
        
        grad = QLinearGradient(QPointF(x1, y1), QPointF(x2, y2))
        if self.hasFocus():
            grad.setColorAt(0.0, QColor("#00ffff"))
            grad.setColorAt(0.33, QColor("#ff007f"))
            grad.setColorAt(0.66, QColor("#7f00ff"))
            grad.setColorAt(1.0, QColor("#00ff88"))
            pen_width = 2.2
        else:
            grad.setColorAt(0.0, QColor("#007a99"))
            grad.setColorAt(0.5, QColor("#ff6b00"))
            grad.setColorAt(1.0, QColor("#00d4ff"))
            pen_width = 1.2
            
        p.setPen(QPen(QBrush(grad), pen_width))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, 8, 8)


def _draw_character_avatar(p: QPainter, cx: float, cy: float, sz: float, theme: str, mood: str, state: str, muted: bool, speaking: bool, tick: int):
    """Renders character avatar with support for DORAEMON, LOVELY_EMOJI, CIRCULAR_FACE, CYBERPUNK, and JARVIS themes."""
    if theme == "DORAEMON":
        _draw_doraemon_avatar(p, cx, cy, sz, mood, state, muted, speaking, tick)
    elif theme == "LOVELY_EMOJI":
        _draw_lovely_emoji_avatar(p, cx, cy, sz, mood, state, muted, speaking, tick)
    elif theme == "CIRCULAR_FACE":
        _draw_circular_face_avatar(p, cx, cy, sz, mood, state, muted, speaking, tick)
    elif theme == "CYBERPUNK":
        _draw_cyberpunk_avatar(p, cx, cy, sz, mood, state, muted, speaking, tick)
    else:
        _draw_jarvis_arc_avatar(p, cx, cy, sz, mood, state, muted, speaking, tick)


def _draw_lovely_emoji_avatar(p: QPainter, cx: float, cy: float, sz: float, mood: str, state: str, muted: bool, speaking: bool, tick: int):
    """Renders a 100% pixel-perfect 3D Glossy Golden Emoji Avatar matching the user's reference UI design image."""
    r_head = sz * 0.43
    
    bob_y = math.sin(tick * 0.3) * 3.0 if mood == "DANCING" else 0.0
    cy += bob_y

    # 1. Base Shadow Glow underneath the sphere (blue ambient shadow)
    glow_grad = QRadialGradient(QPointF(cx, cy + r_head * 0.9), r_head * 0.7)
    glow_grad.setColorAt(0.0, QColor(0, 120, 255, 120))
    glow_grad.setColorAt(1.0, QColor(0, 120, 255, 0))
    p.setBrush(QBrush(glow_grad))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(cx - r_head * 0.8, cy + r_head * 0.5, r_head * 1.6, r_head * 0.6))

    # 2. Main 3D Glossy Golden Sphere Head Radial Gradient
    sphere_grad = QRadialGradient(QPointF(cx - r_head * 0.25, cy - r_head * 0.35), r_head * 1.45)
    if muted:
        sphere_grad.setColorAt(0.0, QColor("#ffe580"))
        sphere_grad.setColorAt(0.4, QColor("#ffaa00"))
        sphere_grad.setColorAt(0.85, QColor("#cc3300"))
        sphere_grad.setColorAt(1.0, QColor("#881100"))
    else:
        sphere_grad.setColorAt(0.0, QColor("#fff475"))  # Bright top-left specularity
        sphere_grad.setColorAt(0.35, QColor("#ffc400")) # Rich golden body
        sphere_grad.setColorAt(0.78, QColor("#ff7700")) # Warm amber-orange lower shading
        sphere_grad.setColorAt(1.0, QColor("#d64500"))  # Deep orange bottom rim shadow

    p.setBrush(QBrush(sphere_grad))
    p.setPen(QPen(QColor("#cc5200" if not muted else "#881100"), 1.2))
    p.drawEllipse(QRectF(cx - r_head, cy - r_head, r_head * 2, r_head * 2))

    # 3. Soft Spherical Peach-Orange Blush Cheeks
    cheek_w = r_head * 0.28
    cheek_h = r_head * 0.24
    cheek_y = cy + r_head * 0.08
    ch_l_cx = cx - r_head * 0.54
    ch_r_cx = cx + r_head * 0.54

    # Left cheek 3D gradient
    ch_l_grad = QRadialGradient(QPointF(ch_l_cx - cheek_w * 0.15, cheek_y - cheek_h * 0.15), cheek_w * 1.1)
    ch_l_grad.setColorAt(0.0, QColor(255, 160, 110, 220))
    ch_l_grad.setColorAt(0.6, QColor(255, 110, 65, 180))
    ch_l_grad.setColorAt(1.0, QColor(255, 80, 40, 0))
    p.setBrush(QBrush(ch_l_grad))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(ch_l_cx - cheek_w/2, cheek_y - cheek_h/2, cheek_w, cheek_h))

    # Right cheek 3D gradient
    ch_r_grad = QRadialGradient(QPointF(ch_r_cx - cheek_w * 0.15, cheek_y - cheek_h * 0.15), cheek_w * 1.1)
    ch_r_grad.setColorAt(0.0, QColor(255, 160, 110, 220))
    ch_r_grad.setColorAt(0.6, QColor(255, 110, 65, 180))
    ch_r_grad.setColorAt(1.0, QColor(255, 80, 40, 0))
    p.setBrush(QBrush(ch_r_grad))
    p.drawEllipse(QRectF(ch_r_cx - cheek_w/2, cheek_y - cheek_h/2, cheek_w, cheek_h))

    # 4. Eyebrows (Dark Espresso Curved Arches)
    brow_y = cy - r_head * 0.44
    brow_w = r_head * 0.32
    ex_l_cx = cx - r_head * 0.32
    ex_r_cx = cx + r_head * 0.32

    p.setPen(QPen(QColor("#2d1400"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    
    if mood == "ANGRY":
        p.drawLine(QPointF(ex_l_cx - brow_w * 0.5, brow_y - 4), QPointF(ex_l_cx + brow_w * 0.4, brow_y + 4))
        p.drawLine(QPointF(ex_r_cx + brow_w * 0.5, brow_y - 4), QPointF(ex_r_cx - brow_w * 0.4, brow_y + 4))
    elif mood in ("CRY", "SAD"):
        p.drawLine(QPointF(ex_l_cx - brow_w * 0.5, brow_y + 4), QPointF(ex_l_cx + brow_w * 0.4, brow_y - 3))
        p.drawLine(QPointF(ex_r_cx + brow_w * 0.5, brow_y + 4), QPointF(ex_r_cx - brow_w * 0.4, brow_y - 3))
    else:
        # Natural curved eyebrows as shown in image
        p.drawArc(QRectF(ex_l_cx - brow_w * 0.5, brow_y - 6, brow_w, r_head * 0.20), 20 * 16, 140 * 16)
        p.drawArc(QRectF(ex_r_cx - brow_w * 0.5, brow_y - 6, brow_w, r_head * 0.20), 20 * 16, 140 * 16)

    # 5. Eyes (Glossy Dark Espresso Spheres with Specular Catchlights)
    eye_w = r_head * 0.25
    eye_h = r_head * 0.30
    eye_y = cy - r_head * 0.16

    if mood in ("CRY", "SAD"):
        p.setPen(QPen(QColor("#2d1400"), 3))
        p.drawArc(QRectF(ex_l_cx - eye_w/2, eye_y - 2, eye_w, eye_h * 0.7), 0, 180 * 16)
        p.drawArc(QRectF(ex_r_cx - eye_w/2, eye_y - 2, eye_w, eye_h * 0.7), 0, 180 * 16)
        p.setBrush(QBrush(QColor("#00bfff")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(ex_l_cx - 3, eye_y + 8, 6, 11))
        p.drawEllipse(QRectF(ex_r_cx - 3, eye_y + 8, 6, 11))
    elif mood == "HOT":
        p.setBrush(QBrush(QColor("#111111")))
        p.setPen(QPen(QColor("#ffaa00"), 1.8))
        p.drawRoundedRect(QRectF(ex_l_cx - eye_w * 0.8, eye_y - 4, eye_w * 1.6, eye_h * 0.8), 4, 4)
        p.drawRoundedRect(QRectF(ex_r_cx - eye_w * 0.8, eye_y - 4, eye_w * 1.6, eye_h * 0.8), 4, 4)
        p.drawLine(QPointF(ex_l_cx, eye_y + 2), QPointF(ex_r_cx, eye_y + 2))
    elif mood in ("LAUGH", "SMILE", "DANCING"):
        p.setPen(QPen(QColor("#2d1400"), 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(ex_l_cx - eye_w/2, eye_y - 4, eye_w, eye_h * 0.7), 0, 180 * 16)
        p.drawArc(QRectF(ex_r_cx - eye_w/2, eye_y - 4, eye_w, eye_h * 0.7), 0, 180 * 16)
    else:
        # 3D Glossy Dark Pupil Gradient
        pupil_grad_l = QRadialGradient(QPointF(ex_l_cx - eye_w * 0.15, eye_y - eye_h * 0.2), eye_w * 0.9)
        pupil_grad_l.setColorAt(0.0, QColor("#3d1f05"))
        pupil_grad_l.setColorAt(0.6, QColor("#1a0a00"))
        pupil_grad_l.setColorAt(1.0, QColor("#0d0400"))
        p.setBrush(QBrush(pupil_grad_l))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(ex_l_cx - eye_w/2, eye_y - eye_h/2, eye_w, eye_h))

        pupil_grad_r = QRadialGradient(QPointF(ex_r_cx - eye_w * 0.15, eye_y - eye_h * 0.2), eye_w * 0.9)
        pupil_grad_r.setColorAt(0.0, QColor("#3d1f05"))
        pupil_grad_r.setColorAt(0.6, QColor("#1a0a00"))
        pupil_grad_r.setColorAt(1.0, QColor("#0d0400"))
        p.setBrush(QBrush(pupil_grad_r))
        p.drawEllipse(QRectF(ex_r_cx - eye_w/2, eye_y - eye_h/2, eye_w, eye_h))

        # Bright White Specular Catchlight Dots at top-right of pupils (matching image)
        catch_r = eye_w * 0.28
        p.setBrush(QBrush(QColor("#ffffff")))
        p.drawEllipse(QRectF(ex_l_cx + eye_w * 0.05, eye_y - eye_h * 0.35, catch_r, catch_r))
        p.drawEllipse(QRectF(ex_r_cx + eye_w * 0.05, eye_y - eye_h * 0.35, catch_r, catch_r))

    # 6. Mouth (Closed Smiling Curve, opens smoothly when speaking)
    mouth_y = cy + r_head * 0.18
    mouth_w = r_head * 0.52
    
    if speaking:
        talk_h = (math.sin(tick * 0.28) * 0.5 + 0.5) * (r_head * 0.24) + (r_head * 0.08)
        p.setBrush(QBrush(QColor("#9e1b1b")))
        p.setPen(QPen(QColor("#2a0d00"), 2.2))
        p.drawChord(QRectF(cx - mouth_w/2, mouth_y, mouth_w, talk_h * 1.3), 180 * 16, 180 * 16)
        # Inner tongue highlight
        p.setBrush(QBrush(QColor("#d63636")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - mouth_w * 0.22, mouth_y + talk_h * 0.5, mouth_w * 0.44, talk_h * 0.5))
    elif mood == "LAUGH":
        smile_h = r_head * 0.28
        p.setBrush(QBrush(QColor("#9e1b1b")))
        p.setPen(QPen(QColor("#2a0d00"), 2.5))
        p.drawChord(QRectF(cx - mouth_w/2, mouth_y, mouth_w, smile_h), 180 * 16, 180 * 16)
        p.setBrush(QBrush(QColor("#d63636")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - mouth_w * 0.22, mouth_y + smile_h * 0.4, mouth_w * 0.44, smile_h * 0.5))
    elif mood in ("CRY", "SAD", "ANGRY"):
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2a0d00"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx - mouth_w/2, mouth_y + 8, mouth_w, r_head * 0.28), 0, 180 * 16)
    else:
        # Elegant Closed Smiling Curve (Mouth Closed)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2a0d00"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx - mouth_w/2, mouth_y, mouth_w, r_head * 0.28), 180 * 16, 180 * 16)


def _draw_circular_face_avatar(p: QPainter, cx: float, cy: float, sz: float, mood: str, state: str, muted: bool, speaking: bool, tick: int):
    """Router for 3D Glossy Golden Emoji Face Avatar."""
    _draw_lovely_emoji_avatar(p, cx, cy, sz, mood, state, muted, speaking, tick)


def _draw_doraemon_avatar(p: QPainter, cx: float, cy: float, sz: float, mood: str, state: str, muted: bool, speaking: bool, tick: int):
    """Render a bounded, stateful Doraemon-style avatar at both HUD sizes."""
    mood = mood if mood in MOODS else "IDLE"
    if mood == "IDLE" and state in ("THINKING", "PROCESSING"):
        mood = "ASKING"
    r_head = sz * 0.265
    cy -= r_head * 0.08
    if mood == "DANCING":
        cy += math.sin(tick * 0.22) * r_head * 0.10
    
    # 1. 3D Feet (Two White Ovals at Bottom)
    foot_w = r_head * 0.52
    foot_h = r_head * 0.26
    foot_y = cy + r_head * 1.55
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(QPen(QColor("#222222"), 1.8))
    p.drawEllipse(QRectF(cx - r_head * 0.58 - foot_w/2, foot_y, foot_w, foot_h))
    p.drawEllipse(QRectF(cx + r_head * 0.58 - foot_w/2, foot_y, foot_w, foot_h))

    # 2. Red 3D Tail Ball at Bottom Left
    tail_r = r_head * 0.16
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#607d8b" if muted else "#0077ee"), r_head * 0.12,
                  Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(
        QPointF(cx - r_head * 0.58, cy + r_head * 1.06),
        QPointF(cx - r_head * 0.98, cy + r_head * 1.10),
    )
    p.setBrush(QBrush(QColor("#ff0022")))
    p.setPen(QPen(QColor("#990011"), 1.2))
    p.drawEllipse(QRectF(cx - r_head * 1.1 - tail_r, cy + r_head * 1.1, tail_r * 2, tail_r * 2))

    # 3. 3D Torso / Body (Blue Gradient)
    body_w = r_head * 1.35
    body_h = r_head * 1.15
    body_y = cy + r_head * 0.55
    body_grad = QRadialGradient(QPointF(cx - body_w * 0.2, body_y + body_h * 0.3), body_w * 1.1)
    body_grad.setColorAt(0.0, QColor("#8aa6b8" if muted else "#1aa0ff"))
    body_grad.setColorAt(0.6, QColor("#587080" if muted else "#0077ee"))
    body_grad.setColorAt(1.0, QColor("#354854" if muted else "#0044bb"))
    p.setBrush(QBrush(body_grad))
    p.setPen(QPen(QColor("#0033aa"), 1.8))
    p.drawRoundedRect(QRectF(cx - body_w/2, body_y, body_w, body_h), 22, 22)

    # 4. White Belly Circle & D-Pocket
    belly_r = r_head * 0.52
    belly_cy = body_y + body_h * 0.48
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(QPen(QColor("#222222"), 1.5))
    p.drawEllipse(QRectF(cx - belly_r, belly_cy - belly_r, belly_r * 2, belly_r * 2))
    # D-Shaped Pocket
    pocket_w = belly_r * 1.35
    pocket_h = belly_r * 0.90
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(QPen(QColor("#222222"), 1.8))
    p.drawChord(QRectF(cx - pocket_w/2, belly_cy - pocket_h * 0.3, pocket_w, pocket_h * 1.4), 180 * 16, 180 * 16)

    # 5. Waving Right Arm & Left Arm
    wave_amount = 18.0 if speaking or mood in ("SMILE", "LAUGH", "DANCING") else 3.0
    wave_angle = math.sin(tick * 0.15) * wave_amount
    arm_len = r_head * 0.75
    arm_rad = math.radians(-38 + wave_angle)
    
    arm_start_x = cx - r_head * 0.65
    arm_start_y = cy + r_head * 0.65
    arm_end_x   = arm_start_x + arm_len * math.cos(arm_rad)
    arm_end_y   = arm_start_y + arm_len * math.sin(arm_rad)
    
    arm_color = QColor("#607d8b" if muted else "#0077ee")
    p.setPen(QPen(arm_color, r_head * 0.28, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(arm_start_x, arm_start_y), QPointF(arm_end_x, arm_end_y))
    
    hand_r = r_head * 0.22
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(QPen(QColor("#222222"), 1.8))
    p.drawEllipse(QRectF(arm_end_x - hand_r, arm_end_y - hand_r, hand_r * 2, hand_r * 2))

    # Left Arm
    left_arm_x = cx + r_head * 0.72
    left_arm_y = cy + r_head * 0.85
    p.setPen(QPen(arm_color, r_head * 0.26, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(cx + r_head * 0.55, cy + r_head * 0.75), QPointF(left_arm_x, left_arm_y))
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(QPen(QColor("#222222"), 1.8))
    p.drawEllipse(QRectF(left_arm_x - hand_r*0.9, left_arm_y - hand_r*0.9, hand_r * 1.8, hand_r * 1.8))

    # 6. Main 3D Blue Head Base
    head_grad = QRadialGradient(QPointF(cx - r_head * 0.25, cy - r_head * 0.35), r_head * 1.45)
    head_grad.setColorAt(0.0, QColor("#9bb3c2" if muted else "#1aa0ff"))
    head_grad.setColorAt(0.55, QColor("#607d8b" if muted else "#0080ff"))
    head_grad.setColorAt(1.0, QColor("#37474f" if muted else "#0055cc"))
    p.setBrush(QBrush(head_grad))
    p.setPen(QPen(QColor("#0033aa"), 2.0))
    p.drawEllipse(QRectF(cx - r_head, cy - r_head, r_head * 2, r_head * 2))

    # 7. White Face Oval
    r_face_w = r_head * 0.86
    r_face_h = r_head * 0.76
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(QPen(QColor("#222222"), 1.5))
    p.drawEllipse(QRectF(cx - r_face_w, cy - r_face_h * 0.65, r_face_w * 2, r_face_h * 1.65))

    # 8. Red 3D Collar Band & Glossy Yellow Bell
    collar_y = cy + r_head * 0.60
    collar_w = r_head * 1.25
    collar_h = r_head * 0.16
    p.setBrush(QBrush(QColor("#ee0022")))
    p.setPen(QPen(QColor("#990011"), 1.5))
    p.drawRoundedRect(QRectF(cx - collar_w/2, collar_y, collar_w, collar_h), 5, 5)

    bell_r = r_head * 0.15
    bell_cy = collar_y + collar_h * 0.7
    bell_grad = QRadialGradient(QPointF(cx - bell_r * 0.3, bell_cy - bell_r * 0.3), bell_r * 1.3)
    bell_grad.setColorAt(0.0, QColor("#fff066"))
    bell_grad.setColorAt(0.6, QColor("#ffcc00"))
    bell_grad.setColorAt(1.0, QColor("#b88600"))
    p.setBrush(QBrush(bell_grad))
    p.setPen(QPen(QColor("#664400"), 1.5))
    p.drawEllipse(QRectF(cx - bell_r, bell_cy - bell_r, bell_r * 2, bell_r * 2))
    p.setPen(QPen(QColor("#332200"), 2.0))
    p.drawLine(QPointF(cx - bell_r * 0.8, bell_cy - bell_r * 0.1), QPointF(cx + bell_r * 0.8, bell_cy - bell_r * 0.1))
    p.setBrush(QBrush(QColor("#332200")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(cx - 3, bell_cy + 1, 6, 6))

    # 9. Red 3D Nose Ball
    r_nose = r_head * 0.14
    nose_cy = cy - r_head * 0.10
    nose_grad = QRadialGradient(QPointF(cx - r_nose * 0.3, nose_cy - r_nose * 0.3), r_nose * 1.3)
    nose_grad.setColorAt(0.0, QColor("#ff6677"))
    nose_grad.setColorAt(0.5, QColor("#ff0022"))
    nose_grad.setColorAt(1.0, QColor("#990011"))
    p.setBrush(QBrush(nose_grad))
    p.setPen(QPen(QColor("#880011"), 1.5))
    p.drawEllipse(QRectF(cx - r_nose, nose_cy - r_nose, r_nose * 2, r_nose * 2))
    p.setBrush(QBrush(QColor("#ffffff")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(cx - r_nose * 0.4, nose_cy - r_nose * 0.5, r_nose * 0.5, r_nose * 0.5))

    # Vertical Nose Line down to mouth center line
    p.setPen(QPen(QColor("#222222"), 2.2))
    p.drawLine(QPointF(cx, nose_cy + r_nose), QPointF(cx, cy + r_head * 0.22))

    # 10. Whiskers (6 Black Lines: 3 Left, 3 Right)
    w_len = r_head * 0.40
    for dy, ang in [(-r_head * 0.08, -8), (r_head * 0.04, 0), (r_head * 0.16, 8)]:
        rad = math.radians(ang)
        p.drawLine(QPointF(cx - r_head * 0.22, cy + dy), QPointF(cx - r_head * 0.22 - w_len * math.cos(rad), cy + dy + w_len * math.sin(rad)))
        p.drawLine(QPointF(cx + r_head * 0.22, cy + dy), QPointF(cx + r_head * 0.22 + w_len * math.cos(rad), cy + dy - w_len * math.sin(rad)))

    # 11. Eyes (White Vertical Egg-Ovals Touching in Middle)
    eye_w = r_head * 0.28
    eye_h = r_head * 0.38
    eye_cy = cy - r_head * 0.34
    ex_l = cx - eye_w * 0.50
    ex_r = cx + eye_w * 0.50

    blink = tick % 180 < 5 and not speaking
    wink = mood in ("SMILE", "LAUGH") and 112 <= tick % 240 <= 126

    def _open_eye(x: float, pupil_dx: float = 0.0, pupil_dy: float = 0.0):
        p.setBrush(QBrush(QColor("#ffffff")))
        p.setPen(QPen(QColor("#222222"), 2.0))
        p.drawEllipse(QRectF(x - eye_w/2, eye_cy - eye_h/2, eye_w, eye_h))
        p.setBrush(QBrush(QColor("#111111")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(x - 3.5 + pupil_dx, eye_cy - 4 + pupil_dy, 7, 11))
        p.setBrush(QBrush(QColor("#ffffff")))
        p.drawEllipse(QRectF(x - 1 + pupil_dx, eye_cy - 3 + pupil_dy, 3, 3))

    def _closed_eye(x: float, happy: bool = True):
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#222222"), 2.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        start = 0 if happy else 180 * 16
        p.drawArc(QRectF(x - eye_w/2, eye_cy - 2, eye_w, eye_h * 0.55), start, 180 * 16)

    if mood == "EMOTIONAL":
        for x in (ex_l, ex_r):
            heart = QPainterPath(QPointF(x, eye_cy + eye_h * 0.24))
            heart.cubicTo(x - eye_w * 0.75, eye_cy - eye_h * 0.08, x - eye_w * 0.42, eye_cy - eye_h * 0.52, x, eye_cy - eye_h * 0.18)
            heart.cubicTo(x + eye_w * 0.42, eye_cy - eye_h * 0.52, x + eye_w * 0.75, eye_cy - eye_h * 0.08, x, eye_cy + eye_h * 0.24)
            p.setPen(QPen(QColor("#b00035"), 1.2))
            p.setBrush(QBrush(QColor("#ff3b6b")))
            p.drawPath(heart)
    elif mood in ("LAUGH", "DANCING"):
        _closed_eye(ex_l, True)
        _closed_eye(ex_r, True)
    elif blink:
        _closed_eye(ex_l, True)
        _closed_eye(ex_r, True)
    else:
        pupil_dx = r_head * 0.04 if mood == "ASKING" else 0.0
        pupil_dy = r_head * 0.05 if mood in ("SAD", "CRY") else 0.0
        _open_eye(ex_l, pupil_dx, pupil_dy)
        if wink:
            _closed_eye(ex_r, True)
        else:
            _open_eye(ex_r, pupil_dx, pupil_dy)

    # Eyebrows carry the emotion even when the eyes are open.
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#222222"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    brow_y = eye_cy - eye_h * 0.65
    if mood == "ANGRY":
        p.drawLine(QPointF(ex_l - eye_w * 0.45, brow_y - 2), QPointF(ex_l + eye_w * 0.35, brow_y + 3))
        p.drawLine(QPointF(ex_r + eye_w * 0.45, brow_y - 2), QPointF(ex_r - eye_w * 0.35, brow_y + 3))
    elif mood in ("SAD", "CRY", "SYMPATHY"):
        p.drawLine(QPointF(ex_l - eye_w * 0.42, brow_y + 3), QPointF(ex_l + eye_w * 0.30, brow_y - 2))
        p.drawLine(QPointF(ex_r + eye_w * 0.42, brow_y + 3), QPointF(ex_r - eye_w * 0.30, brow_y - 2))
    elif mood == "ASKING":
        p.drawArc(QRectF(ex_l - eye_w/2, brow_y - 3, eye_w, eye_h * 0.35), 10 * 16, 160 * 16)
        p.drawLine(QPointF(ex_r - eye_w * 0.4, brow_y + 1), QPointF(ex_r + eye_w * 0.4, brow_y + 1))

    if mood == "CRY":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(70, 180, 255, 220)))
        p.drawEllipse(QRectF(ex_l - 2, eye_cy + eye_h * 0.48, 4, r_head * 0.24))
        p.drawEllipse(QRectF(ex_r - 2, eye_cy + eye_h * 0.48, 4, r_head * 0.24))
    elif mood == "HOT":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(70, 190, 255, 220)))
        sweat = QPainterPath(QPointF(cx + r_head * 0.78, cy - r_head * 0.52))
        sweat.quadTo(cx + r_head * 0.62, cy - r_head * 0.25, cx + r_head * 0.80, cy - r_head * 0.20)
        sweat.quadTo(cx + r_head * 0.98, cy - r_head * 0.25, cx + r_head * 0.78, cy - r_head * 0.52)
        p.drawPath(sweat)

    # 12. Mouth (Closed Wide Smile in Idle as in Image 1; Open Cavity with Orange Tongue when Speaking as in Image 2)
    mouth_cy = cy + r_head * 0.22
    mouth_w  = r_head * 0.68

    if mood in ("LAUGH", "DANCING"):
        laugh_h = r_head * (0.38 if speaking else 0.34)
        p.setBrush(QBrush(QColor("#880011")))
        p.setPen(QPen(QColor("#222222"), 2.3))
        p.drawChord(QRectF(cx - mouth_w/2, mouth_cy, mouth_w, laugh_h), 180 * 16, 180 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#ff6655")))
        p.drawEllipse(QRectF(cx - mouth_w * 0.22, mouth_cy + laugh_h * 0.42, mouth_w * 0.44, laugh_h * 0.40))
    elif mood in ("SAD", "CRY", "SYMPATHY"):
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#222222"), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        frown_h = r_head * (0.22 + (0.03 if speaking and tick % 16 < 8 else 0.0))
        p.drawArc(QRectF(cx - mouth_w/2, mouth_cy + r_head * 0.10, mouth_w, frown_h), 0, 180 * 16)
    elif mood == "ANGRY":
        p.setPen(QPen(QColor("#222222"), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mouth_tilt = 2 if speaking and tick % 16 < 8 else 0
        p.drawLine(QPointF(cx - mouth_w * 0.34, mouth_cy + 2 + mouth_tilt), QPointF(cx + mouth_w * 0.34, mouth_cy - 1))
    elif mood == "ASKING":
        p.setBrush(QBrush(QColor("#880011")))
        p.setPen(QPen(QColor("#222222"), 2.0))
        ask_h = r_head * (0.26 if speaking and tick % 16 < 8 else 0.20)
        p.drawEllipse(QRectF(cx - mouth_w * 0.14, mouth_cy, mouth_w * 0.28, ask_h))
    elif speaking:
        talk_h = (math.sin(tick * 0.28) * 0.5 + 0.5) * (r_head * 0.28) + (r_head * 0.14)
        p.setBrush(QBrush(QColor("#880011")))
        p.setPen(QPen(QColor("#222222"), 2.5))
        p.drawChord(QRectF(cx - mouth_w/2, mouth_cy, mouth_w, talk_h * 1.3), 180 * 16, 180 * 16)
        p.setBrush(QBrush(QColor("#ff5500")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - mouth_w * 0.26, mouth_cy + talk_h * 0.45, mouth_w * 0.52, talk_h * 0.55))
    elif muted:
        p.setPen(QPen(QColor("#333333"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx - mouth_w * 0.24, mouth_cy + 2), QPointF(cx + mouth_w * 0.24, mouth_cy + 2))
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#222222"), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx - mouth_w/2, mouth_cy - 4, mouth_w, r_head * 0.30), 180 * 16, 180 * 16)
        curl_r = r_head * 0.09
        p.drawArc(QRectF(cx - mouth_w/2 - curl_r*0.5, mouth_cy - 2, curl_r, curl_r), 60 * 16, 140 * 16)
        p.drawArc(QRectF(cx + mouth_w/2 - curl_r*0.5, mouth_cy - 2, curl_r, curl_r), -20 * 16, 140 * 16)


# Backward-compatible alias for integrations that imported the original typo.
_draw_doreamon_avatar = _draw_doraemon_avatar


def _draw_cyberpunk_avatar(p: QPainter, cx: float, cy: float, sz: float, mood: str, state: str, muted: bool, speaking: bool, tick: int):
    """Renders Stark Cyberpunk Neon Red & Gold AI Avatar."""
    r_core = sz * 0.38
    core_col = QColor("#ff0055") if muted else (QColor("#ffaa00") if speaking else QColor("#ff0044"))
    sec_col  = QColor("#ffcc00")
    
    p.setPen(QPen(QBrush(core_col), 2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    ang = (tick * 3) % 360
    p.drawArc(QRectF(cx - r_core * 1.2, cy - r_core * 1.2, r_core * 2.4, r_core * 2.4), int(ang * 16), 120 * 16)
    p.drawArc(QRectF(cx - r_core * 1.2, cy - r_core * 1.2, r_core * 2.4, r_core * 2.4), int((ang + 180) * 16), 120 * 16)
    
    grad = QRadialGradient(QPointF(cx, cy), r_core)
    grad.setColorAt(0.0, QColor("#ffffff"))
    grad.setColorAt(0.4, core_col)
    grad.setColorAt(1.0, sec_col)
    p.setBrush(QBrush(grad))
    p.setPen(QPen(sec_col, 1.5))
    p.drawEllipse(QRectF(cx - r_core, cy - r_core, r_core * 2, r_core * 2))


def _draw_jarvis_arc_avatar(p: QPainter, cx: float, cy: float, sz: float, mood: str, state: str, muted: bool, speaking: bool, tick: int):
    """Renders a futuristic sci-fi JARVIS Holographic Arc Reactor AI Core."""
    r_core = sz * 0.38
    
    if muted:
        core_col = QColor("#ff1a44")
        sec_col  = QColor("#880018")
        glow_a   = int(80 + 30 * math.sin(tick * 0.05))
    elif speaking:
        core_col = QColor("#ff6b00")
        sec_col  = QColor("#ffcc00")
        glow_a   = int(160 + 85 * math.sin(tick * 0.3))
    elif state in ("THINKING", "PROCESSING"):
        core_col = QColor("#ffaa00")
        sec_col  = QColor("#00d4ff")
        glow_a   = int(140 + 50 * math.sin(tick * 0.2))
    else:
        core_col = QColor("#00f0ff")
        sec_col  = QColor("#006699")
        glow_a   = int(120 + 40 * math.sin(tick * 0.1))

    for i in range(5, 0, -1):
        r_aura = r_core * (1.0 + i * 0.18)
        alpha  = max(0, min(255, int(glow_a * (0.25 / i))))
        p.setBrush(QBrush(qcol(core_col.name(), alpha)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - r_aura, cy - r_aura, r_aura * 2, r_aura * 2))

    ang1 = (tick * 2.5) % 360
    ang2 = (-tick * 1.8) % 360
    r_ring1 = r_core * 1.25
    r_ring2 = r_core * 1.08
    
    p.setPen(QPen(qcol(core_col.name(), 200), 2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(cx - r_ring1, cy - r_ring1, r_ring1 * 2, r_ring1 * 2), int(ang1 * 16), 110 * 16)
    p.drawArc(QRectF(cx - r_ring1, cy - r_ring1, r_ring1 * 2, r_ring1 * 2), int((ang1 + 180) * 16), 110 * 16)
    
    p.setPen(QPen(qcol(sec_col.name(), 180), 1.5))
    p.drawArc(QRectF(cx - r_ring2, cy - r_ring2, r_ring2 * 2, r_ring2 * 2), int(ang2 * 16), 80 * 16)
    p.drawArc(QRectF(cx - r_ring2, cy - r_ring2, r_ring2 * 2, r_ring2 * 2), int((ang2 + 180) * 16), 80 * 16)

    grad = QRadialGradient(QPointF(cx, cy), r_core)
    grad.setColorAt(0.0, QColor("#ffffff"))
    grad.setColorAt(0.35, core_col)
    grad.setColorAt(0.85, sec_col)
    grad.setColorAt(1.0, QColor("#000810"))
    
    p.setBrush(QBrush(grad))
    p.setPen(QPen(qcol(core_col.name(), 220), 1.5))
    p.drawEllipse(QRectF(cx - r_core, cy - r_core, r_core * 2, r_core * 2))

    if speaking:
        p.setPen(QPen(qcol("#ffffff", 230), 2))
        wave_h = math.sin(tick * 0.4) * (r_core * 0.4)
        p.drawLine(QPointF(cx - r_core * 0.5, cy), QPointF(cx - r_core * 0.2, cy - wave_h))
        p.drawLine(QPointF(cx - r_core * 0.2, cy - wave_h), QPointF(cx, cy + wave_h))
        p.drawLine(QPointF(cx, cy + wave_h), QPointF(cx + r_core * 0.2, cy - wave_h))
        p.drawLine(QPointF(cx + r_core * 0.2, cy - wave_h), QPointF(cx + r_core * 0.5, cy))
    elif muted:
        p.setPen(QPen(qcol("#ffffff", 240), 2.5))
        p.drawLine(QPointF(cx - r_core * 0.35, cy - r_core * 0.35), QPointF(cx + r_core * 0.35, cy + r_core * 0.35))
        p.drawLine(QPointF(cx - r_core * 0.35, cy + r_core * 0.35), QPointF(cx + r_core * 0.35, cy - r_core * 0.35))
    else:
        p.setBrush(QBrush(QColor("#ffffff")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), 3.5, 3.5)


HISTORY_FILE = CONFIG_DIR / "chat_history.json"


class ChatHistoryManager:
    @staticmethod
    def load_history() -> list[dict]:
        if not HISTORY_FILE.exists():
            return []
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []

    @staticmethod
    def add_entry(sender: str, text: str):
        if not text or not text.strip():
            return
        hist = ChatHistoryManager.load_history()
        entry = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sender": sender,
            "text": text.strip()
        }
        hist.append(entry)
        if len(hist) > 500:
            hist = hist[-500:]
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            HISTORY_FILE.write_text(json.dumps(hist, indent=2), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def clear_history():
        try:
            if HISTORY_FILE.exists():
                HISTORY_FILE.unlink()
        except Exception:
            pass


class ChatTimelineWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("J.A.R.V.I.S — Chat Timeline & History")
        self.resize(620, 520)
        self.setStyleSheet(f"""
            QWidget {{
                background: {C.BG};
                color: {C.TEXT};
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        
        hdr = QLabel("⏳  CHAT TIMELINE & CONVERSATION HISTORY")
        hdr.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(hdr)
        
        self.search_input = AnimatedGlowLineEdit("Filter chat history by keyword…")
        self.search_input.textChanged.connect(self.refresh_logs)
        lay.addWidget(self.search_input)
        
        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setFont(QFont("Courier New", 9))
        self.log_display.setStyleSheet(f"""
            QTextEdit {{
                background: {C.PANEL};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
                padding: 8px;
            }}
        """)
        lay.addWidget(self.log_display, stretch=1)
        
        btn_row = QHBoxLayout()
        clr_btn = QPushButton("🗑  Clear History")
        clr_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        clr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clr_btn.setStyleSheet(f"background: #200008; color: {C.RED}; border: 1px solid {C.RED}; border-radius: 4px; padding: 4px 10px;")
        clr_btn.clicked.connect(self._clear_history)
        btn_row.addWidget(clr_btn)
        
        btn_row.addStretch()
        
        exp_btn = QPushButton("💾  Export Log")
        exp_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        exp_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        exp_btn.setStyleSheet(f"background: {C.PANEL2}; color: {C.PRI}; border: 1px solid {C.PRI_DIM}; border-radius: 4px; padding: 4px 10px;")
        exp_btn.clicked.connect(self._export_history)
        btn_row.addWidget(exp_btn)
        
        lay.addLayout(btn_row)
        self.refresh_logs()
        
    def refresh_logs(self):
        query = self.search_input.text().lower().strip()
        history = ChatHistoryManager.load_history()
        
        self.log_display.clear()
        cursor = self.log_display.textCursor()
        
        for entry in history:
            txt = entry.get("text", "")
            sender = entry.get("sender", "SYS")
            ts = entry.get("timestamp", "")
            
            if query and query not in txt.lower() and query not in sender.lower():
                continue
                
            fmt = cursor.charFormat()
            if sender.lower() == "you":
                fmt.setForeground(QBrush(qcol(C.WHITE)))
                prefix = f"[{ts}] 👤 You: "
            elif sender.lower() in ("jarvis", "ai"):
                fmt.setForeground(QBrush(qcol(C.PRI)))
                prefix = f"[{ts}] 🤖 J.A.R.V.I.S: "
            else:
                fmt.setForeground(QBrush(qcol(C.ACC2)))
                prefix = f"[{ts}] ◈ {sender}: "
                
            cursor.insertText(prefix + txt + "\n\n", fmt)
        self.log_display.ensureCursorVisible()

    def _clear_history(self):
        ChatHistoryManager.clear_history()
        self.refresh_logs()
        
    def _export_history(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Chat History", str(Path.home() / "jarvis_chat_history.txt"), "Text Files (*.txt);;JSON Files (*.json)")
        if path:
            hist = ChatHistoryManager.load_history()
            if path.endswith(".json"):
                Path(path).write_text(json.dumps(hist, indent=2), encoding="utf-8")
                lines = [f"[{e.get('timestamp')}] {e.get('sender')}: {e.get('text')}" for e in hist]
                Path(path).write_text("\n".join(lines), encoding="utf-8")


class SpokenSubtitleOverlay(QWidget):
    """Click-through, always-on-top subtitles for JARVIS speech."""

    expired = pyqtSignal()

    def __init__(self):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        transparent_input = getattr(Qt.WindowType, "WindowTransparentForInput", None)
        if transparent_input is not None:
            flags |= transparent_input
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        show_without_activation = getattr(Qt.WidgetAttribute, "WA_ShowWithoutActivating", None)
        if show_without_activation is not None:
            self.setAttribute(show_without_activation)
        self.setObjectName("SpokenSubtitleOverlay")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setFont(QFont("Segoe UI", 15, QFont.Weight.DemiBold))
        self.label.setStyleSheet(
            "QLabel { color: white; background: rgba(3, 10, 20, 226); "
            "border: 1px solid rgba(0, 212, 255, 190); border-radius: 12px; "
            "padding: 12px 22px; }"
        )
        layout.addWidget(self.label)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._expire)
        self.hide()

    def set_text(self, text: str, final: bool = False):
        text = visible_subtitle(text)
        if not text:
            self.clear()
            return
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is None:
            return
        geometry = screen.availableGeometry()
        width = max(420, min(1100, int(geometry.width() * 0.78)))
        self.label.setFixedWidth(width - 32)
        self.label.setText(text)
        self.adjustSize()
        height = self.sizeHint().height()
        self.setFixedSize(width, height)
        bottom_gap = max(48, int(geometry.height() * 0.07))
        self.move(
            geometry.x() + (geometry.width() - width) // 2,
            geometry.y() + geometry.height() - height - bottom_gap,
        )
        self.show()
        self.raise_()
        self._hide_timer.stop()
        if final:
            duration = max(3000, min(10000, 1800 + len(text) * 32))
            self._hide_timer.start(duration)
        else:
            self._hide_timer.start(9000)

    def clear(self):
        self._hide_timer.stop()
        self.label.clear()
        self.hide()

    def _expire(self):
        self.clear()
        self.expired.emit()


class MiniHudCanvas(QWidget):
    """Compact 52x52 animated HUD face avatar for floating widget with multi-theme and mood support."""
    def __init__(self, face_path: str, parent=None):
        super().__init__(parent)
        self.setFixedSize(52, 52)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.muted = False
        self.speaking = False
        self.state = "LISTENING"
        self.theme = "DORAEMON"
        self.mood  = "IDLE"
        self._tick = 0
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(30)

    def _step(self):
        self._tick += 1
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2
        _draw_character_avatar(p, cx, cy, self.width(), self.theme, self.mood, self.state, self.muted, self.speaking, self._tick)


class FloatingJarvisWidget(QWidget):
    """Always-on-top desktop floating pod widget with character avatar face, mic mute toggle, and text input flyout popover."""
    def __init__(self, face_path: str, main_win = None, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(130, 56)
        
        self.main_win = main_win
        self.face_path = face_path
        self._drag_pos = QPointF()
        self._is_dragging = False
        self._drag_moved = False
        self._press_global = QPointF()
        
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(6)
        
        self.pod = QWidget()
        self.pod.setStyleSheet(f"""
            QWidget#JarvisPod {{
                background: rgba(0, 10, 18, 235);
                border: 1.5px solid {C.PRI};
                border-radius: 28px;
            }}
        """)
        self.pod.setObjectName("JarvisPod")
        
        pod_layout = QHBoxLayout(self.pod)
        pod_layout.setContentsMargins(6, 4, 8, 4)
        pod_layout.setSpacing(6)
        
        self.mini_hud = MiniHudCanvas(face_path)
        self.mini_hud.setToolTip("Click to toggle full JARVIS UI (Drag to move)")
        self.mini_hud.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mini_hud.mousePressEvent = self.mousePressEvent
        self.mini_hud.mouseMoveEvent = self.mouseMoveEvent
        self.mini_hud.mouseReleaseEvent = self.mouseReleaseEvent
        pod_layout.addWidget(self.mini_hud)
        
        # Use rasterized vector icons instead of platform-dependent emoji.
        # This keeps all three controls crisp and centered on every OS/DPI.
        from ui.icon_manager import TablerIcon

        self.mic_btn = QPushButton()
        self.mic_btn.setToolTip("Toggle Microphone Mute")
        self.mic_btn.setFixedSize(34, 34)
        self.mic_btn.setIconSize(QSize(18, 18))
        self.mic_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_btn.clicked.connect(self._toggle_mute)
        self._style_mic_btn()
        pod_layout.addWidget(self.mic_btn)
        
        self.text_btn = QPushButton()
        self.text_btn.setToolTip("Ask JARVIS a quick text question")
        self.text_btn.setFixedSize(34, 34)
        self.text_btn.setIcon(TablerIcon.get_icon("message_circle", 18, C.PRI))
        self.text_btn.setIconSize(QSize(18, 18))
        self.text_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.text_btn.setStyleSheet(f"""
            QPushButton {{
                background: #001f2e; color: {C.PRI};
                border: 1.5px solid {C.PRI_DIM}; border-radius: 17px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1.5px solid {C.PRI}; }}
        """)
        self.text_btn.clicked.connect(self._toggle_input_flyout)
        pod_layout.addWidget(self.text_btn)

        self.macro_btn = QPushButton()
        self.macro_btn.setToolTip("Toggle Macro Recorder")
        self.macro_btn.setFixedSize(34, 34)
        self.macro_btn.setIcon(TablerIcon.get_icon("player_record", 18, "#ff3355"))
        self.macro_btn.setIconSize(QSize(18, 18))
        self.macro_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.macro_btn.setStyleSheet(f"""
            QPushButton {{
                background: #1a0000; color: #ff3355;
                border: 1.5px solid #3a0010; border-radius: 17px;
            }}
            QPushButton:hover {{ background: #2a0005; border: 1.5px solid #ff3355; }}
        """)
        self.macro_btn.clicked.connect(self._toggle_macro_recorder)
        pod_layout.addWidget(self.macro_btn)

        self.main_layout.addWidget(self.pod)
        
        self.flyout = QWidget()
        self.flyout.setVisible(False)
        fly_lay = QHBoxLayout(self.flyout)
        fly_lay.setContentsMargins(2, 4, 2, 2)
        
        self.input_field = AnimatedGlowTextEdit("Ask JARVIS anything…")
        self.input_field.setFixedWidth(240)
        self.input_field.returnPressed.connect(self._send_command)
        fly_lay.addWidget(self.input_field)
        
        send_btn = QPushButton("▸")
        send_btn.setFixedSize(32, 32)
        send_btn.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 4px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        send_btn.clicked.connect(self._send_command)
        fly_lay.addWidget(send_btn)
        
        self.main_layout.addWidget(self.flyout)

        self._macro_recorder: FloatingMacroRecorderWidget | None = None
        self.timeline_win = None
        
        screen = QApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(
            screen.x() + screen.width() - self.width() - 24,
            screen.y() + screen.height() - self.height() - 24,
        )

    def _cycle_theme(self):
        themes = ["DORAEMON", "LOVELY_EMOJI", "CIRCULAR_FACE", "JARVIS", "CYBERPUNK", "WHITE_MODE"]
        curr_idx = themes.index(self.mini_hud.theme) if self.mini_hud.theme in themes else 0
        next_theme = themes[(curr_idx + 1) % len(themes)]
        self.mini_hud.theme = next_theme
        self.mini_hud.update()
        if self.main_win and hasattr(self.main_win, "hud"):
            self.main_win.hud.theme = next_theme
            self.main_win.hud.update()

    def _cycle_mood(self):
        moods = ["IDLE", "LAUGH", "SMILE", "SAD", "CRY", "ANGRY", "DANCING", "HOT", "SYMPATHY", "ASKING", "EMOTIONAL"]
        curr_idx = moods.index(self.mini_hud.mood) if self.mini_hud.mood in moods else 0
        next_mood = moods[(curr_idx + 1) % len(moods)]
        self.mini_hud.mood = next_mood
        self.mini_hud.update()
        if self.main_win and hasattr(self.main_win, "hud"):
            self.main_win.hud.mood = next_mood
            self.main_win.hud.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = True
            self._drag_moved = False
            self._press_global = event.globalPosition()
            self._drag_pos = event.globalPosition() - QPointF(self.pos())
            event.accept()

    def mouseMoveEvent(self, event):
        if self._is_dragging and event.buttons() & Qt.MouseButton.LeftButton:
            delta = event.globalPosition() - self._press_global
            self._drag_moved = self._drag_moved or abs(delta.x()) + abs(delta.y()) > 5
            self.move((event.globalPosition() - self._drag_pos).toPoint())
            event.accept()

    def mouseReleaseEvent(self, event):
        was_click = self._is_dragging and not self._drag_moved
        self._is_dragging = False
        if event.button() == Qt.MouseButton.LeftButton and was_click:
            self._toggle_main_win()
        event.accept()

    def _toggle_mute(self):
        if self.main_win:
            self.main_win._toggle_mute()
            self.set_muted(self.main_win._muted)

    def _style_mic_btn(self):
        from ui.icon_manager import TablerIcon

        if self.mini_hud.muted:
            self.mic_btn.setIcon(TablerIcon.get_icon("mic_off", 18, C.RED))
            self.mic_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #2b0008; color: {C.RED};
                    border: 1.5px solid {C.RED}; border-radius: 17px;
                }}
                QPushButton:hover {{ background: #400010; }}
            """)
        else:
            self.mic_btn.setIcon(TablerIcon.get_icon("microphone", 18, C.PRI))
            self.mic_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #001f2e; color: {C.PRI};
                    border: 1.5px solid {C.PRI_DIM}; border-radius: 17px;
                }}
                QPushButton:hover {{ background: {C.PRI_GHO}; border: 1.5px solid {C.PRI}; }}
            """)

    def set_muted(self, muted: bool):
        self.mini_hud.muted = muted
        self._style_mic_btn()
        self.mini_hud.update()

    def set_state(self, state: str):
        self.mini_hud.state = state
        self.mini_hud.speaking = (state == "SPEAKING")
        self.mini_hud.update()

    def _toggle_input_flyout(self):
        vis = not self.flyout.isVisible()
        self.flyout.setVisible(vis)
        self.adjustSize()
        if vis:
            self.input_field.setFocus()

    def _send_command(self):
        txt = self.input_field.toPlainText().strip()
        if not txt:
            return
        self.input_field.clear()
        self.flyout.setVisible(False)
        self.adjustSize()
        ChatHistoryManager.add_entry("You", txt)
        if self.main_win:
            self.main_win._log.append_log(f"You: {txt}")
            if self.main_win.on_text_command:
                threading.Thread(target=self.main_win.on_text_command, args=(txt,), daemon=True).start()

    def _toggle_main_win(self):
        if self.main_win:
            if self.main_win.isVisible():
                self.main_win.hide()
            else:
                self.main_win.show()
                self.main_win.raise_()
                self.main_win.activateWindow()

    def _toggle_macro_recorder(self):
        if self._macro_recorder:
            if self._macro_recorder.isVisible():
                self._macro_recorder.hide()
            else:
                self._macro_recorder.show()
                self._macro_recorder.raise_()

    def _show_timeline(self):
        if not self.timeline_win:
            self.timeline_win = ChatTimelineWindow()
        self.timeline_win.refresh_logs()
        self.timeline_win.show()
        self.timeline_win.raise_()
        self.timeline_win.activateWindow()


class HudCanvas(QWidget):
    def __init__(self, face_path: str, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.muted    = False
        self.speaking = False
        self.state    = "INITIALISING"
        self.theme    = "DORAEMON"
        self.mood     = "IDLE"

        self._tick       = 0
        self._scale      = 1.0
        self._tgt_scale  = 1.0
        self._halo       = 55.0
        self._tgt_halo   = 55.0
        self._last_t     = time.time()
        self._scan       = 0.0
        self._scan2      = 180.0
        self._rings      = [0.0, 120.0, 240.0]
        self._pulses: list[float] = [0.0, 50.0, 100.0]
        self._blink      = True
        self._blink_tick = 0
        self._particles: list[list[float]] = []
        self._face_px: QPixmap | None = None
        self._load_face(face_path)

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(16)

    def _load_face(self, path: str):
        try:
            from PIL import Image, ImageDraw
            import io
            img = Image.open(path).convert("RGBA")
            sz  = min(img.size)
            img = img.resize((sz, sz), Image.LANCZOS)
            mk  = Image.new("L", (sz, sz), 0)
            ImageDraw.Draw(mk).ellipse((2, 2, sz - 2, sz - 2), fill=255)
            img.putalpha(mk)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            px = QPixmap(); px.loadFromData(buf.getvalue())
            self._face_px = px
        except Exception:
            self._face_px = None

    def _step(self):
        self._tick += 1
        now = time.time()
        if now - self._last_t > (0.12 if self.speaking else 0.5):
            if self.speaking:
                self._tgt_scale = random.uniform(1.06, 1.14)
                self._tgt_halo  = random.uniform(145, 190)
            elif self.muted:
                self._tgt_scale = random.uniform(0.998, 1.002)
                self._tgt_halo  = random.uniform(15, 28)
            else:
                self._tgt_scale = random.uniform(1.001, 1.008)
                self._tgt_halo  = random.uniform(48, 68)
            self._last_t = now

        sp = 0.38 if self.speaking else 0.15
        self._scale += (self._tgt_scale - self._scale) * sp
        self._halo  += (self._tgt_halo  - self._halo)  * sp

        speeds = [1.3, -0.9, 2.0] if self.speaking else [0.55, -0.35, 0.9]
        for i, spd in enumerate(speeds):
            self._rings[i] = (self._rings[i] + spd) % 360

        self._scan  = (self._scan  + (3.0 if self.speaking else 1.3)) % 360
        self._scan2 = (self._scan2 + (-2.0 if self.speaking else -0.75)) % 360

        fw  = min(self.width(), self.height())
        lim = fw * 0.74
        spd = 4.2 if self.speaking else 2.0
        self._pulses = [r + spd for r in self._pulses if r + spd < lim]
        if len(self._pulses) < 3 and random.random() < (0.07 if self.speaking else 0.025):
            self._pulses.append(0.0)

        if self.speaking and random.random() < 0.28:
            cx, cy = self.width() / 2, self.height() / 2
            ang = random.uniform(0, 2 * math.pi)
            r_s = fw * 0.28
            self._particles.append([
                cx + math.cos(ang) * r_s, cy + math.sin(ang) * r_s,
                math.cos(ang) * random.uniform(0.9, 2.4),
                math.sin(ang) * random.uniform(0.9, 2.4) - 0.4, 1.0,
            ])
        self._particles = [
            [p[0]+p[2], p[1]+p[3], p[2]*0.97, p[3]*0.97, p[4]-0.028]
            for p in self._particles if p[4] > 0
        ]

        self._blink_tick += 1
        if self._blink_tick >= 38:
            self._blink = not self._blink
            self._blink_tick = 0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), qcol(C.BG))

        W, H = self.width(), self.height()
        cx, cy = W / 2, H / 2
        fw = min(W, H)

        # grid dots
        p.setPen(QPen(qcol(C.PRI_GHO), 1))
        for x in range(0, W, 48):
            for y in range(0, H, 48):
                p.drawPoint(x, y)

        r_face = fw * 0.31

        # halo glow
        for i in range(10):
            r   = r_face * (1.8 - i * 0.08)
            frc = 1.0 - i / 10
            a   = max(0, min(255, int(self._halo * 0.085 * frc)))
            col = qcol(C.MUTED_C if self.muted else C.PRI, a)
            p.setPen(QPen(col, 1.5)); p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        # pulse rings
        for pr in self._pulses:
            a   = max(0, int(230 * (1.0 - pr / (fw * 0.74))))
            col = qcol(C.MUTED_C if self.muted else C.PRI, a)
            p.setPen(QPen(col, 1.5)); p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - pr, cy - pr, pr * 2, pr * 2))

        # spinning arc rings
        for idx, (r_frac, w_r, arc_l, gap) in enumerate(
            [(0.48, 3, 115, 78), (0.40, 2, 78, 55), (0.32, 1, 56, 40)]
        ):
            ring_r = fw * r_frac
            base   = self._rings[idx]
            a_val  = max(0, min(255, int(self._halo * (1.0 - idx * 0.18))))
            col    = qcol(C.MUTED_C if self.muted else C.PRI, a_val)
            p.setPen(QPen(col, w_r)); p.setBrush(Qt.BrushStyle.NoBrush)
            angle = base
            rect  = QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
            while angle < base + 360:
                p.drawArc(rect, int(angle * 16), int(arc_l * 16))
                angle += arc_l + gap

        # scanners
        sr = fw * 0.50
        sa = min(255, int(self._halo * 1.5))
        ex = 75 if self.speaking else 44
        p.setPen(QPen(qcol(C.MUTED_C if self.muted else C.PRI, sa), 2.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        srect = QRectF(cx - sr, cy - sr, sr * 2, sr * 2)
        p.drawArc(srect, int(self._scan * 16), int(ex * 16))
        p.setPen(QPen(qcol(C.ACC, sa // 2), 1.5))
        p.drawArc(srect, int(self._scan2 * 16), int(ex * 16))

        # tick marks
        t_out, t_in = fw * 0.497, fw * 0.474
        p.setPen(QPen(qcol(C.PRI, 140), 1))
        for deg in range(0, 360, 10):
            rad = math.radians(deg)
            inn = t_in if deg % 30 == 0 else t_in + 6
            p.drawLine(
                QPointF(cx + t_out * math.cos(rad), cy - t_out * math.sin(rad)),
                QPointF(cx + inn  * math.cos(rad), cy - inn  * math.sin(rad)),
            )

        # crosshair
        ch_r, gap_h = fw * 0.51, fw * 0.16
        p.setPen(QPen(qcol(C.PRI, int(self._halo * 0.5)), 1))
        p.drawLine(QPointF(cx - ch_r, cy), QPointF(cx - gap_h, cy))
        p.drawLine(QPointF(cx + gap_h, cy), QPointF(cx + ch_r, cy))
        p.drawLine(QPointF(cx, cy - ch_r), QPointF(cx, cy - gap_h))
        p.drawLine(QPointF(cx, cy + gap_h), QPointF(cx, cy + ch_r))

        # corner brackets
        bl = 24
        bc = qcol(C.PRI, 210)
        hl, hr = cx - fw // 2, cx + fw // 2
        ht, hb = cy - fw // 2, cy + fw // 2
        p.setPen(QPen(bc, 2))
        for bx, by, dx, dy in [(hl,ht,1,1),(hr,ht,-1,1),(hl,hb,1,-1),(hr,hb,-1,-1)]:
            p.drawLine(QPointF(bx, by), QPointF(bx + dx * bl, by))
            p.drawLine(QPointF(bx, by), QPointF(bx, by + dy * bl))

        # Character themes are live-rendered so mood and speech animation are visible.
        theme = getattr(self, "theme", "DORAEMON")
        mood  = getattr(self, "mood", "IDLE")
        if self._face_px and theme == "CUSTOM":
            fsz    = int(fw * 0.62 * self._scale)
            scaled = self._face_px.scaled(
                fsz, fsz,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            p.drawPixmap(int(cx - fsz / 2), int(cy - fsz / 2), scaled)
        else:
            _draw_character_avatar(p, cx, cy, fw * 0.55 * self._scale, theme, mood, self.state, self.muted, self.speaking, self._tick)

        # particles
        for pt in self._particles:
            a = max(0, min(255, int(pt[4] * 255)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(qcol(C.PRI, a)))
            p.drawEllipse(QPointF(pt[0], pt[1]), 2.5, 2.5)

        # status text
        sy = cy + fw * 0.40
        if self.muted:
            txt, col = "⊘  MUTED",     qcol(C.MUTED_C)
        elif self.speaking:
            txt, col = "●  SPEAKING",  qcol(C.ACC)
        elif self.state == "THINKING":
            sym = "◈" if self._blink else "◇"
            txt, col = f"{sym}  THINKING",   qcol(C.ACC2)
        elif self.state == "PROCESSING":
            sym = "▷" if self._blink else "▶"
            txt, col = f"{sym}  PROCESSING", qcol(C.ACC2)
        elif self.state == "LISTENING":
            sym = "●" if self._blink else "○"
            txt, col = f"{sym}  LISTENING",  qcol(C.GREEN)
        else:
            sym = "●" if self._blink else "○"
            txt, col = f"{sym}  {self.state}", qcol(C.PRI)

        p.setPen(QPen(col, 1))
        p.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        p.drawText(QRectF(0, sy, W, 26), Qt.AlignmentFlag.AlignCenter, txt)

        # waveform
        wy = sy + 30
        N, bw = 36, 8
        wx0 = (W - N * bw) / 2
        for i in range(N):
            if self.muted:
                hgt, cl = 2, qcol(C.MUTED_C)
            elif self.speaking:
                hgt = random.randint(3, 20)
                cl  = qcol(C.PRI) if hgt > 12 else qcol(C.PRI_DIM)
            else:
                hgt = int(3 + 2 * math.sin(self._tick * 0.09 + i * 0.6))
                cl  = qcol(C.BORDER_B)
            p.fillRect(QRectF(wx0 + i * bw, wy + 20 - hgt, bw - 1, hgt), cl)

class MetricBar(QWidget):

    def __init__(self, label: str, color: str = C.PRI, parent=None):
        super().__init__(parent)
        self._label = label
        self._color = color
        self._value = 0.0       # 0–100
        self._text  = "--"
        self.setFixedHeight(38)
        self.setMinimumWidth(80)

    def set_value(self, pct: float, text: str):
        self._value = max(0.0, min(100.0, pct))
        self._text  = text
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()

        p.setBrush(QBrush(qcol(C.PANEL2)))
        p.setPen(QPen(qcol(C.BORDER_A), 1))
        p.drawRoundedRect(QRectF(1, 1, W - 2, H - 2), 4, 4)

        bar_h   = 4
        bar_y   = H - bar_h - 5
        bar_w   = W - 12
        bar_x   = 6
        fill_w  = int(bar_w * self._value / 100)

        p.setBrush(QBrush(qcol(C.BAR_BG)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 2, 2)

        if self._value > 85:
            bar_col = qcol(C.RED)
        elif self._value > 65:
            bar_col = qcol(C.ACC)
        else:
            bar_col = qcol(self._color)

        if fill_w > 0:
            p.setBrush(QBrush(bar_col))
            p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 2, 2)

        p.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(8, 5, 50, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(bar_col if self._text != "--" else qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(0, 4, W - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._text)

class LogWidget(QTextEdit):
    _sig = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Courier New", 9))
        self.setStyleSheet(f"""
            QTextEdit {{
                background: {C.PANEL};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
                padding: 6px;
                selection-background-color: {C.PRI_GHO};
            }}
            QScrollBar:vertical {{
                background: {C.BG};
                width: 8px;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {C.BORDER_B};
                border-radius: 4px;
                min-height: 20px;
            }}
        """)
        self._queue: list[str] = []
        self._typing  = False
        self._text    = ""
        self._pos     = 0
        self._tag     = "sys"
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._sig.connect(self._enqueue)

    def append_log(self, text: str):
        self._sig.emit(text)

    def _enqueue(self, text: str):
        self._queue.append(text)
        if not self._typing:
            self._next()

    def _next(self):
        if not self._queue:
            self._typing = False
            return
        self._typing = True
        self._text   = self._queue.pop(0)
        self._pos    = 0
        tl = self._text.lower()
        if   tl.startswith("you:"):
            self._tag = "you"
            ChatHistoryManager.add_entry("You", self._text[4:].strip())
        elif tl.startswith("jarvis:"):
            self._tag = "ai"
            ChatHistoryManager.add_entry("JARVIS", self._text[7:].strip())
        elif tl.startswith("file:"):   self._tag = "file"
        elif "err" in tl:              self._tag = "err"
        else:                          self._tag = "sys"
        self._tmr.start(6)

    def _step(self):
        if self._pos < len(self._text):
            ch  = self._text[self._pos]
            cur = self.textCursor()
            fmt = cur.charFormat()
            col = {
                "you":  qcol(C.WHITE),
                "ai":   qcol(C.PRI),
                "err":  qcol(C.RED),
                "file": qcol(C.GREEN),
                "sys":  qcol(C.ACC2),
            }.get(self._tag, qcol(C.TEXT))
            fmt.setForeground(QBrush(col))
            cur.movePosition(cur.MoveOperation.End)
            cur.insertText(ch, fmt)
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            self._pos += 1
        else:
            self._tmr.stop()
            cur = self.textCursor()
            cur.movePosition(cur.MoveOperation.End)
            cur.insertText("\n")
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            QTimer.singleShot(20, self._next)

_FILE_ICONS = {
    "image":   ("🖼", "#00d4ff"), "video":   ("🎬", "#ff6b00"),
    "audio":   ("🎵", "#cc44ff"), "pdf":     ("📄", "#ff4444"),
    "word":    ("📝", "#4488ff"), "excel":   ("📊", "#44bb44"),
    "code":    ("💻", "#ffcc00"), "archive": ("📦", "#ff8844"),
    "pptx":    ("📊", "#ff6622"), "text":    ("📃", "#aaaaaa"),
    "data":    ("🔧", "#88ddff"), "unknown": ("📎", "#888888"),
}
_EXT_TO_CAT = {
    **dict.fromkeys(["jpg","jpeg","png","gif","webp","bmp","tiff","svg","ico"], "image"),
    **dict.fromkeys(["mp4","avi","mov","mkv","wmv","flv","webm","m4v"],         "video"),
    **dict.fromkeys(["mp3","wav","ogg","m4a","aac","flac","wma","opus"],        "audio"),
    **dict.fromkeys(["pdf"],                                                     "pdf"),
    **dict.fromkeys(["doc","docx"],                                              "word"),
    **dict.fromkeys(["xls","xlsx","ods"],                                        "excel"),
    **dict.fromkeys(["ppt","pptx"],                                              "pptx"),
    **dict.fromkeys(["py","js","ts","jsx","tsx","html","css","java","c","cpp",
                     "cs","go","rs","rb","php","swift","kt","sh","sql","lua"],   "code"),
    **dict.fromkeys(["zip","rar","tar","gz","7z","bz2","xz"],                   "archive"),
    **dict.fromkeys(["txt","md","rst","log"],                                    "text"),
    **dict.fromkeys(["csv","tsv","json","xml"],                                  "data"),
}

def _file_category(path: Path) -> str:
    return _EXT_TO_CAT.get(path.suffix.lower().lstrip("."), "unknown")

def _fmt_size(size: int) -> str:
    if   size < 1024:    return f"{size} B"
    elif size < 1024**2: return f"{size/1024:.1f} KB"
    elif size < 1024**3: return f"{size/1024**2:.1f} MB"
    else:                return f"{size/1024**3:.1f} GB"


class FileDropZone(QWidget):
    file_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(100)
        self._current_file: str | None = None
        self._hovering  = False
        self._drag_over = False
        self._dash_offset = 0.0
        self._anim_tmr = QTimer(self)
        self._anim_tmr.timeout.connect(self._animate)
        self._anim_tmr.start(40)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._canvas = _DropCanvas(self)
        layout.addWidget(self._canvas)

    def _animate(self):
        self._dash_offset = (self._dash_offset + 0.8) % 20
        self._canvas.update()

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._drag_over = True; self._canvas.update()

    def dragLeaveEvent(self, e):
        self._drag_over = False; self._canvas.update()

    def dropEvent(self, e: QDropEvent):
        self._drag_over = False
        urls = e.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if Path(path).is_file():
                self._set_file(path)
        self._canvas.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._browse()

    def enterEvent(self, e):
        self._hovering = True; self._canvas.update()

    def leaveEvent(self, e):
        self._hovering = False; self._canvas.update()

    def current_file(self) -> str | None:
        return self._current_file

    def clear_file(self):
        self._current_file = None; self._canvas.update()

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select a file for JARVIS", str(Path.home()),
            "All Files (*.*);;"
            "Images (*.jpg *.jpeg *.png *.gif *.webp *.bmp *.svg);;"
            "Documents (*.pdf *.docx *.txt *.md *.pptx);;"
            "Data (*.csv *.xlsx *.json *.xml);;"
            "Code (*.py *.js *.ts *.html *.css *.java *.cpp *.go);;"
            "Audio (*.mp3 *.wav *.ogg *.m4a *.aac *.flac);;"
            "Video (*.mp4 *.avi *.mov *.mkv *.wmv *.webm);;"
            "Archives (*.zip *.rar *.tar *.gz *.7z)",
        )
        if path:
            self._set_file(path)

    def _set_file(self, path: str):
        self._current_file = path
        self._canvas.update()
        self.file_selected.emit(path)


class _DropCanvas(QWidget):
    def __init__(self, zone: FileDropZone):
        super().__init__(zone)
        self._z = zone

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        z    = self._z
        W, H = self.width(), self.height()
        pad  = 6
        rect = QRectF(pad, pad, W - pad * 2, H - pad * 2)

        bg_col = qcol("#001a24" if z._drag_over else ("#001218" if z._hovering else C.PANEL))
        p.setBrush(QBrush(bg_col)); p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, 6, 6)

        if z._current_file:   border_col = qcol(C.GREEN, 200)
        elif z._drag_over:    border_col = qcol(C.PRI, 230)
        elif z._hovering:     border_col = qcol(C.BORDER_B, 200)
        else:                 border_col = qcol(C.BORDER, 160)

        pen = QPen(border_col, 1.5, Qt.PenStyle.DashLine)
        pen.setDashOffset(z._dash_offset)
        p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, 6, 6)

        if z._current_file:   self._paint_file(p, W, H)
        elif z._drag_over:    self._paint_drag_over(p, W, H)
        else:                 self._paint_idle(p, W, H, z._hovering)

    def _paint_idle(self, p, W, H, hover):
        cx, cy = W / 2, H / 2
        col = qcol(C.PRI_DIM if not hover else C.PRI)
        p.setPen(QPen(col, 2)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(cx, cy - 14), QPointF(cx, cy + 4))
        p.drawLine(QPointF(cx - 8, cy - 6), QPointF(cx, cy - 14))
        p.drawLine(QPointF(cx + 8, cy - 6), QPointF(cx, cy - 14))
        p.drawLine(QPointF(cx - 14, cy + 4), QPointF(cx + 14, cy + 4))
        p.setFont(QFont("Courier New", 8))
        p.setPen(QPen(qcol(C.PRI_DIM if not hover else C.TEXT), 1))
        p.drawText(QRectF(0, cy + 8, W, 16), Qt.AlignmentFlag.AlignCenter,
                   "Drop file here  or  Click to Browse")
        p.setFont(QFont("Courier New", 7))
        p.setPen(QPen(qcol("#1a4a5a"), 1))
        p.drawText(QRectF(0, cy + 24, W, 14), Qt.AlignmentFlag.AlignCenter,
                   "Images · Video · Audio · PDF · Docs · Code · Data")

    def _paint_drag_over(self, p, W, H):
        cx, cy = W / 2, H / 2
        p.setFont(QFont("Courier New", 20))
        p.setPen(QPen(qcol(C.PRI), 1))
        p.drawText(QRectF(0, cy - 24, W, 32), Qt.AlignmentFlag.AlignCenter, "⬇")
        p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.PRI), 1))
        p.drawText(QRectF(0, cy + 12, W, 16), Qt.AlignmentFlag.AlignCenter, "Release to load")

    def _paint_file(self, p, W, H):
        path = Path(self._z._current_file)
        cat  = _file_category(path)
        icon, icon_col = _FILE_ICONS.get(cat, _FILE_ICONS["unknown"])
        size_str = _fmt_size(path.stat().st_size)
        ext_str  = path.suffix.upper().lstrip(".") or "FILE"

        block_x, block_w = 10, 60
        p.setFont(QFont("Segoe UI Emoji", 22) if _OS == "Windows" else QFont("Arial", 22))
        p.setPen(QPen(qcol(icon_col), 1))
        p.drawText(QRectF(block_x, 0, block_w, H), Qt.AlignmentFlag.AlignCenter, icon)

        tx = block_x + block_w + 6
        tw = W - tx - 38

        p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.WHITE), 1))
        name = path.name if len(path.name) <= 34 else path.name[:31] + "..."
        p.drawText(QRectF(tx, H * 0.18, tw, 16),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)

        p.setFont(QFont("Courier New", 7))
        p.setPen(QPen(qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(tx, H * 0.18 + 18, tw, 14),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   f"{ext_str}  ·  {size_str}")

        p.setFont(QFont("Courier New", 6))
        p.setPen(QPen(qcol("#1e5c6a"), 1))
        par = str(path.parent)
        if len(par) > 42: par = "…" + par[-41:]
        p.drawText(QRectF(tx, H * 0.18 + 34, tw, 12),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, par)

        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.RED, 180), 1))
        p.drawText(QRectF(W - 34, 0, 28, H), Qt.AlignmentFlag.AlignCenter, "✕")

    def mousePressEvent(self, e):
        z = self._z
        if z._current_file and e.pos().x() > self.width() - 34:
            z.clear_file()
        else:
            z.mousePressEvent(e)


# ──────────────────────────────────────────────────────────────────────────────
# MACRO CLICK RECORDER  — captures clicks, text input, scroll, drag & drop
# with 3-second countdown, live recording toolbar, pause, and safe replay
# ──────────────────────────────────────────────────────────────────────────────

class MacroStep:
    """Holds a single recorded action step."""
    def __init__(self, kind: str, **kw):
        self.kind = kind  # 'click','dblclick','rclick','type','scroll','drag','key'
        self.data = kw   # varies by kind
        self.delay = 0.0 # seconds after previous step

    def to_dict(self) -> dict:
        return {"kind": self.kind, "data": self.data, "delay": self.delay}

    @staticmethod
    def from_dict(d: dict) -> "MacroStep":
        s = MacroStep(d["kind"], **d["data"])
        s.delay = d.get("delay", 0.0)
        return s


class MacroCountdownOverlay(QWidget):
    """Full-screen semi-transparent countdown shown before recording starts.
    Click-through so it does not block the target screen."""
    finished = pyqtSignal()

    def __init__(self, seconds: int = 3, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Make click-through on Windows via win32 layered + transparent flags
        if _OS == "Windows":
            try:
                import ctypes
                hwnd = int(self.winId())
                GWL_EXSTYLE = -20
                WS_EX_LAYERED = 0x80000
                WS_EX_TRANSPARENT = 0x20
                style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT)
            except Exception:
                pass
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)
        self._count = seconds
        self._pulse = 0
        self._tmr = QTimer(self)
        self._tmr.setInterval(1000)
        self._tmr.timeout.connect(self._tick)
        self._pulse_tmr = QTimer(self)
        self._pulse_tmr.setInterval(40)
        self._pulse_tmr.timeout.connect(self._do_pulse)
        self._alpha = 0
        self._fade_in_tmr = QTimer(self)
        self._fade_in_tmr.setInterval(20)
        self._fade_in_tmr.timeout.connect(self._fade_in)
        self._fade_in_tmr.start()

    def start(self):
        self.show()
        self.raise_()

    def _fade_in(self):
        self._alpha = min(180, self._alpha + 18)
        self.update()
        if self._alpha >= 180:
            self._fade_in_tmr.stop()
            self._tmr.start()
            self._pulse_tmr.start()

    def _tick(self):
        self._count -= 1
        self._pulse = 0
        self.update()
        if self._count <= 0:
            self._tmr.stop()
            self._pulse_tmr.stop()
            self.hide()
            self.finished.emit()

    def _do_pulse(self):
        self._pulse = min(1.0, self._pulse + 0.06)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, self._alpha))
        sz = 160 + int(self._pulse * 30)
        cx = self.width() // 2
        cy = self.height() // 2
        ring_alpha = int(255 * (1.0 - self._pulse * 0.5))
        p.setPen(QPen(QColor(0, 212, 255, ring_alpha), 4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(cx - sz//2, cy - sz//2, sz, sz)
        if self._count > 0:
            p.setFont(QFont("Courier New", 72, QFont.Weight.Bold))
            p.setPen(QColor("#00d4ff"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self._count))
        p.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
        p.setPen(QColor("#8ffcff"))
        label_rect = QRect(0, cy + 90, self.width(), 30)
        p.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, "RECORDING STARTS IN…")
        p.end()


class MacroRecordingBar(QWidget):
    """Tiny always-on-top recording toolbar: ● REC icon, live timer, pause, stop."""
    pause_toggled = pyqtSignal(bool)
    stop_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(190, 30)
        scr = QApplication.primaryScreen().geometry()
        self.move(scr.center().x() - 95, scr.top() + 8)
        self._paused = False
        self._elapsed = 0
        self._blink = True

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 3, 6, 3)
        layout.setSpacing(5)

        self._dot = QLabel("●")
        self._dot.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self._dot.setStyleSheet("color: #ff3355; background: transparent;")
        self._dot.setFixedWidth(14)
        layout.addWidget(self._dot)

        self._time_lbl = QLabel("00:00")
        self._time_lbl.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self._time_lbl.setStyleSheet("color: #8ffcff; background: transparent;")
        self._time_lbl.setFixedWidth(40)
        layout.addWidget(self._time_lbl)

        self._step_lbl = QLabel("0 steps")
        self._step_lbl.setFont(QFont("Courier New", 7))
        self._step_lbl.setStyleSheet("color: #5ab8cc; background: transparent;")
        layout.addWidget(self._step_lbl, stretch=1)

        self._pause_btn = QPushButton("⏸")
        self._pause_btn.setFixedSize(24, 24)
        self._pause_btn.setFont(QFont("Segoe UI Emoji", 9, QFont.Weight.Bold))
        self._pause_btn.setToolTip("Pause / Resume")
        self._pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pause_btn.setStyleSheet("""
            QPushButton { background: #003a52; color: #00d4ff; border: 1px solid #0088cc; border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background: #005577; color: #ffffff; border: 1px solid #00d4ff; }
        """)
        self._pause_btn.clicked.connect(self._toggle_pause)
        layout.addWidget(self._pause_btn)

        self._stop_btn = QPushButton("⏹")
        self._stop_btn.setFixedSize(24, 24)
        self._stop_btn.setFont(QFont("Segoe UI Emoji", 9, QFont.Weight.Bold))
        self._stop_btn.setToolTip("Stop Recording")
        self._stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._stop_btn.setStyleSheet("""
            QPushButton { background: #88001b; color: #ffffff; border: 1px solid #ff3355; border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background: #cc002b; border: 1px solid #ffffff; }
        """)
        self._stop_btn.clicked.connect(self.stop_requested.emit)
        layout.addWidget(self._stop_btn)

        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._tick_clock)
        self._blink_tmr = QTimer(self)
        self._blink_tmr.setInterval(500)
        self._blink_tmr.timeout.connect(self._do_blink)
        self._clock.start()
        self._blink_tmr.start()

    def set_step_count(self, n: int):
        self._step_lbl.setText(f"{n} step{'s' if n != 1 else ''}")

    def reset(self):
        self._elapsed = 0
        self._paused = False
        self._time_lbl.setText("00:00")
        self._step_lbl.setText("0 steps")
        self._pause_btn.setText("⏸")

    def _toggle_pause(self):
        self._paused = not self._paused
        self._pause_btn.setText("▶" if self._paused else "⏸")
        self.pause_toggled.emit(self._paused)

    def _tick_clock(self):
        if not self._paused:
            self._elapsed += 1
            m, s = divmod(self._elapsed, 60)
            self._time_lbl.setText(f"{m:02d}:{s:02d}")

    def _do_blink(self):
        self._blink = not self._blink
        self._dot.setStyleSheet(
            f"color: {'#ff3355' if (not self._paused and self._blink) else '#330011'}; background: transparent;"
        )

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0, 0, self.width(), self.height())
        p.setBrush(QBrush(QColor(0, 6, 12, 220)))
        p.setPen(QPen(QColor("#ff3355"), 1.2))
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        p.end()


class MacroRecorderEngine(QObject):
    """Records mouse/keyboard events using pynput in a background thread.
    Uses a polling QTimer on the main thread to safely drain events from the
    background pynput threads into Qt signals (avoids cross-thread signal issues)."""
    step_recorded = pyqtSignal(int)
    recording_done = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._steps: list[MacroStep] = []
        self._pending: list[MacroStep] = []  # thread-safe buffer
        self._lock = threading.Lock()
        self._paused = False
        self._running = False
        self._excluded_rects: list[QRect] = []
        self._last_time: float = 0.0
        self._mouse_listener = None
        self._kbd_listener = None
        self._mouse_down_pos: tuple[int, int] | None = None
        self._mouse_down_time: float = 0.0
        self._text_buf = ""
        # Drain timer runs on main thread — safely emits signals
        self._drain_tmr = QTimer(self)
        self._drain_tmr.setInterval(100)
        self._drain_tmr.timeout.connect(self._drain_pending)
        # Text flush timer
        self._text_flush_tmr = QTimer(self)
        self._text_flush_tmr.setInterval(800)
        self._text_flush_tmr.setSingleShot(True)
        self._text_flush_tmr.timeout.connect(self._flush_text_main)

    def set_excluded_rects(self, rects: list[QRect]):
        self._excluded_rects = rects

    def start(self):
        try:
            from pynput import mouse as pm, keyboard as pk
        except ImportError:
            return
        self._steps = []
        self._pending = []
        self._running = True
        self._paused = False
        self._last_time = time.time()
        self._text_buf = ""

        self._mouse_listener = pm.Listener(
            on_click=self._on_click,
            on_scroll=self._on_scroll,
        )
        self._kbd_listener = pk.Listener(
            on_press=self._on_key_press,
        )
        self._mouse_listener.start()
        self._kbd_listener.start()
        self._drain_tmr.start()

    def pause(self, paused: bool):
        self._paused = paused

    def stop(self):
        self._running = False
        self._drain_tmr.stop()
        self._text_flush_tmr.stop()
        if self._mouse_listener:
            try: self._mouse_listener.stop()
            except Exception: pass
        if self._kbd_listener:
            try: self._kbd_listener.stop()
            except Exception: pass
        # Final drain
        self._flush_text_main()
        self._drain_pending()
        steps = list(self._steps)
        self.recording_done.emit(steps)

    def _is_excluded(self, x: int, y: int) -> bool:
        pt = QPoint(int(x), int(y))
        return any(r.contains(pt) for r in self._excluded_rects)

    def _delay(self) -> float:
        now = time.time()
        d = now - self._last_time
        self._last_time = now
        return round(d, 3)

    def _enqueue(self, step: MacroStep):
        """Thread-safe: push into pending buffer (called from pynput threads)."""
        with self._lock:
            self._pending.append(step)

    def _drain_pending(self):
        """Main-thread: move pending steps into final list & emit signals."""
        with self._lock:
            batch = list(self._pending)
            self._pending.clear()
        for s in batch:
            self._steps.append(s)
        if batch:
            self.step_recorded.emit(len(self._steps))

    def _flush_text_main(self):
        """Main-thread: flush accumulated text buffer into a step."""
        if self._text_buf:
            s = MacroStep("type", text=self._text_buf)
            s.delay = self._delay()
            self._steps.append(s)
            self._text_buf = ""
            self.step_recorded.emit(len(self._steps))

    # ── pynput callbacks (background threads) ─────────────────────────────
    def _on_click(self, x, y, button, pressed):
        if not self._running or self._paused:
            return
        if self._is_excluded(x, y):
            return
        from pynput.mouse import Button
        if pressed:
            self._mouse_down_pos = (x, y)
            self._mouse_down_time = time.time()
        else:
            if self._mouse_down_pos:
                dx = abs(x - self._mouse_down_pos[0])
                dy = abs(y - self._mouse_down_pos[1])
                if dx > 5 or dy > 5:
                    s = MacroStep("drag",
                                  from_x=self._mouse_down_pos[0],
                                  from_y=self._mouse_down_pos[1],
                                  to_x=x, to_y=y,
                                  duration=round(time.time() - self._mouse_down_time, 2))
                    s.delay = self._delay()
                    self._enqueue(s)
                    self._mouse_down_pos = None
                    return
            self._mouse_down_pos = None
            kind = "click"
            if button == Button.right:
                kind = "rclick"
            elif button == Button.middle:
                kind = "mclick"
            s = MacroStep(kind, x=x, y=y)
            s.delay = self._delay()
            self._enqueue(s)

    def _on_scroll(self, x, y, dx, dy):
        if not self._running or self._paused:
            return
        if self._is_excluded(x, y):
            return
        s = MacroStep("scroll", x=x, y=y, dx=dx, dy=dy)
        s.delay = self._delay()
        self._enqueue(s)

    def _on_key_press(self, key):
        if not self._running:
            return
        from pynput.keyboard import Key
        # Check global shortcuts (Esc/F10 = Stop, F8/F9 = Toggle Pause) - Filtered from recorded steps
        if key in (Key.esc, Key.f10):
            self.stop()
            return
        elif key in (Key.f8, Key.f9):
            self.pause(not self._paused)
            return

        if self._paused:
            return

        try:
            ch = key.char
            if ch:
                self._text_buf += ch
                return
        except AttributeError:
            pass

        key_name = str(key).replace("Key.", "")
        s = MacroStep("key", key=key_name, action="press")
        s.delay = self._delay()
        self._enqueue(s)
        self._enqueue(s)


class MacroPlayerEngine(QObject):
    """Replays a list of MacroSteps using pyautogui in a background thread.
    Each step waits for the previous one to fully complete before executing."""
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()

    def play(self, steps: list[MacroStep], speed: float = 1.0):
        self._cancel.clear()
        self._thread = threading.Thread(target=self._run, args=(steps, speed), daemon=True)
        self._thread.start()

    def cancel(self):
        self._cancel.set()

    def _run(self, steps: list[MacroStep], speed: float):
        try:
            import pyautogui
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.05  # global pause between pyautogui calls
        except ImportError:
            self.finished.emit(False, "pyautogui not installed")
            return

        total = len(steps)
        for i, step in enumerate(steps):
            if self._cancel.is_set():
                self.finished.emit(False, "Cancelled")
                return
            self.progress.emit(i + 1, total)

            # 1) Honor recorded delay (minimum 0.1s between steps)
            delay = max(0.1, step.delay / speed)
            time.sleep(min(delay, 10.0))

            # 2) Execute the step
            try:
                settle = self._execute_step(step, pyautogui)
            except Exception as e:
                self.finished.emit(False, f"Step {i+1}: {e}")
                return

            # 3) Wait for the action to settle in the target app
            if settle > 0:
                time.sleep(settle)

        self.finished.emit(True, f"Played {total} steps")

    def _execute_step(self, step: MacroStep, ag) -> float:
        """Execute one step. Returns a settle-time (seconds) to wait after it."""
        d = step.data
        if step.kind == "click":
            ag.click(d["x"], d["y"])
            return 0.35  # wait for click to register & UI to respond

        elif step.kind == "dblclick":
            ag.doubleClick(d["x"], d["y"])
            return 0.4

        elif step.kind == "rclick":
            ag.rightClick(d["x"], d["y"])
            return 0.35

        elif step.kind == "mclick":
            ag.middleClick(d["x"], d["y"])
            return 0.3

        elif step.kind == "type":
            text = d["text"]
            try:
                import pyperclip
                pyperclip.copy(text)
                time.sleep(0.05)
                ag.hotkey("ctrl", "v")
                # Wait proportional to text length for paste to fully render
                return max(0.4, len(text) * 0.01)
            except ImportError:
                # Fallback: type character by character
                for ch in text:
                    ag.press(ch) if len(ch) == 1 and ch.isalnum() else None
                    time.sleep(0.05)
                return 0.3

        elif step.kind == "scroll":
            ag.scroll(d["dy"] * 3, x=d["x"], y=d["y"])
            return 0.25  # wait for scroll animation

        elif step.kind == "drag":
            dur = d.get("duration", 0.5)
            ag.moveTo(d["from_x"], d["from_y"], duration=0.1)
            time.sleep(0.1)
            ag.mouseDown()
            time.sleep(0.05)
            ag.moveTo(d["to_x"], d["to_y"], duration=max(0.2, dur))
            time.sleep(0.05)
            ag.mouseUp()
            return 0.3  # wait for drop to register

        elif step.kind == "key":
            key_map = {
                "enter": "enter", "tab": "tab", "backspace": "backspace",
                "delete": "delete", "escape": "esc",
                "up": "up", "down": "down", "left": "left", "right": "right",
                "space": "space", "shift": "shift", "ctrl": "ctrl", "alt": "alt",
                "home": "home", "end": "end", "page_up": "pageup", "page_down": "pagedown",
                "shift_l": "shiftleft", "shift_r": "shiftright",
                "ctrl_l": "ctrlleft", "ctrl_r": "ctrlright",
                "alt_l": "altleft", "alt_r": "altright",
                "caps_lock": "capslock",
            }
            k = key_map.get(d["key"].lower(), d["key"].lower())
            try:
                ag.press(k)
            except Exception:
                pass
            # Enter/Tab need extra time for form navigation
            if k in ("enter", "tab"):
                return 0.4
            return 0.15

        return 0.1  # default settle


class FloatingMacroRecorderWidget(QWidget):
    """Floating always-on-top draggable macro recorder panel.
    Contains name input, REC button, live status, saved macro list with play/delete."""

    MACRO_FILE = CONFIG_DIR / "macros.json"

    def __init__(self, floating_jarvis=None, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(260)
        self._floating_jarvis = floating_jarvis
        self._macros: dict[str, list[dict]] = {}
        self._engine = MacroRecorderEngine(parent=self)
        self._player = MacroPlayerEngine(parent=self)
        self._countdown: MacroCountdownOverlay | None = None
        self._bar: MacroRecordingBar | None = None
        self._recording = False
        self._drag_pos = QPointF()
        self._is_dragging = False
        self._load_macros()
        self._build_ui()
        self._engine.step_recorded.connect(self._on_step_recorded)
        self._engine.recording_done.connect(self._on_recording_done)
        self._player.progress.connect(self._on_play_progress)
        self._player.finished.connect(self._on_play_done)
        # Position: above floating JARVIS pod, left side
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.width() - 280, scr.height() - 380)

    # ── persistence ───────────────────────────────────────────────────────
    def _load_macros(self):
        try:
            if self.MACRO_FILE.exists():
                raw = json.loads(self.MACRO_FILE.read_text(encoding="utf-8"))
                stored = raw.get("macros", {})
                for name, val in stored.items():
                    steps = val.get("steps", []) if isinstance(val, dict) else []
                    self._macros[name] = steps
        except Exception:
            self._macros = {}

    def _save_macros(self):
        try:
            raw = {"version": 4, "macros": {}}
            for name, steps in self._macros.items():
                raw["macros"][name] = {
                    "name": name,
                    "steps": steps,
                    "updated": datetime.datetime.now().isoformat(),
                }
            self.MACRO_FILE.write_text(json.dumps(raw, indent=2), encoding="utf-8")
        except Exception:
            pass

    # ── UI ────────────────────────────────────────────────────────────────
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._card = QWidget()
        self._card.setObjectName("MacroRecCard")
        self._card.setStyleSheet("""
            QWidget#MacroRecCard {
                background: #00080e;
                border: 1.5px solid #0088cc;
                border-radius: 12px;
            }
        """)

        lay = QVBoxLayout(self._card)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)

        # Title bar with close button
        title_row = QHBoxLayout()
        title_row.setSpacing(4)
        title_icon = QLabel("⏺")
        title_icon.setFont(QFont("Segoe UI Emoji", 10, QFont.Weight.Bold))
        title_icon.setStyleSheet("color: #ff3355; background: transparent;")
        title_row.addWidget(title_icon)
        title = QLabel("MICRO CLICK RECORDER")
        title.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        title.setStyleSheet("color: #00d4ff; background: transparent;")
        title_row.addWidget(title, stretch=1)
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton { background: #1a0005; color: #ff3b5c; border: 1px solid #ff3b5c; border-radius: 10px; font-weight: bold; }
            QPushButton:hover { background: #ff3b5c; color: #ffffff; }
        """)
        close_btn.clicked.connect(self.hide)
        title_row.addWidget(close_btn)
        lay.addLayout(title_row)

        # Macro name input + REC button
        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("Macro name…")
        self._name_edit.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._name_edit.setFixedHeight(26)
        self._name_edit.setStyleSheet("""
            QLineEdit {
                background: #0a0a0a; color: #ffffff;
                border: 1px solid #0088cc; border-radius: 4px; padding: 0 6px;
                selection-background-color: #0088cc; selection-color: #ffffff;
            }
            QLineEdit:focus { border: 1.5px solid #00d4ff; }
        """)
        name_row.addWidget(self._name_edit, stretch=1)

        self._rec_btn = QPushButton("⏺ REC")
        self._rec_btn.setFixedSize(65, 26)
        self._rec_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._rec_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._rec_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ff3355, stop:1 #cc002b);
                color: #ffffff;
                border: 1px solid #ff6680;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ff5270, stop:1 #e60030);
                border: 1.5px solid #ffffff;
            }
            QPushButton:pressed {
                background: #990020;
            }
        """)
        self._rec_btn.clicked.connect(self._start_recording_flow)
        name_row.addWidget(self._rec_btn)
        lay.addLayout(name_row)

        # Status label
        self._status = QLabel("Ready")
        self._status.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._status.setStyleSheet("color: #8ffcff; background: transparent;")
        lay.addWidget(self._status)

        # Saved macro list with Pitch Black (#000000) background
        self._list_widget = QWidget()
        self._list_widget.setObjectName("MacroListWidget")
        self._list_widget.setStyleSheet("QWidget#MacroListWidget { background: #000000; }")
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setContentsMargins(2, 2, 2, 2)
        self._list_layout.setSpacing(3)

        scroll = QScrollArea()
        scroll.setWidget(self._list_widget)
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(120)
        scroll.viewport().setStyleSheet("background: #000000;")
        scroll.setStyleSheet("""
            QScrollArea { background: #000000; border: 1.5px solid #0088cc; border-radius: 6px; }
            QScrollBar:vertical { width: 6px; background: #000000; margin: 0px; }
            QScrollBar::handle:vertical { background: #0088cc; min-height: 15px; border-radius: 3px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)
        lay.addWidget(scroll)

        outer.addWidget(self._card)
        self._refresh_list()

    def _refresh_list(self):
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._macros:
            empty = QLabel("  No macros saved yet")
            empty.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
            empty.setStyleSheet("color: #94a3b8; background: #000000; padding: 8px;")
            self._list_layout.addWidget(empty)
            return

        for name, steps in self._macros.items():
            row = QHBoxLayout()
            row.setSpacing(4)
            row.setContentsMargins(6, 3, 6, 3)

            lbl = QLabel(f"{name}  ({len(steps)})")
            lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
            lbl.setStyleSheet("color: #ffffff; background: transparent;")
            row.addWidget(lbl, stretch=1)

            play_btn = QPushButton("▶")
            play_btn.setFixedSize(22, 22)
            play_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            play_btn.setToolTip("Play Macro")
            play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            play_btn.setStyleSheet("""
                QPushButton {
                    background: #00a865;
                    color: #ffffff;
                    border: 1px solid #00ff9d;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background: #00d480;
                    border: 1px solid #ffffff;
                }
            """)
            play_btn.clicked.connect(lambda _, n=name: self._play_macro(n))
            row.addWidget(play_btn)

            edit_btn = QPushButton("✏")
            edit_btn.setFixedSize(22, 22)
            edit_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            edit_btn.setToolTip("Edit Macro Steps")
            edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            edit_btn.setStyleSheet("""
                QPushButton {
                    background: #007a99;
                    color: #ffffff;
                    border: 1px solid #00d4ff;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background: #0099bf;
                    border: 1px solid #ffffff;
                }
            """)
            edit_btn.clicked.connect(lambda _, n=name: self._edit_macro(n))
            row.addWidget(edit_btn)

            del_btn = QPushButton("✕")
            del_btn.setFixedSize(22, 22)
            del_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            del_btn.setToolTip("Delete Macro")
            del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            del_btn.setStyleSheet("""
                QPushButton {
                    background: #cc1f3d;
                    color: #ffffff;
                    border: 1px solid #ff3b5c;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background: #e62e4d;
                    border: 1px solid #ffffff;
                }
            """)
            del_btn.clicked.connect(lambda _, n=name: self._delete_macro(n))
            row.addWidget(del_btn)

            container = QWidget()
            container.setStyleSheet("""
                QWidget {
                    background: #0d131a;
                    border: 1px solid #1e2d3d;
                    border-radius: 4px;
                }
                QWidget:hover {
                    background: #131d28;
                    border-color: #0088cc;
                }
            """)
            container.setLayout(row)
            self._list_layout.addWidget(container)

    # ── dragging ──────────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = True
            self._drag_pos = event.globalPosition() - QPointF(self.pos())
            event.accept()

    def mouseMoveEvent(self, event):
        if self._is_dragging and event.buttons() & Qt.MouseButton.LeftButton:
            self.move((event.globalPosition() - self._drag_pos).toPoint())
            event.accept()

    def mouseReleaseEvent(self, event):
        self._is_dragging = False

    # ── recording flow ────────────────────────────────────────────────────
    def _get_excluded_rects(self) -> list[QRect]:
        """Collect screen rects that should NOT be recorded as valid input."""
        rects = []
        # This floating macro panel itself
        if self.isVisible():
            rects.append(self.geometry())
        # The recording bar
        if self._bar and self._bar.isVisible():
            rects.append(self._bar.geometry())
        # The floating JARVIS pod
        if self._floating_jarvis and self._floating_jarvis.isVisible():
            rects.append(self._floating_jarvis.geometry())
        return rects

    def _start_recording_flow(self):
        if self._recording:
            self._stop_recording()
            return
        name = self._name_edit.text().strip() or f"Macro_{len(self._macros)+1}"
        self._pending_name = name
        self._status.setText("Starting in 3 s…")
        self._rec_btn.setText("⏹ STOP")
        self._rec_btn.setStyleSheet("""
            QPushButton {
                background: #2a0000; color: #ff3355;
                border: 1px solid #ff3355; border-radius: 4px;
            }
            QPushButton:hover { background: #400005; }
        """)
        self._countdown = MacroCountdownOverlay(3)
        self._countdown.finished.connect(self._begin_recording)
        self._countdown.start()

    def _begin_recording(self):
        self.hide() # Auto-hide floating macro recorder window during active recording
        if self._floating_jarvis:
            try:
                self._floating_jarvis.hide() # Hide floating JARVIS pod during recording
            except Exception:
                pass
        self._bar = MacroRecordingBar()
        self._bar.pause_toggled.connect(self._engine.pause)
        self._bar.stop_requested.connect(self._stop_recording)
        self._bar.show()
        self._bar.raise_()
        # Dynamically refresh excluded rects every 500ms (handles window moves)
        self._excl_tmr = QTimer(self)
        self._excl_tmr.setInterval(500)
        self._excl_tmr.timeout.connect(lambda: self._engine.set_excluded_rects(self._get_excluded_rects()))
        self._excl_tmr.start()
        self._engine.set_excluded_rects(self._get_excluded_rects())
        self._recording = True
        self._status.setText("⏺ Recording… (F9 Pause, F10 Stop)")
        self._engine.start()

    def _on_step_recorded(self, count: int):
        if self._bar:
            self._bar.set_step_count(count)
        self._status.setText(f"⏺ Recording… ({count} steps)")

    def _stop_recording(self):
        if not self._recording:
            return
        self._recording = False
        if hasattr(self, "_excl_tmr"):
            self._excl_tmr.stop()
        self._engine.stop()
        if self._bar:
            self._bar.hide()
            self._bar.deleteLater()
            self._bar = None
        self.show() # Re-show floating recorder window when recording stops
        if self._floating_jarvis:
            try:
                self._floating_jarvis.show()
            except Exception:
                pass
        self._rec_btn.setText("⏺ REC")
        self._rec_btn.setStyleSheet("""
            QPushButton {
                background: #1a0000; color: #ff3355;
                border: 1px solid #3a0010; border-radius: 4px;
            }
            QPushButton:hover { background: #2a0000; border: 1px solid #ff3355; }
        """)
        self._status.setText("Processing…")

    def _on_recording_done(self, steps: list):
        name = getattr(self, "_pending_name", "Unnamed")
        self._macros[name] = [s.to_dict() for s in steps]
        self._save_macros()
        self._refresh_list()
        self._name_edit.clear()
        self._status.setText(f"✓ Saved '{name}' ({len(steps)} steps)")

    # ── playback ──────────────────────────────────────────────────────────
    def _play_macro(self, name: str):
        step_dicts = self._macros.get(name, [])
        if not step_dicts:
            self._status.setText("No steps to play")
            return
        steps = [MacroStep.from_dict(d) for d in step_dicts]
        self._status.setText(f"▶ Playing '{name}'…")
        self.hide()  # Hide recorder so it doesn't interfere
        self._player.play(steps, speed=1.0)

    def _on_play_progress(self, cur: int, total: int):
        pass  # Widget is hidden during playback

    def _on_play_done(self, ok: bool, msg: str):
        self.show()
        self._status.setText(f"✓ {msg}" if ok else f"✗ {msg}")

    # ── edit ──────────────────────────────────────────────────────────────
    def _edit_macro(self, name: str):
        steps = self._macros.get(name, [])
        from ui.macro_editor import MacroStepEditorDialog
        dlg = MacroStepEditorDialog(name, steps, parent=self)
        dlg.steps_updated.connect(lambda new_steps: self._on_steps_edited(name, new_steps))
        dlg.exec()

    def _on_steps_edited(self, name: str, new_steps: list):
        self._macros[name] = new_steps
        self._save_macros()
        self._refresh_list()
        self._status.setText(f"✓ Updated '{name}' ({len(new_steps)} steps)")

    # ── delete ────────────────────────────────────────────────────────────
    def _delete_macro(self, name: str):
        self._macros.pop(name, None)
        self._save_macros()
        self._refresh_list()
        self._status.setText(f"Deleted '{name}'")


class SetupOverlay(QWidget):
    done = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            SetupOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{
                background: #000a10; width: 6px; border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {C.PRI_DIM}; border-radius: 3px;
            }}
        """)

        detected = {"darwin": "mac", "windows": "windows"}.get(
            _OS.lower(), "linux"
        )
        self._sel_os = detected

        # Load existing config if available
        self._cfg = {}
        if API_FILE.exists():
            try:
                self._cfg = json.loads(API_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(24, 18, 24, 18)
        main_lay.setSpacing(6)

        def _lbl(txt, font_size=9, bold=False, color=C.PRI,
                 align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt)
            w.setAlignment(align)
            w.setFont(QFont("Courier New", font_size,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            return w

        main_lay.addWidget(_lbl("◈  INITIALISATION & AI CONFIGURATION", 12, True))
        main_lay.addWidget(_lbl("Configure AI Providers, API Keys & Telegram Bot.", 8, color=C.PRI_DIM))
        main_lay.addSpacing(4)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER};"); main_lay.addWidget(sep)

        # Scrollable form container
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(scroll_widget)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        def _inp(placeholder: str, val: str = "") -> QLineEdit:
            inp = QLineEdit()
            inp.setEchoMode(QLineEdit.EchoMode.Password)
            inp.setPlaceholderText(placeholder)
            inp.setText(val)
            inp.setFont(QFont("Courier New", 9))
            inp.setFixedHeight(28)
            inp.setStyleSheet(f"""
                QLineEdit {{
                    background: #000d12; color: {C.TEXT};
                    border: 1px solid {C.BORDER}; border-radius: 3px; padding: 3px 6px;
                }}
                QLineEdit:focus {{ border: 1px solid {C.PRI}; }}
            """)
            return inp

        layout.addWidget(_lbl("GEMINI API KEY *", 8, color=C.PRI, align=Qt.AlignmentFlag.AlignLeft))
        self._key_input = _inp("AIza…", self._cfg.get("gemini_api_key", ""))
        layout.addWidget(self._key_input)

        layout.addWidget(_lbl("OPENROUTER API KEY *", 8, color=C.PRI, align=Qt.AlignmentFlag.AlignLeft))
        self._or_input = _inp("sk-or-v1-…", self._cfg.get("openrouter_api_key", ""))
        layout.addWidget(self._or_input)

        layout.addWidget(_lbl("xAI GROK API KEY (OPTIONAL)", 8, color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        self._grok_input = _inp("gsk_… or xai-…", self._cfg.get("grok_api_key", ""))
        layout.addWidget(self._grok_input)

        layout.addWidget(_lbl("TELEGRAM BOT TOKEN (OPTIONAL)", 8, color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        self._tg_token_input = _inp("123456789:ABCdef…", self._cfg.get("telegram_bot_token", ""))
        layout.addWidget(self._tg_token_input)

        layout.addWidget(_lbl("TELEGRAM CHAT ID (OPTIONAL)", 8, color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        self._tg_chat_input = _inp("123456789", self._cfg.get("telegram_chat_id", ""))
        layout.addWidget(self._tg_chat_input)

        layout.addSpacing(4)
        sep_s = QFrame(); sep_s.setFrameShape(QFrame.Shape.HLine)
        sep_s.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep_s)

        layout.addWidget(_lbl("📧 SMTP EMAIL INTEGRATION", 8, color=C.ACC2, align=Qt.AlignmentFlag.AlignLeft))
        self._smtp_host = _inp("smtp.gmail.com", self._cfg.get("smtp_host", "smtp.gmail.com"))
        self._smtp_port = _inp("587", self._cfg.get("smtp_port", "587"))
        self._smtp_user = _inp("your_email@gmail.com", self._cfg.get("smtp_user", ""))
        self._smtp_pass = _inp("App Password...", self._cfg.get("smtp_pass", ""))
        layout.addWidget(self._smtp_host)
        layout.addWidget(self._smtp_port)
        layout.addWidget(self._smtp_user)
        layout.addWidget(self._smtp_pass)

        layout.addSpacing(4)
        sep_g = QFrame(); sep_g.setFrameShape(QFrame.Shape.HLine)
        sep_g.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep_g)

        layout.addWidget(_lbl("📁 GOOGLE WORKSPACE & YOUTUBE", 8, color=C.ACC2, align=Qt.AlignmentFlag.AlignLeft))
        self._drive_token = _inp("Google Drive Access Token / Path...", self._cfg.get("google_drive_token", ""))
        self._calendar_id = _inp("Google Calendar ID (e.g. primary)...", self._cfg.get("google_calendar_id", ""))
        self._sheets_key  = _inp("Google Sheets API Key...", self._cfg.get("google_sheets_key", ""))
        self._youtube_key = _inp("YouTube Data API Key...", self._cfg.get("youtube_api_key", ""))
        layout.addWidget(self._drive_token)
        layout.addWidget(self._calendar_id)
        layout.addWidget(self._sheets_key)
        layout.addWidget(self._youtube_key)

        wiz_btn = QPushButton("🚀  LAUNCH ANIMATED SETUP WIZARD")
        wiz_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        wiz_btn.setFixedHeight(28)
        wiz_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        wiz_btn.setStyleSheet(f"""
            QPushButton {{ background: #281800; color: #ffaa00; border: 1px solid #aa6600; border-radius: 3px; }}
            QPushButton:hover {{ background: #482800; }}
        """)
        wiz_btn.clicked.connect(self._launch_wizard)
        layout.addWidget(wiz_btn)

        layout.addSpacing(4)
        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep2)

        layout.addWidget(_lbl("OPERATING SYSTEM", 8, color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        det_name = {"windows": "Windows", "mac": "macOS", "linux": "Linux"}[detected]
        layout.addWidget(_lbl(f"Auto-detected: {det_name}", 8, color=C.ACC2, align=Qt.AlignmentFlag.AlignLeft))

        os_row = QHBoxLayout(); os_row.setSpacing(6)
        self._os_btns: dict[str, QPushButton] = {}
        for key, label in [("windows","⊞ Windows"),("mac"," macOS"),("linux","🐧 Linux")]:
            btn = QPushButton(label)
            btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
            btn.setFixedHeight(28)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._sel(k))
            os_row.addWidget(btn)
            self._os_btns[key] = btn
        layout.addLayout(os_row)
        self._sel(self._cfg.get("os_system", detected))

        scroll.setWidget(scroll_widget)
        main_lay.addWidget(scroll, stretch=1)

        init_btn = QPushButton("▸  SAVE & INITIALISE SYSTEMS")
        init_btn.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        init_btn.setFixedHeight(34)
        init_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        init_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{
                background: {C.PRI_GHO}; border: 1px solid {C.PRI};
            }}
        """)
        init_btn.clicked.connect(self._submit)
        main_lay.addWidget(init_btn)

    def _launch_wizard(self):
        wiz = OnboardingWizardWindow(self)
        if wiz.exec() == QDialog.DialogCode.Accepted:
            if wiz.input_gemini_key.text().strip(): self._key_input.setText(wiz.input_gemini_key.text().strip())
            if wiz.input_smtp_host.text().strip():  self._smtp_host.setText(wiz.input_smtp_host.text().strip())
            if wiz.input_smtp_port.text().strip():  self._smtp_port.setText(wiz.input_smtp_port.text().strip())
            if wiz.input_smtp_user.text().strip():  self._smtp_user.setText(wiz.input_smtp_user.text().strip())
            if wiz.input_smtp_pass.text().strip():  self._smtp_pass.setText(wiz.input_smtp_pass.text().strip())
            if wiz.input_drive_token.text().strip(): self._drive_token.setText(wiz.input_drive_token.text().strip())
            if wiz.input_calendar_id.text().strip(): self._calendar_id.setText(wiz.input_calendar_id.text().strip())
            if wiz.input_sheets_key.text().strip():  self._sheets_key.setText(wiz.input_sheets_key.text().strip())
            if wiz.input_youtube_key.text().strip(): self._youtube_key.setText(wiz.input_youtube_key.text().strip())

    def _sel(self, key: str):
        self._sel_os = key
        pal = {"windows":(C.PRI,"#001a22"),"mac":(C.ACC2,"#1a1400"),"linux":(C.GREEN,"#001a0d")}
        for k, btn in self._os_btns.items():
            if k == key:
                fg, bg = pal[k]
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {fg}; color: {bg};
                        border: none; border-radius: 3px; font-weight: bold;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: #000d12; color: {C.TEXT_DIM};
                        border: 1px solid {C.BORDER}; border-radius: 3px;
                    }}
                    QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
                """)

    def _submit(self):
        key = self._key_input.text().strip()
        or_key = self._or_input.text().strip()
        grok_key = self._grok_input.text().strip()
        tg_token = self._tg_token_input.text().strip()
        tg_chat = self._tg_chat_input.text().strip()

        if not key:
            self._key_input.setStyleSheet(
                self._key_input.styleSheet() + f" QLineEdit {{ border: 1px solid {C.RED}; }}"
            )
            return
        if not or_key:
            self._or_input.setStyleSheet(
                self._or_input.styleSheet() + f" QLineEdit {{ border: 1px solid {C.RED}; }}"
            )
            return

        res = {
            "gemini_api_key": key,
            "openrouter_api_key": or_key,
            "os_system": self._sel_os,
            "smtp_host": self._smtp_host.text().strip(),
            "smtp_port": self._smtp_port.text().strip(),
            "smtp_user": self._smtp_user.text().strip(),
            "smtp_pass": self._smtp_pass.text().strip(),
            "google_drive_token": self._drive_token.text().strip(),
            "google_calendar_id": self._calendar_id.text().strip(),
            "google_sheets_key": self._sheets_key.text().strip(),
            "youtube_api_key": self._youtube_key.text().strip(),
        }
        if grok_key: res["grok_api_key"] = grok_key
        if tg_token: res["telegram_bot_token"] = tg_token
        if tg_chat: res["telegram_chat_id"] = tg_chat

        self.done.emit(res)


class MainWindow(QMainWindow):
    _log_sig   = pyqtSignal(str)
    _state_sig = pyqtSignal(str)
    _subtitle_sig = pyqtSignal(str, bool)
    _mood_sig = pyqtSignal(str)

    def __init__(self, face_path: str):
        super().__init__()
        self.setWindowTitle("J.A.R.V.I.S — MARK XXXIX")
        icon_p = BASE_DIR / "config" / "jarvis_icon.png"
        if icon_p.exists():
            self.setWindowIcon(QIcon(str(icon_p)))
        self.setMinimumSize(_MIN_W, _MIN_H)
        self.resize(_DEFAULT_W, _DEFAULT_H)

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            (screen.width()  - _DEFAULT_W) // 2,
            (screen.height() - _DEFAULT_H) // 2,
        )

        self.on_text_command  = None
        self._muted           = False
        self._subtitle_enabled = True
        self._current_file: str | None = None

        central = QWidget()
        central.setStyleSheet(f"background: {C.BG};")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._left_panel = self._build_left_panel()
        body.addWidget(self._left_panel, stretch=0)

        self.hud = HudCanvas(face_path)
        self.hud.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        # N8N Visual Workflow Automation Canvas
        from ui.workflow_canvas import WorkflowCanvasWidget
        from ui.screen_overlay import ScreenAreaCaptureOverlay
        self.workflow_canvas = WorkflowCanvasWidget()
        self.workflow_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        self.center_stack = QStackedWidget()
        self.center_stack.addWidget(self.hud)
        self.center_stack.addWidget(self.workflow_canvas)
        body.addWidget(self.center_stack, stretch=5)

        self._right_panel = self._build_right_panel()
        body.addWidget(self._right_panel, stretch=0)

        root.addLayout(body, stretch=1)
        root.addWidget(self._build_footer())

        self._clock_tmr = QTimer(self)
        self._clock_tmr.timeout.connect(self._tick_clock)
        self._clock_tmr.start(1000)
        self._tick_clock()

        # Metrik güncelleme timer'ı
        self._metric_tmr = QTimer(self)
        self._metric_tmr.timeout.connect(self._update_metrics)
        self._metric_tmr.start(2000)
        self._update_metrics()

        self._log_sig.connect(self._log.append_log)
        self._state_sig.connect(self._apply_state)
        self._subtitle_overlay = SpokenSubtitleOverlay()
        self._subtitle_overlay.expired.connect(self._on_subtitle_expired)
        self._subtitle_sig.connect(self._apply_subtitle)
        self._mood_sig.connect(self._apply_mood)

        self._overlay: SetupOverlay | None = None
        self._ready = self._check_config()
        if not self._ready:
            self._show_setup()

        self._screen_capture_overlay = ScreenAreaCaptureOverlay()

        sc_mute = QShortcut(QKeySequence("F4"), self)
        sc_mute.activated.connect(self._toggle_mute)
        sc_float = QShortcut(QKeySequence("F9"), self)
        sc_float.activated.connect(self._toggle_float_mode)
        sc_full = QShortcut(QKeySequence("F11"), self)
        sc_full.activated.connect(self._toggle_fullscreen)
        sc_set = QShortcut(QKeySequence("F2"), self)
        sc_set.activated.connect(self._show_setup)
        sc_snap = QShortcut(QKeySequence("Ctrl+Shift+S"), self)
        sc_snap.activated.connect(self._screen_capture_overlay.start_capture)

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _toggle_float_mode(self):
        if self.isVisible():
            self.hide()
            if hasattr(self, "_float_widget") and self._float_widget:
                self._float_widget.show()
                self._float_widget.raise_()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def _toggle_workflow_view(self):
        if hasattr(self, "center_stack"):
            if self.center_stack.currentWidget() == self.hud:
                self.center_stack.setCurrentWidget(self.workflow_canvas)
                if hasattr(self, "_left_panel") and self._left_panel:
                    self._left_panel.hide()
                if hasattr(self, "_right_panel") and self._right_panel:
                    self._right_panel.hide()
            else:
                self.center_stack.setCurrentWidget(self.hud)
                if hasattr(self, "_left_panel") and self._left_panel:
                    self._left_panel.show()
                if hasattr(self, "_right_panel") and self._right_panel:
                    self._right_panel.show()

    def _open_timeline(self):
        if not hasattr(self, "_timeline_win") or not self._timeline_win:
            self._timeline_win = ChatTimelineWindow()
        self._timeline_win.refresh_logs()
        self._timeline_win.show()
        self._timeline_win.raise_()
        self._timeline_win.activateWindow()

    def _cycle_theme_main(self):
        if hasattr(self, "_float_widget") and self._float_widget:
            self._float_widget._cycle_theme()

    def _cycle_mood_main(self):
        if hasattr(self, "_float_widget") and self._float_widget:
            self._float_widget._cycle_mood()

    def _update_mode_toggle_style(self):
        if hasattr(self, "_mode_toggle_btn") and self._mode_toggle_btn:
            if C.IS_LIGHT:
                self._mode_toggle_btn.setText("🌙 DARK MODE")
                self._mode_toggle_btn.setStyleSheet("""
                    QPushButton {
                        background: #0284c7; color: #ffffff;
                        border: 1px solid #0369a1; border-radius: 3px; padding: 2px 8px; font-weight: bold;
                    }
                    QPushButton:hover { background: #0369a1; }
                """)
            else:
                self._mode_toggle_btn.setText("☀️ LIGHT MODE")
                self._mode_toggle_btn.setStyleSheet("""
                    QPushButton {
                        background: #002d44; color: #00d4ff;
                        border: 1px solid #00ff88; border-radius: 3px; padding: 2px 8px; font-weight: bold;
                    }
                    QPushButton:hover { background: #004466; color: #ffffff; }
                """)

    def _toggle_light_dark_mode(self):
        C.set_theme(not C.IS_LIGHT)
        self._update_mode_toggle_style()
        app = QApplication.instance()
        if app:
            app.setStyleSheet(C.get_global_qss())
        self.update()
        if hasattr(self, "centralWidget") and self.centralWidget():
            self.centralWidget().setStyleSheet(f"background: {C.BG};")
        if hasattr(self, "_header_widget") and self._header_widget:
            self._header_widget.setStyleSheet(f"background: {C.DARK}; border-bottom: 1px solid {C.BORDER_B};")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._overlay and self._overlay.isVisible():
            ow, oh = 460, 390
            cw = self.centralWidget()
            self._overlay.setGeometry(
                (cw.width()  - ow) // 2,
                (cw.height() - oh) // 2,
                ow, oh,
            )

    def _update_metrics(self):
        snap = _metrics.snapshot()

        # CPU
        cpu = snap["cpu"]
        self._bar_cpu.set_value(cpu, f"{cpu:.0f}%")

        # MEM
        mem = snap["mem"]
        self._bar_mem.set_value(mem, f"{mem:.0f}%")

        # NET
        net = snap["net"]
        if net < 1.0:
            net_str = f"{net*1024:.0f}KB/s"
        else:
            net_str = f"{net:.1f}MB/s"
        net_pct = min(100, net * 10)  # 10 MB/s = %100
        self._bar_net.set_value(net_pct, net_str)

        # GPU
        gpu = snap["gpu"]
        if gpu >= 0:
            self._bar_gpu.set_value(gpu, f"{gpu:.0f}%")
        else:
            self._bar_gpu.set_value(0, "N/A")

        # TMP
        tmp = snap["tmp"]
        if tmp >= 0:
            tmp_pct = min(100, (tmp / 100) * 100)
            self._bar_tmp.set_value(tmp_pct, f"{tmp:.0f}°C")
        else:
            self._bar_tmp.set_value(0, "N/A")

        try:
            boot_t  = psutil.boot_time()
            elapsed = time.time() - boot_t
            h = int(elapsed // 3600)
            m = int((elapsed % 3600) // 60)
            self._uptime_lbl.setText(f"UP  {h:02d}:{m:02d}")
        except Exception:
            self._uptime_lbl.setText("UP  --:--")

        try:
            proc_count = len(psutil.pids())
            self._proc_lbl.setText(f"PROC  {proc_count}")
        except Exception:
            self._proc_lbl.setText("PROC  --")


    def _build_header(self) -> QWidget:
        w = QWidget()
        w.setFixedHeight(54)
        w.setStyleSheet(f"background: {C.DARK}; border-bottom: 1px solid {C.BORDER_B};")
        lay = QHBoxLayout(w)
        lay.setContentsMargins(16, 0, 16, 0)

        def _badge(txt, color=C.TEXT_MED):
            l = QLabel(txt)
            l.setFont(QFont("Courier New", 8))
            l.setStyleSheet(f"color: {color}; background: transparent;")
            return l

        from ui.icon_manager import TablerIcon

        lay.addWidget(_badge("MARK XXXIX", C.PRI_DIM))

        wf_hdr_btn = QPushButton(" WORKFLOWS")
        wf_hdr_btn.setIcon(TablerIcon.get_icon("timeline", 14, "#00ff88"))
        wf_hdr_btn.setFixedHeight(24)
        wf_hdr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        wf_hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        wf_hdr_btn.setStyleSheet(f"""
            QPushButton {{
                background: #002b18; color: #00ff88;
                border: 1px solid #00aa55; border-radius: 3px; padding: 2px 6px;
            }}
            QPushButton:hover {{ background: #004426; border: 1px solid #00ff88; }}
        """)
        wf_hdr_btn.clicked.connect(self._toggle_workflow_view)
        lay.addWidget(wf_hdr_btn)

        time_hdr_btn = QPushButton(" TIMELINE")
        time_hdr_btn.setIcon(TablerIcon.get_icon("clock", 14, C.ACC2))
        time_hdr_btn.setFixedHeight(24)
        time_hdr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        time_hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        time_hdr_btn.setStyleSheet(f"""
            QPushButton {{
                background: #181000; color: {C.ACC2};
                border: 1px solid #7a5e00; border-radius: 3px; padding: 2px 6px;
            }}
            QPushButton:hover {{ background: #2e2200; border: 1px solid {C.ACC2}; }}
        """)
        time_hdr_btn.clicked.connect(self._open_timeline)
        lay.addWidget(time_hdr_btn)

        float_hdr_btn = QPushButton(" FLOAT MODE [F9]")
        float_hdr_btn.setIcon(TablerIcon.get_icon("robot", 14, C.PRI))
        float_hdr_btn.setFixedHeight(24)
        float_hdr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        float_hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        float_hdr_btn.setStyleSheet(f"""
            QPushButton {{
                background: #001f2e; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px; padding: 2px 6px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        float_hdr_btn.clicked.connect(self._toggle_float_mode)
        lay.addWidget(float_hdr_btn)

        theme_hdr_btn = QPushButton(" THEME")
        theme_hdr_btn.setIcon(TablerIcon.get_icon("palette", 14, "#cc44ff"))
        theme_hdr_btn.setFixedHeight(24)
        theme_hdr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        theme_hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        theme_hdr_btn.setStyleSheet(f"""
            QPushButton {{
                background: #100028; color: #cc44ff;
                border: 1px solid #8800cc; border-radius: 3px; padding: 2px 6px;
            }}
            QPushButton:hover {{ background: #200048; }}
        """)
        theme_hdr_btn.clicked.connect(self._cycle_theme_main)
        lay.addWidget(theme_hdr_btn)

        mood_hdr_btn = QPushButton(" MOOD")
        mood_hdr_btn.setIcon(TablerIcon.get_icon("mood", 14, "#ffaa00"))
        mood_hdr_btn.setFixedHeight(24)
        mood_hdr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        mood_hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        mood_hdr_btn.setStyleSheet(f"""
            QPushButton {{
                background: #281800; color: #ffaa00;
                border: 1px solid #aa6600; border-radius: 3px; padding: 2px 6px;
            }}
            QPushButton:hover {{ background: #482800; }}
        """)
        mood_hdr_btn.clicked.connect(self._cycle_mood_main)
        lay.addWidget(mood_hdr_btn)

        self._mode_toggle_btn = QPushButton("☀️ LIGHT MODE" if C.IS_LIGHT else "🌙 DARK MODE")
        self._mode_toggle_btn.setFixedHeight(24)
        self._mode_toggle_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        self._mode_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_mode_toggle_style()
        self._mode_toggle_btn.clicked.connect(self._toggle_light_dark_mode)
        lay.addWidget(self._mode_toggle_btn)

        self._subtitles_btn = QPushButton()
        self._subtitles_btn.setFixedHeight(24)
        self._subtitles_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        self._subtitles_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_subtitle_toggle_style()
        self._subtitles_btn.clicked.connect(self._toggle_subtitles)
        lay.addWidget(self._subtitles_btn)

        lay.addStretch()

        mid = QVBoxLayout(); mid.setSpacing(1)
        title = QLabel("J.A.R.V.I.S")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Courier New", 17, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        mid.addWidget(title)
        sub = QLabel("Just A Rather Very Intelligent System")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setFont(QFont("Courier New", 7))
        sub.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        mid.addWidget(sub)
        lay.addLayout(mid)
        lay.addStretch()

        right_col = QVBoxLayout(); right_col.setSpacing(2)
        self._clock_lbl = QLabel("00:00:00")
        self._clock_lbl.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
        self._clock_lbl.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self._clock_lbl)
        self._date_lbl = QLabel("")
        self._date_lbl.setFont(QFont("Courier New", 7))
        self._date_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self._date_lbl)
        lay.addLayout(right_col)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Close Desktop Window (Minimize to Tray)")
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: #2b0008; color: {C.RED};
                border: 1.5px solid {C.RED}; border-radius: 14px;
            }}
            QPushButton:hover {{ background: #400010; color: #ffffff; border: 1.5px solid #ff3355; }}
        """)
        close_btn.clicked.connect(self._toggle_float_mode)
        lay.addSpacing(8)
        lay.addWidget(close_btn)

        return w

    def _tick_clock(self):
        self._clock_lbl.setText(time.strftime("%H:%M:%S"))
        self._date_lbl.setText(time.strftime("%a %d %b %Y"))

    def _build_left_panel(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(_LEFT_W)
        w.setStyleSheet(f"background: {C.DARK}; border-right: 1px solid {C.BORDER};")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 10, 8, 10)
        lay.setSpacing(6)

        hdr = QLabel("◈ SYS MONITOR")
        hdr.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent; "
                          f"border-bottom: 1px solid {C.BORDER}; padding-bottom: 4px;")
        lay.addWidget(hdr)
        lay.addSpacing(2)

        self._bar_cpu = MetricBar("CPU", C.PRI)
        self._bar_mem = MetricBar("MEM", C.ACC2)
        self._bar_net = MetricBar("NET", C.GREEN)
        self._bar_gpu = MetricBar("GPU", C.ACC)
        self._bar_tmp = MetricBar("TMP", "#ff6688")

        for bar in [self._bar_cpu, self._bar_mem, self._bar_net,
                    self._bar_gpu, self._bar_tmp]:
            lay.addWidget(bar)

        lay.addSpacing(4)

        info_panel = QWidget()
        info_panel.setStyleSheet(
            f"background: {C.PANEL2}; border: 1px solid {C.BORDER}; border-radius: 4px;"
        )
        ip_lay = QVBoxLayout(info_panel)
        ip_lay.setContentsMargins(6, 5, 6, 5)
        ip_lay.setSpacing(3)

        self._uptime_lbl = QLabel("UP  --:--")
        self._uptime_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._uptime_lbl.setStyleSheet(f"color: {C.GREEN}; background: transparent; border: none;")
        ip_lay.addWidget(self._uptime_lbl)

        self._proc_lbl = QLabel("PROC  --")
        self._proc_lbl.setFont(QFont("Courier New", 8))
        self._proc_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent; border: none;")
        ip_lay.addWidget(self._proc_lbl)

        os_name = {"Windows": "WIN", "Darwin": "macOS", "Linux": "LINUX"}.get(_OS, _OS.upper())
        os_lbl = QLabel(f"OS  {os_name}")
        os_lbl.setFont(QFont("Courier New", 8))
        os_lbl.setStyleSheet(f"color: {C.ACC2}; background: transparent; border: none;")
        ip_lay.addWidget(os_lbl)

        lay.addWidget(info_panel)
        lay.addStretch()

        for txt, col in [
            ("AI CORE\nACTIVE",     C.GREEN),
            ("SEC\nCLEARED",        C.PRI),
            ("PROTOCOL\nXXXVIII",   C.TEXT_DIM),
        ]:
            lbl = QLabel(txt)
            lbl.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                f"color: {col}; background: {C.PANEL2};"
                f"border: 1px solid {C.BORDER_A}; border-radius: 3px; padding: 4px;"
            )
            lay.addWidget(lbl)

        return w
    def _build_right_panel(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(_RIGHT_W)
        w.setStyleSheet(f"background: {C.DARK}; border-left: 1px solid {C.BORDER};")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        def _sec(txt):
            l = QLabel(f"▸ {txt}")
            l.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
            l.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            return l

        lay.addWidget(_sec("ACTIVITY LOG"))
        self._log = LogWidget()
        lay.addWidget(self._log, stretch=1)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        lay.addWidget(_sec("FILE UPLOAD"))
        self._drop_zone = FileDropZone()
        self._drop_zone.file_selected.connect(self._on_file_selected)
        lay.addWidget(self._drop_zone)

        self._file_hint = QLabel("No file loaded — drop or click above to upload")
        self._file_hint.setFont(QFont("Courier New", 7))
        self._file_hint.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._file_hint.setWordWrap(True)
        lay.addWidget(self._file_hint)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep2)

        lay.addWidget(_sec("COMMAND INPUT"))
        lay.addLayout(self._build_input_row())

        self._mute_btn = QPushButton("🎙  MICROPHONE ACTIVE")
        self._mute_btn.setFixedHeight(30)
        self._mute_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mute_btn.clicked.connect(self._toggle_mute)
        self._style_mute_btn()
        lay.addWidget(self._mute_btn)

        fs_btn = QPushButton("⛶  FULLSCREEN  [F11]")
        fs_btn.setFixedHeight(26)
        fs_btn.setFont(QFont("Courier New", 7))
        fs_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        fs_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{
                color: {C.PRI}; border: 1px solid {C.BORDER_B};
            }}
        """)
        fs_btn.clicked.connect(self._toggle_fullscreen)
        lay.addWidget(fs_btn)

        return w

    def _build_input_row(self) -> QHBoxLayout:
        row = QHBoxLayout(); row.setSpacing(5)
        self._input = AnimatedGlowTextEdit("Type a command or question…")
        self._input.returnPressed.connect(self._send)
        row.addWidget(self._input)

        send = QPushButton("▸")
        send.setFixedSize(32, 32)
        send.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        send.setCursor(Qt.CursorShape.PointingHandCursor)
        send.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        send.clicked.connect(self._send)
        row.addWidget(send)
        return row

    def _build_footer(self) -> QWidget:
        w = QWidget()
        w.setFixedHeight(22)
        w.setStyleSheet(f"background: {C.DARK}; border-top: 1px solid {C.BORDER};")
        lay = QHBoxLayout(w); lay.setContentsMargins(14, 0, 14, 0)

        def _fl(txt, color=C.TEXT_MED):
            l = QLabel(txt); l.setFont(QFont("Courier New", 7))
            l.setStyleSheet(f"color: {color}; background: transparent;")
            return l

        lay.addWidget(_fl("[F2] Settings  ·  [F4] Mute  ·  [F11] Fullscreen"))
        lay.addStretch()
        lay.addWidget(_fl("FatihMakes Industries  ·  MARK XXXIX  ·  CLASSIFIED"))
        lay.addStretch()
        lay.addWidget(_fl("© STARK INDUSTRIES", C.PRI_DIM))
        return w

    def _on_file_selected(self, path: str):
        self._current_file = path
        p    = Path(path)
        cat  = _file_category(p)
        icon, _ = _FILE_ICONS.get(cat, _FILE_ICONS["unknown"])
        size = _fmt_size(p.stat().st_size)
        self._file_hint.setText(f"{icon}  {p.name}  ·  {size}  ·  Tell JARVIS what to do with it")
        self._log.append_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            msg = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the file '{p.name}' "
                f"({size}) has been uploaded and ask what they'd like to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def _toggle_mute(self):
        self._muted = not self._muted
        self.hud.muted = self._muted
        if hasattr(self, "_float_widget") and self._float_widget:
            self._float_widget.set_muted(self._muted)
        self._style_mute_btn()
        if self._muted:
            self._apply_state("MUTED")
            self._log.append_log("SYS: Microphone muted.")
        else:
            self._apply_state("LISTENING")
            self._log.append_log("SYS: Microphone active.")

    def _style_mute_btn(self):
        if self._muted:
            self._mute_btn.setText("🔇  MICROPHONE MUTED")
            self._mute_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #140006; color: {C.MUTED_C};
                    border: 1px solid {C.MUTED_C}; border-radius: 3px;
                }}
            """)
        else:
            self._mute_btn.setText("🎙  MICROPHONE ACTIVE")
            self._mute_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #00140a; color: {C.GREEN};
                    border: 1px solid {C.GREEN}; border-radius: 3px;
                }}
                QPushButton:hover {{ background: #001f10; }}
            """)

    def _send(self):
        txt = self._input.toPlainText().strip()
        if not txt: return
        self._input.clear()
        self._log.append_log(f"You: {txt}")
        ChatHistoryManager.add_entry("You", txt)
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(txt,), daemon=True).start()

    def _apply_state(self, state: str):
        self.hud.state    = state
        self.hud.speaking = (state == "SPEAKING")
        self.hud.update()
        if hasattr(self, "_float_widget") and self._float_widget:
            self._float_widget.set_state(state)
        if state in ("THINKING", "PROCESSING") and not self._subtitle_overlay.isVisible():
            self._apply_mood(infer_mood(state=state, muted=self._muted))
        elif state == "MUTED":
            self._apply_mood("IDLE")

    def _apply_mood(self, mood: str):
        mood = mood.upper() if mood and mood.upper() in MOODS else "IDLE"
        self.hud.mood = mood
        self.hud.update()
        if hasattr(self, "_float_widget") and self._float_widget:
            self._float_widget.mini_hud.mood = mood
            self._float_widget.mini_hud.update()

    def _update_subtitle_toggle_style(self):
        if hasattr(self, "_subtitles_btn") and self._subtitles_btn:
            if getattr(self, "_subtitle_enabled", True):
                self._subtitles_btn.setText("💬 SUBTITLES ON")
                self._subtitles_btn.setStyleSheet(f"""
                    QPushButton {{
                        background: #002218; color: #00ffaa;
                        border: 1px solid #00aa77; border-radius: 3px; padding: 2px 8px; font-weight: bold;
                    }}
                    QPushButton:hover {{ background: #003a28; color: #ffffff; }}
                """)
            else:
                self._subtitles_btn.setText("🔇 SUBTITLES OFF")
                self._subtitles_btn.setStyleSheet(f"""
                    QPushButton {{
                        background: #220000; color: #ff5555;
                        border: 1px solid #aa3333; border-radius: 3px; padding: 2px 8px; font-weight: bold;
                    }}
                    QPushButton:hover {{ background: #3a0000; color: #ffffff; }}
                """)

    def _toggle_subtitles(self):
        self._subtitle_enabled = not getattr(self, "_subtitle_enabled", True)
        self._update_subtitle_toggle_style()
        if not self._subtitle_enabled:
            self._subtitle_overlay.clear()
        state_str = "ENABLED" if self._subtitle_enabled else "DISABLED"
        self._log.append_log(f"SYS: Desktop Subtitles {state_str}.")

    def _apply_subtitle(self, text: str, final: bool):
        if not getattr(self, "_subtitle_enabled", True):
            self._subtitle_overlay.clear()
            return
        if not text:
            self._subtitle_overlay.clear()
            return
        self._subtitle_overlay.set_text(text, final)
        self._apply_mood(infer_mood(text, self.hud.state, self._muted))

    def _on_subtitle_expired(self):
        self._apply_mood(infer_mood(state=self.hud.state, muted=self._muted))

    def _check_config(self) -> bool:
        if not API_FILE.exists(): return False
        try:
            d = json.loads(API_FILE.read_text(encoding="utf-8"))
            return (bool(d.get("gemini_api_key")) and
                    bool(d.get("openrouter_api_key")) and
                    bool(d.get("os_system")))
        except Exception:
            return False

    def _show_setup(self):
        if self._overlay and self._overlay.isVisible():
            return
        ov = SetupOverlay(self.centralWidget())
        cw = self.centralWidget()
        ow, oh = 520, 560
        ov.setGeometry(
            (cw.width()  - ow) // 2,
            (cw.height() - oh) // 2,
            ow, oh,
        )
        ov.done.connect(self._on_setup_done)
        ov.show()
        self._overlay = ov

    def _on_setup_done(self, config_dict: dict):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        existing = {}
        if API_FILE.exists():
            try:
                existing = json.loads(API_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass

        existing.update(config_dict)
        API_FILE.write_text(json.dumps(existing, indent=4), encoding="utf-8")

        # Sync LLM Router
        try:
            from core.llm_router import llm_router
            llm_router.update_keys_from_config(existing)
        except Exception:
            pass

        # Sync Telegram Bot credentials
        try:
            tg_token = existing.get("telegram_bot_token", "")
            tg_chat  = existing.get("telegram_chat_id", "")
            if tg_token:
                from actions.telegram_bot import telegram_bot
                telegram_bot.set_credentials(tg_token, tg_chat)
        except Exception:
            pass

        self._ready = True
        if self._overlay:
            self._overlay.hide()
            self._overlay = None
        self._apply_state("LISTENING")
        os_name = existing.get("os_system", "windows").upper()
        self._log.append_log(f"SYS: Configuration Saved. OS={os_name}. JARVIS online.")

class _RootShim:
    def __init__(self, app: QApplication):
        self._app = app
    def mainloop(self):
        self._app.exec()
    def protocol(self, *_):
        pass


class JarvisUI:
    def __init__(self, face_path: str, size=None):
        self._app = QApplication.instance() or QApplication(sys.argv)
        self._app.setStyle("Fusion")
        self._app.setStyleSheet(C.get_global_qss())

        # Start Browser Bridge WebSocket server (port 8765) for Chrome Extension
        try:
            from automation_platform.browser_bridge import BrowserBridgeServer
            BrowserBridgeServer.get_instance().start()
        except Exception as ex:
            print(f"[JarvisUI Warning] Could not start BrowserBridgeServer: {ex}")

        self._win = MainWindow(face_path)
        self._float_widget = FloatingJarvisWidget(face_path, main_win=self._win)
        self._motivation_widget = DesktopMotivationWidget()
        # Create floating macro recorder & wire it to the floating pod
        self._macro_widget = FloatingMacroRecorderWidget(floating_jarvis=self._float_widget)
        self._float_widget._macro_recorder = self._macro_widget
        self._win._float_widget = self._float_widget
        self._win.show()
        self._float_widget.show()
        self._motivation_widget.show()
        # Macro recorder starts hidden, toggled via ⏺ button on floating pod
        self.root = _RootShim(self._app)


    @property
    def muted(self) -> bool:
        return self._win._muted

    @muted.setter
    def muted(self, v: bool):
        if v != self._win._muted:
            self._win._toggle_mute()
            self._float_widget.set_muted(self._win._muted)

    @property
    def subtitles_enabled(self) -> bool:
        return getattr(self._win, "_subtitle_enabled", True)

    @subtitles_enabled.setter
    def subtitles_enabled(self, v: bool):
        if v != getattr(self._win, "_subtitle_enabled", True):
            self._win._toggle_subtitles()

    @property
    def current_file(self) -> str | None:
        return self._win._drop_zone.current_file()

    @property
    def on_text_command(self):
        return self._win.on_text_command

    @on_text_command.setter
    def on_text_command(self, cb):
        self._win.on_text_command = cb

    def set_state(self, state: str):
        self._win._state_sig.emit(state)

    def write_log(self, text: str):
        self._win._log_sig.emit(text)

    def show_subtitle(self, text: str, final: bool = False):
        self._win._subtitle_sig.emit(text, final)

    def clear_subtitle(self):
        self._win._subtitle_sig.emit("", True)

    def set_expression(self, mood: str):
        self._win._mood_sig.emit(mood)

    def wait_for_api_key(self):
        while not self._win._ready:
            time.sleep(0.1)

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")
