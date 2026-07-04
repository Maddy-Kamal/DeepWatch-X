# =============================================================
# DeepWatch-Pro — core/pipeline.py
# Module 1 Update: AI Detection Pipeline with VideoServer Push
# =============================================================
import os
import sys
import time
import math
import logging
from collections import deque, defaultdict

import cv2
import numpy as np

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from database.db_manager import DatabaseManager
from core.video_server import video_server
from core.system_status import system_status
from core.system_control import system_control

logger = logging.getLogger("deepwatch.pipeline")
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

# --- Box / overlay colours (BGR, since OpenCV draws in BGR) ---
CLR_BOX          = (0,   220, 120)   # green  - normal, no active alert
CLR_BOX_LOITER   = (0,   220, 230)   # yellow - loitering
CLR_BOX_RUNNING  = (0,   140, 255)   # orange - running
CLR_BOX_INTRUDE  = (0,     0, 255)   # red    - restricted-zone intrusion (highest severity)
CLR_LABEL_BG     = (20,  20,  20)
CLR_ZONE         = (0,    60, 255)
CLR_CROWD        = (0,   165, 255)
CLR_HUD          = (200, 200, 200)
CLR_WHITE        = (255, 255, 255)

# Severity order used when a track triggers more than one behaviour at once.
# Highest severity wins the box colour; the label still lists every active behaviour.
_BEHAVIOUR_PRIORITY = ["INTRUSION", "RUNNING", "LOITERING"]
_BEHAVIOUR_COLOUR = {
    "INTRUSION": CLR_BOX_INTRUDE,
    "RUNNING":   CLR_BOX_RUNNING,
    "LOITERING": CLR_BOX_LOITER,
}


def _pulse_alpha(now, speed=6.0, low=0.35, high=0.85):
    """Smooth sine-wave alpha between `low` and `high`, used for a gentle
    'breathing' alarm effect on banners/zones instead of a static flat fill."""
    t = (math.sin(now * speed) + 1.0) / 2.0
    return low + (high - low) * t


def _draw_corner_box(frame, x1, y1, x2, y2, colour, thickness=2, corner_len=16):
    """Draws a CCTV-style corner-bracket box instead of a full rectangle —
    reads as a more professional 'targeting/tracking' indicator."""
    corner_len = max(8, min(corner_len, (x2 - x1) // 2, (y2 - y1) // 2))
    # top-left
    cv2.line(frame, (x1, y1), (x1 + corner_len, y1), colour, thickness, cv2.LINE_AA)
    cv2.line(frame, (x1, y1), (x1, y1 + corner_len), colour, thickness, cv2.LINE_AA)
    # top-right
    cv2.line(frame, (x2, y1), (x2 - corner_len, y1), colour, thickness, cv2.LINE_AA)
    cv2.line(frame, (x2, y1), (x2, y1 + corner_len), colour, thickness, cv2.LINE_AA)
    # bottom-left
    cv2.line(frame, (x1, y2), (x1 + corner_len, y2), colour, thickness, cv2.LINE_AA)
    cv2.line(frame, (x1, y2), (x1, y2 - corner_len), colour, thickness, cv2.LINE_AA)
    # bottom-right
    cv2.line(frame, (x2, y2), (x2 - corner_len, y2), colour, thickness, cv2.LINE_AA)
    cv2.line(frame, (x2, y2), (x2, y2 - corner_len), colour, thickness, cv2.LINE_AA)


class DetectionPipeline:
    def __init__(self):
        self._db = DatabaseManager()
        self._model = self._load_model()
        self._track_history = defaultdict(lambda: deque(maxlen=60))
        self._loiter_anchor = {}
        self._last_alert_time = {}
        self._last_tracks   = []
        self._last_crowd    = 0
        self._fps_history = deque(maxlen=30)
        self._last_frame_ts = None
        self._last_occupancy_log = 0.0
        self._running = False

    def start(self, session_notes=None):
        self._db.start_session(notes=session_notes)
        self._running = True

        cap = self._open_camera()
        if cap is None:
            logger.warning("[Pipeline] Could not open camera. Sending placeholder frames.")
            try:
                self._run_placeholder_loop()
            except KeyboardInterrupt:
                pass
            finally:
                self._running = False
                self._db.end_session()
                logger.info("[Pipeline] Stopped.")
            return

        logger.info(f"[Pipeline] Camera opened - {config.FRAME_WIDTH}x{config.FRAME_HEIGHT}")
        logger.info("[Pipeline] Detection running. Press Ctrl+C to stop.")

        frame_idx = 0
        try:
            while self._running and not system_control.is_stop_requested():
                ret, frame = cap.read()
                if not ret:
                    logger.warning("[Pipeline] Camera read failed - retrying...")
                    time.sleep(0.1)
                    continue

                frame = cv2.resize(frame, (config.FRAME_WIDTH, config.FRAME_HEIGHT))

                if frame_idx % config.FRAME_SKIP == 0:
                    self._last_tracks = self._detect_and_track(frame)
                    self._last_crowd  = len(self._last_tracks)
                    self._analyze_behaviours(self._last_tracks, frame)
                    self._maybe_log_occupancy(self._last_crowd)

                annotated = self._draw_overlays(frame.copy(), self._last_tracks, self._last_crowd)
                annotated = self._draw_hud(annotated, frame_idx)
                video_server.update_frame(annotated)

                if config.SHOW_CV2_WINDOW:
                    cv2.imshow("DeepWatch X — Live", annotated)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break

                frame_idx += 1
                self._update_fps()

        except KeyboardInterrupt:
            pass
        finally:
            self._running = False
            cap.release()
            if config.SHOW_CV2_WINDOW:
                cv2.destroyAllWindows()
            self._db.end_session()
            logger.info("[Pipeline] Stopped.")

    def stop(self):
        self._running = False

    def _open_camera(self):
        cap = cv2.VideoCapture(config.WEBCAM_INDEX)
        if not cap.isOpened():
            return None
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  config.FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
        cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)
        return cap

    def _run_placeholder_loop(self):
        while self._running and not system_control.is_stop_requested():
            time.sleep(0.1)

    def _load_model(self):
        try:
            from ultralytics import YOLO
            os.makedirs(config.MODELS_DIR, exist_ok=True)
            model = YOLO(config.YOLO_MODEL_PATH)
            logger.info(f"[Pipeline] Model loaded - {config.YOLO_MODEL_PATH}")
            system_status.set_model_status(loaded=True, model_name=config.YOLO_MODEL_NAME)
            return model
        except Exception as e:
            logger.error(f"[Pipeline] Model load failed: {e}")
            system_status.set_model_status(loaded=False, error=str(e))
            return None

    def _detect_and_track(self, frame):
        if self._model is None:
            return []
        try:
            results = self._model.track(
                frame,
                persist=True,
                tracker="bytetrack.yaml",
                conf=config.YOLO_CONFIDENCE_THRESHOLD,
                classes=[config.YOLO_TARGET_CLASS],
                verbose=False,
                imgsz=640,
            )
        except Exception as e:
            logger.error(f"[Pipeline] Tracking error: {e}")
            return []
        return self._parse_results(results)

    def _parse_results(self, results):
        tracks = []
        if not results or results[0].boxes is None:
            return tracks
        boxes = results[0].boxes
        if boxes.id is None:
            return tracks
        xyxy      = boxes.xyxy.cpu().numpy()
        track_ids = boxes.id.cpu().numpy().astype(int)
        confs     = boxes.conf.cpu().numpy()
        for (x1, y1, x2, y2), tid, conf in zip(xyxy, track_ids, confs):
            cx = int((x1 + x2) / 2)
            cy = int((y1 + y2) / 2)
            tracks.append({
                "track_id": int(tid),
                "x1": int(x1), "y1": int(y1),
                "x2": int(x2), "y2": int(y2),
                "cx": cx, "cy": cy,
                "conf": float(conf),
            })
        return tracks

    def _analyze_behaviours(self, tracks, frame):
        now = time.time()
        for t in tracks:
            self._track_history[t["track_id"]].appendleft((now, t["cx"], t["cy"]))
        active_ids = {t["track_id"] for t in tracks}
        stale = [tid for tid in self._loiter_anchor if tid not in active_ids]
        for tid in stale:
            del self._loiter_anchor[tid]
        for t in tracks:
            self._check_loitering(t, now)
            self._check_running(t, now)
            self._check_intrusion(t, now)
        self._check_crowd(len(tracks), now)

    def _check_loitering(self, track, now):
        tid = track["track_id"]
        cx, cy = track["cx"], track["cy"]
        if tid not in self._loiter_anchor:
            self._loiter_anchor[tid] = (now, cx, cy)
            return
        anchor_time, ax, ay = self._loiter_anchor[tid]
        distance = math.hypot(cx - ax, cy - ay)
        if distance > config.LOITERING_PIXEL_RADIUS:
            self._loiter_anchor[tid] = (now, cx, cy)
            return
        elapsed = now - anchor_time
        if elapsed >= config.LOITERING_TIME_SECONDS:
            msg = f"ID:{tid} loitering - {int(elapsed)}s in same zone"
            self._fire_alert("LOITERING", tid, msg, now)

    def _check_running(self, track, now):
        tid = track["track_id"]
        history = self._track_history[tid]
        if len(history) < 2:
            return
        t_now, cx_now, cy_now = history[0]
        for t_old, cx_old, cy_old in history:
            if t_now - t_old >= 0.5:
                dt = t_now - t_old
                if dt <= 0:
                    return
                dist = math.hypot(cx_now - cx_old, cy_now - cy_old)
                speed = dist / dt
                if speed >= config.RUNNING_SPEED_THRESHOLD:
                    msg = f"ID:{tid} running - speed: {int(speed)}px/s"
                    self._fire_alert("RUNNING", tid, msg, now)
                return

    def _check_crowd(self, count, now):
        if count >= config.CROWD_THRESHOLD:
            msg = f"Crowd alert - {count} persons in frame"
            self._fire_alert("CROWD", None, msg, now)

    def _check_intrusion(self, track, now):
        if not config.RESTRICTED_ZONE_ENABLED:
            return
        zx1, zy1, zx2, zy2 = config.RESTRICTED_ZONE
        tid = track["track_id"]
        cx, cy = track["cx"], track["cy"]
        if zx1 <= cx <= zx2 and zy1 <= cy <= zy2:
            msg = f"ID:{tid} entered restricted zone"
            self._fire_alert("INTRUSION", tid, msg, now)

    def _fire_alert(self, alert_type, track_id, message, now):
        key = (alert_type, str(track_id))
        last = self._last_alert_time.get(key, 0.0)
        if now - last < config.ALERT_COOLDOWN_SECONDS:
            return
        self._last_alert_time[key] = now
        self._db.log_alert(alert_type=alert_type, track_id=track_id, message=message)

    def _maybe_log_occupancy(self, count):
        now = time.time()
        if now - self._last_occupancy_log < config.OCCUPANCY_LOG_INTERVAL_SECONDS:
            return
        self._last_occupancy_log = now
        try:
            self._db.log_occupancy(count)
        except Exception as e:
            logger.error(f"[Pipeline] Occupancy log failed: {e}")

    def _update_fps(self):
        now = time.time()
        if self._last_frame_ts is not None:
            dt = now - self._last_frame_ts
            if dt > 0:
                self._fps_history.append(1.0 / dt)
        self._last_frame_ts = now

    def _get_fps(self):
        if not self._fps_history:
            return 0.0
        return round(sum(self._fps_history) / len(self._fps_history), 1)

    def _draw_overlays(self, frame, tracks, crowd_count):
        now = time.time()

        # --- Pass 1: work out each track's currently active behaviours ---
        track_active = {}
        for t in tracks:
            tid = t["track_id"]
            track_active[tid] = [
                b for b in _BEHAVIOUR_PRIORITY
                if self._is_recently_alerted(b, tid, now)
            ]

        intrusion_ids = [tid for tid, a in track_active.items() if "INTRUSION" in a]
        running_ids   = [tid for tid, a in track_active.items() if "RUNNING" in a]
        loiter_ids    = [tid for tid, a in track_active.items() if "LOITERING" in a]
        crowd_active  = crowd_count >= config.CROWD_THRESHOLD

        # --- Restricted zone: visibly reacts while someone is inside it ---
        if config.RESTRICTED_ZONE_ENABLED:
            zx1, zy1, zx2, zy2 = config.RESTRICTED_ZONE
            if intrusion_ids:
                fill_alpha = _pulse_alpha(now, speed=8.0, low=0.12, high=0.32)
                border_thickness = 3
                zone_label = "RESTRICTED ZONE - INTRUSION"
            else:
                fill_alpha = 0.10
                border_thickness = 2
                zone_label = "RESTRICTED ZONE"
            overlay = frame.copy()
            cv2.rectangle(overlay, (zx1, zy1), (zx2, zy2), CLR_ZONE, -1)
            cv2.addWeighted(overlay, fill_alpha, frame, 1 - fill_alpha, 0, frame)
            cv2.rectangle(frame, (zx1, zy1), (zx2, zy2), CLR_ZONE, border_thickness)
            cv2.putText(frame, zone_label, (zx1 + 4, zy1 + 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, CLR_ZONE, 1, cv2.LINE_AA)

        # --- Unified top alert banner: fires for ANY active alert type,
        # not just crowd, so intrusion/running/loitering all get a clear
        # on-screen announcement instead of only a box colour change ---
        banner_items = []
        if intrusion_ids:
            banner_items.append(("INTRUSION", CLR_BOX_INTRUDE, intrusion_ids))
        if crowd_active:
            banner_items.append(("CROWD", CLR_CROWD, []))
        if running_ids:
            banner_items.append(("RUNNING", CLR_BOX_RUNNING, running_ids))
        if loiter_ids:
            banner_items.append(("LOITERING", CLR_BOX_LOITER, loiter_ids))

        if banner_items:
            _, banner_colour, _ = banner_items[0]  # highest severity present
            alpha = _pulse_alpha(now, speed=6.0, low=0.75, high=1.0)
            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (config.FRAME_WIDTH, 28), banner_colour, -1)
            cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
            parts = []
            for name, _, ids in banner_items:
                if name == "CROWD":
                    parts.append(f"CROWD ({crowd_count})")
                else:
                    parts.append(f"{name} (ID {', '.join(str(i) for i in ids)})")
            cv2.putText(frame, "ALERT: " + "   |   ".join(parts), (8, 19),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, CLR_WHITE, 2, cv2.LINE_AA)

        # --- Pass 2: draw each track as a professional bracket box ---
        for t in tracks:
            tid = t["track_id"]
            x1, y1, x2, y2 = t["x1"], t["y1"], t["x2"], t["y2"]
            cx, cy = t["cx"], t["cy"]
            active = track_active[tid]

            # Highest-severity active behaviour decides the box colour;
            # the label still lists every behaviour currently active.
            colour = _BEHAVIOUR_COLOUR[active[0]] if active else CLR_BOX

            # Subtle tinted fill so the box reads clearly against busy backgrounds
            tint = frame.copy()
            cv2.rectangle(tint, (x1, y1), (x2, y2), colour, -1)
            cv2.addWeighted(tint, 0.12, frame, 0.88, 0, frame)

            _draw_corner_box(frame, x1, y1, x2, y2, colour, thickness=2,
                              corner_len=(x2 - x1) // 4)

            label = f"ID {tid}"
            if active:
                label += "  " + " | ".join(active)
            label += f"  {int(t['conf'] * 100)}%"

            lw, lh = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)[0]
            lx = max(x1, 0)
            ly = max(y1 - lh - 10, 0)
            cv2.rectangle(frame, (lx, ly), (lx + lw + 10, ly + lh + 8), CLR_LABEL_BG, -1)
            cv2.rectangle(frame, (lx, ly), (lx + lw + 10, ly + lh + 8), colour, 1)
            cv2.putText(frame, label, (lx + 5, ly + lh + 3),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, CLR_WHITE, 1, cv2.LINE_AA)
            cv2.circle(frame, (cx, cy), 3, colour, -1)
        return frame

    def _draw_hud(self, frame, frame_idx):
        h, w = frame.shape[:2]
        strip_y = h - 26
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, strip_y), (w, h), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
        fps    = self._get_fps()
        count  = self._last_crowd
        status = "DETECTING" if self._model is not None else "NO MODEL"
        hud_text = (
            f"  DeepWatch X  |  Persons: {count}  |  "
            f"FPS: {fps:.1f}  |  Frame: {frame_idx}  |  {status}"
        )
        cv2.putText(frame, hud_text, (4, h - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, CLR_HUD, 1, cv2.LINE_AA)
        return frame

    def _is_recently_alerted(self, alert_type, track_id, now):
        key = (alert_type, str(track_id))
        last = self._last_alert_time.get(key, 0.0)
        return (now - last) < config.ALERT_COOLDOWN_SECONDS
