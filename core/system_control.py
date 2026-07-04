# =============================================================
# DeepWatch-Pro — core/system_control.py
# In-process shared control signal: lets the API tell the running
# detection pipeline (core/pipeline.py) to shut down, e.g. from a
# "Stop System" button in the dashboard. Same pattern as the
# existing core/system_status.py singleton.
# =============================================================
import threading


class SystemControl:
    def __init__(self):
        self._stop_event = threading.Event()

    def request_stop(self):
        """Ask the running pipeline to stop. Checked once per frame in
        core/pipeline.py's main loop, so the shutdown happens within a
        fraction of a second — same clean path as pressing Ctrl+C."""
        self._stop_event.set()

    def is_stop_requested(self):
        return self._stop_event.is_set()


system_control = SystemControl()
