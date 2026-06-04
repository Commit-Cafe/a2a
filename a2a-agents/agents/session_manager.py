import logging
import threading
import time
import atexit

from config import config

logger = logging.getLogger("session-manager")


MAX_HISTORY = 20
MAX_SESSIONS = config.MAX_SESSIONS
SESSION_TIMEOUT = config.SESSION_TIMEOUT
CLEANUP_INTERVAL = config.SESSION_CLEANUP_INTERVAL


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
        self._cleanup_thread = None
        self._shutdown = False
        self._start_cleanup_thread()

    def _start_cleanup_thread(self):
        """启动后台清理线程"""
        if self._cleanup_thread is None or not self._cleanup_thread.is_alive():
            self._cleanup_thread = threading.Thread(
                target=self._periodic_cleanup,
                daemon=True,
                name="SessionCleanup"
            )
            self._cleanup_thread.start()

    def _periodic_cleanup(self):
        """后台定期清理过期 session"""
        while not self._shutdown:
            time.sleep(CLEANUP_INTERVAL)
            try:
                self._cleanup()
            except Exception as e:
                # 避免清理线程崩溃
                logger.error(f"Session cleanup error: {e}")

    def _cleanup(self):
        """清理过期和超量的 session（线程安全）"""
        with self._lock:
            now = time.time()
            # 清理过期 session
            expired = [sid for sid, ts in self._timestamps.items() if now - ts > SESSION_TIMEOUT]
            for sid in expired:
                self._store.pop(sid, None)
                self._timestamps.pop(sid, None)

            # 清理超量 session（保留最近使用的）
            if len(self._store) > MAX_SESSIONS:
                # 按时间戳排序，删除最旧的
                sorted_sessions = sorted(self._timestamps.items(), key=lambda x: x[1])
                to_remove = len(self._store) - MAX_SESSIONS
                for sid, _ in sorted_sessions[:to_remove]:
                    self._store.pop(sid, None)
                    self._timestamps.pop(sid, None)

    def get_history(self, session_id):
        with self._lock:
            self._timestamps[session_id] = time.time()
            # 返回副本，避免调用者在锁外修改导致线程不安全
            return list(self._store.setdefault(session_id, []))

    def add_history(self, session_id, role, content):
        with self._lock:
            hist = self._store.setdefault(session_id, [])
            hist.append({"role": role, "content": content})
            if len(hist) > MAX_HISTORY * 2:
                self._store[session_id] = hist[-MAX_HISTORY * 2:]
            self._timestamps[session_id] = time.time()

    def shutdown(self):
        """优雅关闭清理线程"""
        self._shutdown = True
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            self._cleanup_thread.join(timeout=2)


# 注册关闭钩子
def _shutdown_session_manager():
    instance = SessionManager._instance
    if instance:
        instance.shutdown()


atexit.register(_shutdown_session_manager)
