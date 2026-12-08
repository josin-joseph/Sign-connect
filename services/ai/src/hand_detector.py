"""MediaPipe Tasks hand detector and asynchronous result conversion."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp

from .config import Settings
from .landmarks import SCHEMA_VERSION, LandmarkPacket, make_hand_packet, sort_hands
from .sequence_buffer import SequenceBuffer


@dataclass(frozen=True)
class InferenceFrame:
    timestamp_ms: int
    submitted_ns: int
    frame: Any
    packet: LandmarkPacket
    inference_latency_ms: float


class HandDetector:
    """Submit frames asynchronously and keep callback output frame-aligned."""

    def __init__(self, model_path: Path, settings: Settings) -> None:
        if not model_path.is_file():
            raise FileNotFoundError(
                f"Hand Landmarker model not found: {model_path}\n"
                "Download the official .task model and place it at this path, "
                "or set ISL_HAND_MODEL_PATH."
            )

        self._settings = settings
        self._lock = threading.Lock()
        self._pending: OrderedDict[int, tuple[Any, int]] = OrderedDict()
        self._latest: InferenceFrame | None = None
        self._dropped_callback_frames = 0
        self._sequence_buffer = SequenceBuffer(settings.sequence_length)
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.LIVE_STREAM,
            num_hands=settings.max_hands,
            min_hand_detection_confidence=settings.min_hand_detection_confidence,
            min_hand_presence_confidence=settings.min_hand_presence_confidence,
            min_tracking_confidence=settings.min_tracking_confidence,
            result_callback=self._on_result,
        )
        self._task = mp.tasks.vision.HandLandmarker.create_from_options(options)

    def submit(self, frame: Any, timestamp_ms: int, submitted_ns: int) -> None:
        with self._lock:
            self._pending[timestamp_ms] = (frame.copy(), submitted_ns)
            while len(self._pending) > self._settings.max_pending_frames:
                self._pending.popitem(last=False)
                self._dropped_callback_frames += 1

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        try:
            self._task.detect_async(mp_image, timestamp_ms)
        except Exception:
            with self._lock:
                self._pending.pop(timestamp_ms, None)
            raise

    def _on_result(self, result: Any, _output_image: Any, timestamp_ms: int) -> None:
        callback_ns = time.perf_counter_ns()
        with self._lock:
            source = self._pending.pop(timestamp_ms, None)
            if source is None:
                self._dropped_callback_frames += 1
                return
            frame, submitted_ns = source

        hands = []
        for index, image_landmarks in enumerate(result.hand_landmarks):
            if index >= len(result.handedness) or index >= len(result.hand_world_landmarks):
                continue
            categories = result.handedness[index]
            if not categories:
                continue
            hands.append(
                make_hand_packet(
                    categories[0], image_landmarks, result.hand_world_landmarks[index]
                )
            )
        hands = sort_hands(hands)
        self._sequence_buffer.append(timestamp_ms, hands)
        height, width = frame.shape[:2]
        packet = LandmarkPacket(
            schema_version=SCHEMA_VERSION,
            timestamp_ms=timestamp_ms,
            frame_width=width,
            frame_height=height,
            image_coordinates="normalized_image_xyz",
            world_coordinates="hand_centered_world_xyz_meters",
            mirrored=False,
            hands=hands,
            sequences=self._sequence_buffer.snapshot(),
        )
        inference_frame = InferenceFrame(
            timestamp_ms=timestamp_ms,
            submitted_ns=submitted_ns,
            frame=frame,
            packet=packet,
            inference_latency_ms=(callback_ns - submitted_ns) / 1_000_000,
        )
        with self._lock:
            if self._latest is None or timestamp_ms >= self._latest.timestamp_ms:
                self._latest = inference_frame

    def latest(self) -> tuple[InferenceFrame | None, int]:
        with self._lock:
            return self._latest, self._dropped_callback_frames

    def close(self) -> None:
        self._task.close()

