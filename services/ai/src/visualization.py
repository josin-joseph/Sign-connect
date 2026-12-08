"""Draw hand landmarks and live performance labels."""

from __future__ import annotations

from typing import Any

import cv2

from .landmarks import HandPacket


CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (0, 9), (9, 10), (10, 11), (11, 12),
    (0, 13), (13, 14), (14, 15), (15, 16),
    (0, 17), (17, 18), (18, 19), (19, 20),
)
COLORS = {"Left": (255, 170, 40), "Right": (70, 220, 120)}


def draw_hand(frame: Any, hand: HandPacket) -> None:
    height, width = frame.shape[:2]
    color = COLORS.get(hand.handedness, (240, 240, 240))
    points = [
        (round(point[0] * width), round(point[1] * height))
        for point in hand.image_landmarks
    ]
    for start, end in CONNECTIONS:
        cv2.line(frame, points[start], points[end], color, 2, cv2.LINE_AA)
    for point in points:
        cv2.circle(frame, point, 4, (250, 250, 250), -1, cv2.LINE_AA)


def draw_hud(
    frame: Any,
    *,
    capture_fps: float,
    inference_latency_ms: float,
    result_age_ms: float,
    dropped_frames: int,
    hand_count: int,
) -> None:
    lines = (
        f"Hands: {hand_count}",
        f"Capture FPS: {capture_fps:.1f}",
        f"Inference latency: {inference_latency_ms:.1f} ms",
        f"Result age: {result_age_ms:.1f} ms | Missing/evicted results: {dropped_frames}",
    )
    for index, line in enumerate(lines):
        y = 26 + index * 25
        cv2.putText(frame, line, (14, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (10, 10, 10), 4, cv2.LINE_AA)
        cv2.putText(frame, line, (14, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 255, 255), 1, cv2.LINE_AA)

