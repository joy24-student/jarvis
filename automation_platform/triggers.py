import threading
import time
from typing import Callable, Dict

class TriggerManager:
    """Manages background event triggers (Timer, Hotkey, Webhook)."""
    def __init__(self):
        self._active_triggers: Dict[str, threading.Thread] = {}
        self._stop_flags: Dict[str, threading.Event] = {}

    def register_timer(self, trigger_id: str, interval_sec: float, callback: Callable):
        self.stop_trigger(trigger_id)
        stop_evt = threading.Event()
        self._stop_flags[trigger_id] = stop_evt

        def _worker():
            while not stop_evt.is_set():
                time.sleep(interval_sec)
                if not stop_evt.is_set():
                    try:
                        callback()
                    except Exception:
                        pass

        t = threading.Thread(target=_worker, daemon=True)
        self._active_triggers[trigger_id] = t
        t.start()

    def stop_trigger(self, trigger_id: str):
        if trigger_id in self._stop_flags:
            self._stop_flags[trigger_id].set()
            del self._stop_flags[trigger_id]
        if trigger_id in self._active_triggers:
            del self._active_triggers[trigger_id]

    def stop_all(self):
        for tid in list(self._stop_flags.keys()):
            self.stop_trigger(tid)
