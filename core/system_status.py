# =============================================================
# DeepWatch-Pro — core/system_status.py
# In-process shared status for AI model load state.
# =============================================================
import threading
from datetime import datetime


class SystemStatus:
    def __init__(self):
        self._lock = threading.Lock()
        self._model_loaded = False
        self._model_name = None
        self._error = None
        self._updated_at = None

    def set_model_status(self, loaded, model_name=None, error=None):
        with self._lock:
            self._model_loaded = loaded
            self._model_name = model_name
            self._error = error
            self._updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def get_model_status(self):
        with self._lock:
            return {
                "loaded": self._model_loaded,
                "model_name": self._model_name,
                "error": self._error,
                "updated_at": self._updated_at,
            }


system_status = SystemStatus()
