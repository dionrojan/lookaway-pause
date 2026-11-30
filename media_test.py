import subprocess
import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# --- Settings you can tune ---
AWAY_DELAY = 1.0       # Seconds looking away before pausing
MAX_PITCH_DOWN = 15.0  # Degrees tilted down/up before counting as "away"
MAX_YAW_TURN = 25.0    # Degrees turned left/right before counting as "away"


def run_playerctl(*args):
    result = subprocess.run(
        ["playerctl", *args],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def is_looking_at_screen(result):
    # If no face is detected at all, you're looking away
    if not result.face_landmarks or not result.facial_transformation_matrixes:
        return False, 0.0, 0.0

    matrix = result.facial_transformation_matrixes[0]
    angles, _, _, _, _, _ = cv2.RQDecomp3x3(matrix[:3, :3])
    pitch, yaw = angles[0], angles[1]

    # Check if head is within comfortable viewing angles
    looking = abs(pitch) < MAX_PITCH_DOWN and abs(yaw) < MAX_YAW_TURN
    return looking, pitch, yaw


# 1. Setup MediaPipe
base_options = python.BaseOptions(model_asset_path="face_landmarker.task")
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
    output_facial_transformation_matrixes=True,
)
detector = vision.FaceLandmarker.create_from_options(options)

# 2. Setup Webcam
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Error: Could not open webcam.")
    exit()

# 3. State variables (the "Brain")
away_start = None
paused_by_me = False

while True:
    ret, frame = cap.read()
    if not ret:
        break

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    timestamp_ms = int(time.monotonic() * 1000)
    result = detector.detect_for_video(mp_image, timestamp_ms)

    looking, pitch, yaw = is_looking_at_screen(result)

    if looking:
        away_start = None  # Reset timer
        if paused_by_me:
            run_playerctl("play")
            paused_by_me = False
        label = f"Watching (P:{pitch:.0f} Y:{yaw:.0f})"
        color = (0, 255, 0)
    else:
        if away_start is None:
            away_start = time.monotonic()  # Start the stopwatch
        elif not paused_by_me and (time.monotonic() - away_start >= AWAY_DELAY):
            if run_playerctl("status") == "Playing":
                run_playerctl("pause")
                run_playerctl("position", "2-")
                paused_by_me = True
        label = f"Away (P:{pitch:.0f} Y:{yaw:.0f})"
        color = (0, 0, 255)

    cv2.putText(frame, label, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
    cv2.imshow("LookAway Pause", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break
    try:
        if cv2.getWindowProperty("LookAway Pause", cv2.WND_PROP_VISIBLE) < 1:
            break
    except cv2.error:
        break


detector.close()
cap.release()
cv2.destroyAllWindows()
