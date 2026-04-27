import threading
import time


MAX_HISTORY = 20
MAX_SESSIONS = 500
SESSION_TIMEOUT = 3600


class SessionManager:
    _instance = None
    _instance_lock = threading.Lock()

    @classmethod
    def get_instance(cls):
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def __init__(self):
        self._store = {}
        self._timestamps = {}
        self._lock = threading.Lock()

    def _cleanup(self):
        with self._lock:
            now = time.time()
            expired = [sid for sid, ts in self._timestamps.items() if now - ts > SESSION_TIMEOUT]
            for sid in expired:
                self._store.pop(sid, None)
                self._timestamps.pop(sid, None)
            while len(self._store) > MAX_SESSIONS:
                oldest = next(iter(self._store))
                self._store.pop(oldest)
                self._timestamps.pop(oldest, None)

    def get_history(self, session_id):
        with self._lock:
            now = time.time()
            expired = [sid for sid, ts in self._timestamps.items() if now - ts > SESSION_TIMEOUT]
            for sid in expired:
                self._store.pop(sid, None)
                self._timestamps.pop(sid, None)
            self._timestamps[session_id] = now
            return self._store.setdefault(session_id, [])

    def add_history(self, session_id, role, content):
        with self._lock:
            now = time.time()
            expired = [sid for sid, ts in self._timestamps.items() if now - ts > SESSION_TIMEOUT]
            for sid in expired:
                self._store.pop(sid, None)
                self._timestamps.pop(sid, None)
            hist = self._store.setdefault(session_id, [])
            hist.append({"role": role, "content": content})
            if len(hist) > MAX_HISTORY * 2:
                self._store[session_id] = hist[-MAX_HISTORY * 2:]
            self._timestamps[session_id] = now
