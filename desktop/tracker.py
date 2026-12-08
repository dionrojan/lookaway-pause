"""Webcam capture and MediaPipe FaceLandmarker head-pose tracking."""

from pathlib import Path
import sys
import time

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
MODEL_PATH = BASE_DIR / "face_landmarker.task"


class FaceTracker:
    """Wraps OpenCV VideoCapture and MediaPipe FaceLandmarker."""

    def __init__(self, camera_index: int = 0, model_path: Path = MODEL_PATH):
        if not model_path.exists():
            raise FileNotFoundError(f"Missing model file: {model_path}")

        base_options = python.BaseOptions(model_asset_path=str(model_path))
        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=0.35,
            min_face_presence_confidence=0.35,
            output_facial_transformation_matrixes=True,
        )
        self.detector = vision.FaceLandmarker.create_from_options(options)
        self.cap = cv2.VideoCapture(camera_index)
        if not self.cap.isOpened():
            self.detector.close()
            raise RuntimeError("Could not open webcam.")

    def read_gaze(
        self,
        max_pitch: float,
        max_yaw: float,
        show_preview: bool = True,
    ):
        """Read one frame and return (looking, pitch, yaw, rgb_frame, landmarks).

        Returns None if reading from the webcam failed.
        """
        ret, frame = self.cap.read()
        if not ret:
            return None

        # Mirror horizontally so preview feels natural (matches extension)
        rgb_frame = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        timestamp_ms = int(time.monotonic() * 1000)
        result = self.detector.detect_for_video(mp_image, timestamp_ms)

        looking = False
        pitch, yaw = 0.0, 0.0
        landmarks = None
        if result.face_landmarks and result.facial_transformation_matrixes:
            landmarks = result.face_landmarks[0]
            matrix = result.facial_transformation_matrixes[0]
            angles, _, _, _, _, _ = cv2.RQDecomp3x3(matrix[:3, :3])
            pitch, yaw = angles[0], angles[1]
            looking = abs(pitch) < max_pitch and abs(yaw) < max_yaw

        return looking, pitch, yaw, (rgb_frame if show_preview else None), landmarks

    @staticmethod
    def draw_landmarks(rgb_frame, landmarks, color_rgb=(29, 193, 40)):
        """Draw subtle face landmark dots onto an RGB preview frame."""
        if rgb_frame is None or not landmarks:
            return rgb_frame

        out = rgb_frame.copy()
        h, w, _ = out.shape
        for pt in landmarks[::4]:
            cx = int(pt.x * w)
            cy = int(pt.y * h)
            if 0 <= cx < w and 0 <= cy < h:
                cv2.circle(out, (cx, cy), 2, color_rgb, -1, lineType=cv2.LINE_AA)
        return out

    def close(self) -> None:
        """Release webcam and MediaPipe resources."""
        self.detector.close()
        self.cap.release()
