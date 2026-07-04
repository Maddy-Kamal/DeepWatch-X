# =============================================================
# DeepWatch-Pro — config.py
# Central configuration — every module imports from here
# =============================================================

import os

# --- Project Paths ---
BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR    = os.path.join(BASE_DIR, "models")
DATA_DIR      = os.path.join(BASE_DIR, "data")
LOGS_DIR      = os.path.join(BASE_DIR, "logs")
DATABASE_PATH = os.path.join(BASE_DIR, "database", "deepwatch.db")

# --- YOLOv8 Model ---
YOLO_MODEL_NAME           = "yolov8n.pt"
YOLO_MODEL_PATH           = os.path.join(MODELS_DIR, YOLO_MODEL_NAME)
YOLO_CONFIDENCE_THRESHOLD = 0.5
YOLO_TARGET_CLASS         = 0             # 0 = person in COCO dataset

# --- Video Settings ---
WEBCAM_INDEX  = 0
FRAME_WIDTH   = 640
FRAME_HEIGHT  = 480
FRAME_SKIP    = 2                         # run AI every 2nd frame

# --- Alert Settings ---
CROWD_THRESHOLD        = 5
ALERT_COOLDOWN_SECONDS = 10

# --- Behavior Analysis ---
LOITERING_TIME_SECONDS  = 8
LOITERING_PIXEL_RADIUS  = 100
RUNNING_SPEED_THRESHOLD = 80

# --- Restricted Zone ---
RESTRICTED_ZONE_ENABLED = True
RESTRICTED_ZONE         = (420, 40, 620, 440)

# --- Occupancy Trend ---
OCCUPANCY_LOG_INTERVAL_SECONDS = 5

# --- Video Streaming Server ---
VIDEO_SERVER_HOST = "127.0.0.1"
VIDEO_SERVER_PORT = 8089
SHOW_CV2_WINDOW   = False

# --- API Settings ---
API_HOST = "127.0.0.1"
API_PORT = 8000

# --- Dashboard Settings ---
DASHBOARD_PORT           = 8501
REFRESH_INTERVAL_SECONDS = 2
