"""Open and read the local webcam through OpenCV."""

from __future__ import annotations

import cv2

from .config import Settings


BACKENDS = {
    "DSHOW": cv2.CAP_DSHOW,
    "MSMF": cv2.CAP_MSMF,
    "ANY": cv2.CAP_ANY,
}


def open_camera(settings: Settings) -> cv2.VideoCapture:
    capture = cv2.VideoCapture(
        settings.camera_index,
        BACKENDS[settings.camera_backend],
    )
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(
            f"Unable to open camera index {settings.camera_index} "
            f"using {settings.camera_backend}. Check Windows camera permissions, "
            "close other camera applications, or try another index/backend."
        )

    capture.set(cv2.CAP_PROP_FRAME_WIDTH, settings.frame_width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.frame_height)
    return capture


def read_frame(capture: cv2.VideoCapture) -> tuple[bool, object]:
    """Read a frame and preserve OpenCV's failure signal for the caller."""
    return capture.read()

