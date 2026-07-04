# =============================================================
# DeepWatch-Pro — dashboard/utils.py
# API client functions for the Streamlit dashboard.
# =============================================================
import os
import sys

import httpx

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

API_BASE = f"http://{config.API_HOST}:{config.API_PORT}/api/v1"
VIDEO_STREAM_URL = f"http://{config.VIDEO_SERVER_HOST}:{config.VIDEO_SERVER_PORT}/stream"

_TIMEOUT = 3.0


def _get(path, params=None):
    try:
        r = httpx.get(f"{API_BASE}{path}", params=params, timeout=_TIMEOUT)
        if r.status_code == 200:
            return r.json()
        return None
    except Exception:
        return None


def _post(path, json_body=None):
    try:
        r = httpx.post(f"{API_BASE}{path}", json=json_body or {}, timeout=_TIMEOUT)
        if r.status_code == 200:
            return r.json()
        return None
    except Exception:
        return None


def fetch_status():
    default = {
        "status": "offline", "version": "-", "timestamp": "-",
        "total_alerts": 0, "total_sessions": 0, "active_session": None,
        "video_server_live": False, "database_ok": False,
        "ai_model_loaded": False, "ai_model_name": None,
        "_reachable": False,
    }
    data = _get("/status")
    if data is None:
        return default
    data["_reachable"] = True
    return data


def fetch_video_health():
    default = {
        "live": False, "frame_age_sec": None, "frame_count": 0,
        "resolution": "-", "error": "Unreachable", "_reachable": False,
    }
    data = _get("/video/health")
    if data is None:
        return default
    data["_reachable"] = True
    return data


def fetch_alert_summary():
    default = {"LOITERING": 0, "RUNNING": 0, "CROWD": 0, "INTRUSION": 0, "total": 0}
    data = _get("/alerts/summary")
    return data if data is not None else default


def fetch_alerts(limit=50):
    data = _get("/alerts", params={"limit": limit})
    return data if isinstance(data, list) else []


def fetch_alerts_by_session(session_id, limit=200):
    data = _get(f"/alerts/by-session/{session_id}", params={"limit": limit})
    return data if isinstance(data, list) else []


def fetch_sessions():
    data = _get("/sessions")
    return data if isinstance(data, list) else []


def start_session(notes=None):
    default = {"success": False, "message": "API unreachable."}
    data = _post("/sessions/start", json_body={"notes": notes})
    return data if data is not None else default


def end_session():
    default = {"success": False, "message": "API unreachable."}
    data = _post("/sessions/end")
    return data if data is not None else default


def fetch_occupancy(limit=100):
    data = _get("/occupancy", params={"limit": limit})
    return data if isinstance(data, list) else []


def stop_system():
    """Requests a full clean shutdown: releases the camera, closes the
    active DB session, and stops the API, video server, and dashboard —
    the same path triggered by pressing Ctrl+C in the console."""
    default = {"success": False, "message": "API unreachable."}
    data = _post("/system/stop")
    return data if data is not None else default
