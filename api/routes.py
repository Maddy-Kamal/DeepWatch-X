# =============================================================
# DeepWatch-Pro — api/routes.py
# Module 1 Update: REST API Route Definitions — DeepWatch X
# =============================================================
import os
import sys
import time
from datetime import datetime
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from database.db_manager import DatabaseManager
from core.system_status import system_status
from core.system_control import system_control

router = APIRouter()
db     = DatabaseManager()

VALID_ALERT_TYPES = {"LOITERING", "RUNNING", "CROWD", "INTRUSION"}


class AlertIn(BaseModel):
    alert_type : str
    track_id   : Optional[int] = None
    message    : str


class SessionStartIn(BaseModel):
    notes: Optional[str] = None


class AlertOut(BaseModel):
    id         : int
    session_id : int
    timestamp  : str
    alert_type : str
    track_id   : Optional[int]
    message    : str


class SummaryOut(BaseModel):
    LOITERING : int = 0
    RUNNING   : int = 0
    CROWD     : int = 0
    INTRUSION : int = 0
    total     : int = 0


class StatusOut(BaseModel):
    status            : str
    version           : str
    timestamp         : str
    total_alerts      : int
    total_sessions    : int
    active_session    : Optional[int]
    video_server_live : bool
    database_ok       : bool
    ai_model_loaded   : bool
    ai_model_name     : Optional[str] = None


class SessionOut(BaseModel):
    id                  : int
    started_at          : str
    ended_at            : Optional[str]
    total_alerts_logged : int
    notes               : Optional[str]


def _video_server_is_live() -> bool:
    try:
        url = f"http://{config.VIDEO_SERVER_HOST}:{config.VIDEO_SERVER_PORT}/health"
        r = httpx.get(url, timeout=1.0)
        return r.status_code == 200
    except Exception:
        return False


@router.get("/", tags=["System"])
def root():
    return {"system": "DeepWatch X", "version": "2.0.0", "status": "online", "docs": "/docs"}


@router.get("/status", response_model=StatusOut, tags=["System"])
def get_status():
    database_ok = True
    try:
        total_alerts   = db.get_alert_count()
        all_sessions   = db.get_all_sessions()
        total_sessions = len(all_sessions)
        active_session = db.current_session_id
    except Exception:
        database_ok    = False
        total_alerts   = 0
        total_sessions = 0
        active_session = None

    model_status = system_status.get_model_status()

    return StatusOut(
        status            = "online",
        version           = "2.0.0",
        timestamp         = datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        total_alerts      = total_alerts,
        total_sessions    = total_sessions,
        active_session    = active_session,
        video_server_live = _video_server_is_live(),
        database_ok       = database_ok,
        ai_model_loaded   = model_status["loaded"],
        ai_model_name     = model_status["model_name"],
    )


@router.post("/system/stop", tags=["System"])
def stop_system():
    """Signals the running detection pipeline to shut down — same clean
    shutdown path used by Ctrl+C in the console (camera released, active
    session closed, then the whole app process exits)."""
    system_control.request_stop()
    return {
        "success": True,
        "message": "Shutdown requested. The camera, API, and dashboard will stop shortly.",
    }


@router.get("/alerts", tags=["Alerts"])
def get_alerts(limit: int = Query(default=50, ge=1, le=500)):
    try:
        return db.get_recent_alerts(limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts/summary", response_model=SummaryOut, tags=["Alerts"])
def get_alert_summary():
    try:
        summary = db.get_alert_summary()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    total = sum(summary.values())
    return SummaryOut(
        LOITERING = summary.get("LOITERING", 0),
        RUNNING   = summary.get("RUNNING",   0),
        CROWD     = summary.get("CROWD",     0),
        INTRUSION = summary.get("INTRUSION", 0),
        total     = total,
    )


@router.get("/alerts/by-session/{session_id}", tags=["Alerts"])
def get_alerts_by_session(session_id: int, limit: int = Query(default=200, ge=1, le=1000)):
    try:
        return db.get_alerts_by_session(session_id, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/alerts", tags=["Alerts"])
def log_alert(payload: AlertIn):
    if payload.alert_type not in VALID_ALERT_TYPES:
        raise HTTPException(
            status_code = 422,
            detail = f"alert_type '{payload.alert_type}' is not valid. Must be one of: {sorted(VALID_ALERT_TYPES)}",
        )
    try:
        alert_id = db.log_alert(
            alert_type = payload.alert_type,
            track_id   = payload.track_id,
            message    = payload.message,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    if not alert_id:
        raise HTTPException(status_code=503, detail="Alert could not be saved — no active session.")
    return {"success": True, "alert_id": alert_id}


@router.get("/sessions", tags=["Sessions"])
def get_sessions():
    try:
        return db.get_all_sessions()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions/start", tags=["Sessions"])
def start_session(payload: SessionStartIn):
    if db.current_session_id:
        return {"success": False, "message": "A session is already active.", "session_id": db.current_session_id}
    try:
        session_id = db.start_session(notes=payload.notes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"success": True, "session_id": session_id, "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}


@router.post("/sessions/end", tags=["Sessions"])
def end_session():
    if not db.current_session_id:
        raise HTTPException(status_code=400, detail="No active session to end.")
    session_id = db.current_session_id
    try:
        db.end_session()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {
        "success": True, "session_id": session_id,
        "message": "Session ended and saved.",
        "ended_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


@router.get("/occupancy", tags=["Occupancy"])
def get_occupancy(limit: int = Query(default=100, ge=1, le=1000)):
    try:
        return db.get_occupancy_trend(limit=limit)
    except Exception:
        return []


@router.get("/video/health", tags=["Video"])
def get_video_health():
    try:
        url = f"http://{config.VIDEO_SERVER_HOST}:{config.VIDEO_SERVER_PORT}/health"
        r = httpx.get(url, timeout=2.0)
        if r.status_code == 200:
            return r.json()
        raise HTTPException(status_code=502, detail=f"Video server returned HTTP {r.status_code}")
    except HTTPException:
        raise
    except Exception:
        return {
            "live": False, "frame_age_sec": None, "frame_count": 0,
            "resolution": f"{config.FRAME_WIDTH}x{config.FRAME_HEIGHT}",
            "error": "Video server unreachable",
        }
