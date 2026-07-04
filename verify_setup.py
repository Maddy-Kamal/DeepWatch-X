# =============================================================
# DeepWatch Lite — Environment Verification Script
# Run this once after setup to confirm everything is installed.
# =============================================================

import sys
import importlib

# ---------- Library Check ----------
REQUIRED_LIBRARIES = {
    "cv2":              "opencv-python",
    "numpy":            "numpy",
    "ultralytics":      "ultralytics",
    "fastapi":          "fastapi",
    "uvicorn":          "uvicorn",
    "streamlit":        "streamlit",
    "PIL":              "Pillow",
    "deep_sort_realtime": "deep-sort-realtime",
}

print("=" * 55)
print("  DeepWatch Lite — Environment Verification")
print("=" * 55)

all_passed = True

print("\n[1] Checking Python version...")
major, minor = sys.version_info[:2]
if major == 3 and minor >= 10:
    print(f"    ✓ Python {major}.{minor} — Correct")
else:
    print(f"    ✗ Python {major}.{minor} — Expected 3.10")
    all_passed = False

print("\n[2] Checking required libraries...")
for module_name, pip_name in REQUIRED_LIBRARIES.items():
    try:
        importlib.import_module(module_name)
        print(f"    ✓ {pip_name}")
    except ImportError:
        print(f"    ✗ {pip_name}  ← NOT INSTALLED")
        all_passed = False

print("\n[3] Checking project folder structure...")
import os
required_folders = ["core", "api", "database", "dashboard", "models", "data", "logs"]
for folder in required_folders:
    if os.path.isdir(folder):
        print(f"    ✓ {folder}/")
    else:
        print(f"    ✗ {folder}/  ← MISSING")
        all_passed = False

print("\n[4] Checking config.py...")
try:
    import config
    print(f"    ✓ config.py loaded")
    print(f"    ✓ YOLO model target: {config.YOLO_MODEL_NAME}")
    print(f"    ✓ Webcam index: {config.WEBCAM_INDEX}")
except Exception as e:
    print(f"    ✗ config.py error: {e}")
    all_passed = False

print("\n[5] Checking webcam access...")
try:
    import cv2
    cap = cv2.VideoCapture(0)
    if cap.isOpened():
        ret, frame = cap.read()
        cap.release()
        if ret:
            print(f"    ✓ Webcam opened and captured a frame successfully")
        else:
            print(f"    ✗ Webcam opened but could not read frame")
            all_passed = False
    else:
        print(f"    ✗ Could not open webcam (index 0)")
        all_passed = False
except Exception as e:
    print(f"    ✗ Webcam check failed: {e}")
    all_passed = False

print("\n" + "=" * 55)
if all_passed:
    print("  ✅ ALL CHECKS PASSED — Ready to build DeepWatch Lite!")
else:
    print("  ❌ SOME CHECKS FAILED — Fix the errors above before continuing.")
print("=" * 55 + "\n")