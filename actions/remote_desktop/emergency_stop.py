import threading

class EmergencyStopManager:
    def __init__(self):
        self._stopped = False
        self._lock = threading.Lock()

    def trigger_stop(self) -> bool:
        with self._lock:
            self._stopped = True
            print("[EMERGENCY STOP] EMERGENCY STOP ACTIVATED! All inputs & macros halted.")
            return True

    def reset(self) -> bool:
        with self._lock:
            self._stopped = False
            print("[EMERGENCY STOP] Emergency stop reset. System operational.")
            return True

    def is_stopped(self) -> bool:
        with self._lock:
            return self._stopped

emergency_stop = EmergencyStopManager()

