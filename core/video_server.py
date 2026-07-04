# =============================================================
# DeepWatch-Pro — core/video_server.py
# Module 1: Embedded Live Camera — MJPEG Video Server
# =============================================================
import os
import sys
import time
import threading

import cv2
import numpy as np
from fastapi import FastAPI
from fastapi.responses import StreamingResponse, Response, JSONResponse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


class VideoServer:
    def __init__(self):
        self._lock = threading.Lock()
        self._latest_jpeg = None
        self._last_update_ts = None
        self._frame_count = 0
        self._encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), 80]
        self._placeholder_bytes = self._build_placeholder_jpeg()

    def update_frame(self, frame):
        if frame is None:
            return
        try:
            success, buffer = cv2.imencode(".jpg", frame, self._encode_params)
        except Exception:
            return
        if not success:
            return
        jpeg_bytes = buffer.tobytes()
        with self._lock:
            self._latest_jpeg = jpeg_bytes
            self._last_update_ts = time.time()
            self._frame_count += 1

    def get_latest_jpeg(self):
        with self._lock:
            frame = self._latest_jpeg
        if frame is None:
            return self._placeholder_bytes
        return frame

    def get_frame_age_seconds(self):
        with self._lock:
            last_ts = self._last_update_ts
        if last_ts is None:
            return None
        return round(time.time() - last_ts, 2)

    def get_frame_count(self):
        with self._lock:
            return self._frame_count

    def is_live(self, stale_after_seconds=5):
        age = self.get_frame_age_seconds()
        if age is None:
            return False
        return age <= stale_after_seconds

    @staticmethod
    def _build_placeholder_jpeg():
        width = config.FRAME_WIDTH
        height = config.FRAME_HEIGHT
        canvas = np.zeros((height, width, 3), dtype=np.uint8)
        canvas[:] = (30, 30, 30)
        text = "Waiting for camera..."
        font = cv2.FONT_HERSHEY_SIMPLEX
        text_size = cv2.getTextSize(text, font, 0.7, 2)[0]
        text_x = max((width - text_size[0]) // 2, 10)
        text_y = height // 2
        cv2.putText(canvas, text, (text_x, text_y), font, 0.7, (200, 200, 200), 2, cv2.LINE_AA)
        _, buffer = cv2.imencode(".jpg", canvas)
        return buffer.tobytes()


video_server = VideoServer()

app = FastAPI(title="DeepWatch-Pro Video Server", version="1.0.0")


def _mjpeg_generator():
    boundary = b"--frame"
    min_interval = 1.0 / 30.0
    try:
        while True:
            frame_bytes = video_server.get_latest_jpeg()
            yield (
                boundary + b"\r\n"
                b"Content-Type: image/jpeg\r\n"
                b"Content-Length: " + str(len(frame_bytes)).encode() + b"\r\n\r\n"
                + frame_bytes + b"\r\n"
            )
            time.sleep(min_interval)
    except GeneratorExit:
        return


@app.get("/stream")
def stream():
    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/snapshot")
def snapshot():
    frame_bytes = video_server.get_latest_jpeg()
    return Response(content=frame_bytes, media_type="image/jpeg")


@app.get("/health")
def health():
    age = video_server.get_frame_age_seconds()
    return JSONResponse({
        "live": video_server.is_live(),
        "frame_age_sec": age,
        "frame_count": video_server.get_frame_count(),
        "resolution": f"{config.FRAME_WIDTH}x{config.FRAME_HEIGHT}",
    })


@app.get("/")
def root():
    return {
        "service": "DeepWatch-Pro Video Server",
        "status": "online",
        "stream": "/stream",
        "snapshot": "/snapshot",
        "health": "/health",
    }
