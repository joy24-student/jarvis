"""
JARVIS v10 - Core Logger
========================
Structured, colored, multi-handler logging for the automation platform.
Outputs to console (colored), rotating file, and event bus simultaneously.
"""
from __future__ import annotations
import logging
import logging.handlers
import os
import sys
import threading
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
LOG_DIR  = BASE_DIR / "config" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ANSI colors for console
_COLORS = {
    "DEBUG":    "\033[36m",   # Cyan
    "INFO":     "\033[32m",   # Green
    "WARNING":  "\033[33m",   # Yellow
    "ERROR":    "\033[31m",   # Red
    "CRITICAL": "\033[35m",   # Magenta
    "RESET":    "\033[0m",
}


class ColoredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        color = _COLORS.get(record.levelname, "")
        reset = _COLORS["RESET"]
        msg   = super().format(record)
        return f"{color}{msg}{reset}"


class JarvisLogger:
    """
    Central logger for the JARVIS v10 Automation Platform.
    Thread-safe. Subscribers can register for log events.
    """
    _instance: "JarvisLogger | None" = None
    _lock = threading.Lock()

    def __new__(cls) -> "JarvisLogger":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._subscribers: list[callable] = []

        self.logger = logging.getLogger("JARVIS_v10")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False

        # Console handler (colored)
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.INFO)
        ch.setFormatter(ColoredFormatter(
            "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
            datefmt="%H:%M:%S"
        ))
        self.logger.addHandler(ch)

        # Rotating file handler
        log_file = LOG_DIR / "jarvis_v10.log"
        fh = logging.handlers.RotatingFileHandler(
            log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter(
            "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"
        ))
        self.logger.addHandler(fh)

    def get(self, name: str) -> logging.Logger:
        """Return a child logger for a specific module."""
        return self.logger.getChild(name)

    def subscribe(self, fn: callable):
        """Register a callback to receive all log records."""
        self._subscribers.append(fn)

    def info(self, msg: str, component: str = "core"):    self.get(component).info(msg)
    def debug(self, msg: str, component: str = "core"):   self.get(component).debug(msg)
    def warning(self, msg: str, component: str = "core"): self.get(component).warning(msg)
    def error(self, msg: str, component: str = "core"):   self.get(component).error(msg)
    def critical(self, msg: str, component: str = "core"): self.get(component).critical(msg)


# Singleton
log = JarvisLogger()
