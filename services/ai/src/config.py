"""Environment-backed settings for the standalone AI prototype."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = AI_ROOT.parents[1]


def _positive_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, received {raw_value!r}") from exc
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def _camera_index() -> int:
    raw_value = os.getenv("ISL_CAMERA_INDEX", "0")
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(
            f"ISL_CAMERA_INDEX must be an integer, received {raw_value!r}"
        ) from exc
    if value < 0:
        raise ValueError("ISL_CAMERA_INDEX cannot be negative")
    return value


@dataclass(frozen=True)
class Settings:
    camera_index: int = 0
    frame_width: int = 1280
    frame_height: int = 720
    camera_backend: str = "DSHOW"
    max_hands: int = 2
    sequence_length: int = 30
    max_pending_frames: int = 64
    min_hand_detection_confidence: float = 0.5
    min_hand_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5

    @classmethod
    def from_environment(cls) -> "Settings":
        backend = os.getenv("ISL_CAMERA_BACKEND", "DSHOW").upper()
        if backend not in {"DSHOW", "MSMF", "ANY"}:
            raise ValueError("ISL_CAMERA_BACKEND must be DSHOW, MSMF, or ANY")
        return cls(
            camera_index=_camera_index(),
            frame_width=_positive_int("ISL_FRAME_WIDTH", 1280),
            frame_height=_positive_int("ISL_FRAME_HEIGHT", 720),
            camera_backend=backend,
            sequence_length=_positive_int("ISL_SEQUENCE_LENGTH", 30),
            max_pending_frames=_positive_int("ISL_MAX_PENDING_FRAMES", 64),
        )


def get_hand_model_path() -> Path:
    configured_path = os.getenv("ISL_HAND_MODEL_PATH")
    if configured_path:
        model_path = Path(configured_path).expanduser()
        if not model_path.is_absolute():
            model_path = REPOSITORY_ROOT / model_path
        return model_path.resolve()
    return AI_ROOT / "models" / "hand" / "hand_landmarker.task"

