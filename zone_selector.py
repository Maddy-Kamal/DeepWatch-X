# =============================================================
# DeepWatch-Pro — zone_selector.py
# Visual tool to pick restricted zone coordinates
# Run: python zone_selector.py
# Click top-left corner, then bottom-right corner of your zone
# Press R to reset | Press Q to quit
# =============================================================

import cv2
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import config

clicks  = []
current = None

def on_mouse(event, x, y, flags, param):
    global clicks, current
    current = (x, y)
    if event == cv2.EVENT_LBUTTONDOWN and len(clicks) < 2:
        clicks.append((x, y))
        if len(clicks) == 2:
            x1 = min(clicks[0][0], clicks[1][0])
            y1 = min(clicks[0][1], clicks[1][1])
            x2 = max(clicks[0][0], clicks[1][0])
            y2 = max(clicks[0][1], clicks[1][1])
            print("\n" + "=" * 55)
            print("  Zone Selected!")
            print(f"  RESTRICTED_ZONE = ({x1}, {y1}, {x2}, {y2})")
            print("  Paste this line into config.py")
            print("=" * 55 + "\n")

def main():
    cap = cv2.VideoCapture(config.WEBCAM_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  config.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)

    win = "Zone Selector | Click 2 corners | R=Reset | Q=Quit"
    cv2.namedWindow(win)
    cv2.setMouseCallback(win, on_mouse)

    print("Click TOP-LEFT corner of your zone, then BOTTOM-RIGHT corner.")
    print("Press R to reset. Press Q to quit.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        display = frame.copy()

        if current:
            cx, cy = current
            cv2.line(display, (cx, 0), (cx, display.shape[0]), (80, 80, 80), 1)
            cv2.line(display, (0, cy), (display.shape[1], cy), (80, 80, 80), 1)

        if len(clicks) >= 1:
            cv2.circle(display, clicks[0], 5, (0, 255, 255), -1)

        if len(clicks) == 2:
            x1 = min(clicks[0][0], clicks[1][0])
            y1 = min(clicks[0][1], clicks[1][1])
            x2 = max(clicks[0][0], clicks[1][0])
            y2 = max(clicks[0][1], clicks[1][1])
            cv2.rectangle(display, (x1, y1), (x2, y2), (255, 0, 255), 2)
            cv2.putText(display, "RESTRICTED ZONE",
                        (x1 + 4, y1 + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 0, 255), 1)

        if len(clicks) == 1 and current:
            x1 = min(clicks[0][0], current[0])
            y1 = min(clicks[0][1], current[1])
            x2 = max(clicks[0][0], current[0])
            y2 = max(clicks[0][1], current[1])
            cv2.rectangle(display, (x1, y1), (x2, y2), (255, 0, 255), 1)

        cv2.putText(display, "Click top-left then bottom-right. R=Reset  Q=Quit",
                    (8, display.shape[0] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (160, 160, 160), 1)

        cv2.imshow(win, display)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("r"):
            clicks.clear()
            print("Reset. Click top-left corner again.")

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()