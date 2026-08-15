"""
JARVIS v10 - Event Bus
======================
Lightweight publish/subscribe event system for decoupled module communication.
Thread-safe. Supports sync and async subscribers.

Events:
    task.started       {task_id, name, app}
    task.completed     {task_id, name, result}
    task.failed        {task_id, name, error}
    app.focused        {app_name, hwnd}
    ui.element_found   {element_name, x, y, app}
    ui.element_missing {element_name, app}
    workflow.step      {step_index, step_name, status}
    plugin.loaded      {plugin_name}
    safety.blocked     {action, reason}
    vision.captured    {path, size}
    knowledge.updated  {app, key}
"""
from __future__ import annotations
import asyncio
import threading
import time
import uuid
from collections import defaultdict
from typing import Any, Callable


class Event:
    def __init__(self, name: str, data: dict | None = None, source: str = ""):
        self.event_id  = str(uuid.uuid4())[:8]
        self.name      = name
        self.data      = data or {}
        self.source    = source
        self.timestamp = time.time()

    def __repr__(self):
        return f"Event({self.name!r}, source={self.source!r}, data={self.data})"


class EventBus:
    """
    Global event bus. Thread-safe pub/sub.
    """
    _instance: "EventBus | None" = None
    _lock = threading.Lock()

    def __new__(cls) -> "EventBus":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)
        self._wildcard: list[Callable] = []
        self._history: list[Event] = []
        self._max_history = 200
        self._sub_lock = threading.Lock()

    def subscribe(self, event_name: str, fn: Callable[[Event], None]):
        """Subscribe to a specific event. Use '*' for all events."""
        with self._sub_lock:
            if event_name == "*":
                self._wildcard.append(fn)
            else:
                self._subscribers[event_name].append(fn)

    def unsubscribe(self, event_name: str, fn: Callable):
        with self._sub_lock:
            if event_name == "*":
                self._wildcard = [f for f in self._wildcard if f != fn]
            else:
                self._subscribers[event_name] = [
                    f for f in self._subscribers[event_name] if f != fn
                ]

    def publish(self, name: str, data: dict | None = None, source: str = "") -> Event:
        """Publish an event. Calls all subscribers in a background thread."""
        event = Event(name=name, data=data or {}, source=source)
        with self._sub_lock:
            handlers = list(self._subscribers.get(name, []) + self._wildcard)

        # Add to history
        self._history.append(event)
        if len(self._history) > self._max_history:
            self._history.pop(0)

        # Dispatch in background to avoid blocking the caller
        def _dispatch():
            for fn in handlers:
                try:
                    fn(event)
                except Exception as e:
                    print(f"[EventBus] Handler error for '{name}': {e}")

        threading.Thread(target=_dispatch, daemon=True).start()
        return event

    def publish_sync(self, name: str, data: dict | None = None, source: str = "") -> Event:
        """Publish an event synchronously (blocks until all handlers finish)."""
        event = Event(name=name, data=data or {}, source=source)
        with self._sub_lock:
            handlers = list(self._subscribers.get(name, []) + self._wildcard)
        for fn in handlers:
            try:
                fn(event)
            except Exception as e:
                print(f"[EventBus] Handler error for '{name}': {e}")
        return event

    def get_history(self, event_name: str | None = None, limit: int = 50) -> list[Event]:
        """Get recent events from history."""
        events = self._history[-limit:]
        if event_name:
            events = [e for e in events if e.name == event_name]
        return events

    def wait_for(self, event_name: str, timeout: float = 30.0) -> Event | None:
        """Block until a specific event fires. Returns the event or None on timeout."""
        result: list[Event] = []
        ev = threading.Event()

        def _handler(event: Event):
            result.append(event)
            ev.set()

        self.subscribe(event_name, _handler)
        fired = ev.wait(timeout=timeout)
        self.unsubscribe(event_name, _handler)
        return result[0] if fired else None

    def clear_history(self):
        self._history.clear()


# Singleton
bus = EventBus()
