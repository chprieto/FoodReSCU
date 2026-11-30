import json
import platform
import sys
import time

import cv2
import requests

BACKEND_URL = "http://localhost:8000"  # no trailing slash
# None = auto-detect the first camera that actually returns video.
# Or force one: set a number here, or run `python main.py 1`.
CAMERA_INDEX = None
MAX_CAMERA_INDEX = 4  # auto-detect tries 0..4


def open_camera(index: int) -> cv2.VideoCapture:
    # DirectShow is Windows-only; macOS needs AVFoundation, Linux uses V4L2.
    system = platform.system()
    if system == "Windows":
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    elif system == "Darwin":
        cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
    else:
        cap = cv2.VideoCapture(index)
    return cap


def gives_frames(cap: cv2.VideoCapture, attempts: int = 30) -> bool:
    # Cameras often need a moment to warm up, so allow several failed reads.
    for _ in range(attempts):
        ret, frame = cap.read()
        if ret and frame is not None:
            return True
        time.sleep(0.1)
    return False


def find_camera(preferred=None):
    """Returns (capture, index) for a camera that really streams video, else (None, None)."""
    indexes = [preferred] if preferred is not None else range(MAX_CAMERA_INDEX + 1)
    for index in indexes:
        print(f"Trying camera {index}...")
        cap = open_camera(index)
        if cap.isOpened() and gives_frames(cap):
            print(f"Using camera {index}.")
            return cap, index
        cap.release()
    return None, None


def send_pickup(order_id: str, student_id: str):
    url = f"{BACKEND_URL.rstrip('/')}/orders/{order_id}/pickup"
    try:
        res = requests.post(url, json={"student_id": student_id}, timeout=5)
        try:
            body = res.json()
        except ValueError:
            body = {}
        if res.ok:
            print("Success:", body)
        else:
            print(f"Rejected ({res.status_code}):", body.get("detail", res.text))
    except requests.RequestException as exc:
        print("Could not reach backend:", exc)


def main():
    preferred = int(sys.argv[1]) if len(sys.argv) > 1 else CAMERA_INDEX
    cap, _ = find_camera(preferred)
    if cap is None:
        print("Error: Could not get video from any camera.")
        if platform.system() == "Darwin":
            print(
                "On macOS, allow camera access for your terminal/Cursor in "
                "System Settings > Privacy & Security > Camera, then restart it. "
                "If an iPhone is nearby, lock it or turn off Continuity Camera."
            )
        sys.exit(1)

    detector = cv2.QRCodeDetector()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Error: Failed to grab frame.")
                break

            cv2.imshow("Camera Feed", frame)

            data, _, _ = detector.detectAndDecode(frame)
            if data:
                try:
                    payload = json.loads(data)
                    send_pickup(payload["order_id"], payload["student_id"])
                except (json.JSONDecodeError, KeyError, TypeError):
                    print("Invalid QR payload:", data)
                time.sleep(2)

            # Press 'q' to quit
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
