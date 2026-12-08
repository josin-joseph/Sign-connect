"""MediaPipe-independent landmark packet models and conversion helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from .normalization import normalize_hand


SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class HandPacket:
    handedness: str
    handedness_confidence: float
    image_landmarks: list[list[float]]
    world_landmarks: list[list[float]]
    normalized_landmarks: list[list[float]] | None
    normalization_valid: bool
    normalization_error: str | None


@dataclass(frozen=True)
class LandmarkPacket:
    schema_version: str
    timestamp_ms: int
    frame_width: int
    frame_height: int
    image_coordinates: str
    world_coordinates: str
    mirrored: bool
    hands: list[HandPacket]
    sequences: dict[str, list[dict[str, Any]]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _landmark_values(landmarks: Any) -> list[list[float]]:
    return [[float(point.x), float(point.y), float(point.z)] for point in landmarks]


def make_hand_packet(
    handedness_category: Any,
    image_landmarks: Any,
    world_landmarks: Any,
) -> HandPacket:
    image_values = _landmark_values(image_landmarks)
    world_values = _landmark_values(world_landmarks)
    if len(image_values) != 21 or len(world_values) != 21:
        raise ValueError("MediaPipe hand results must contain 21 image and world points")

    normalized = normalize_hand(image_values)
    return HandPacket(
        handedness=str(handedness_category.category_name).title(),
        handedness_confidence=float(handedness_category.score),
        image_landmarks=image_values,
        world_landmarks=world_values,
        normalized_landmarks=(
            normalized.values.tolist() if normalized.valid and normalized.values is not None else None
        ),
        normalization_valid=normalized.valid,
        normalization_error=normalized.reason,
    )


def sort_hands(hands: list[HandPacket]) -> list[HandPacket]:
    order = {"Left": 0, "Right": 1}
    return sorted(hands, key=lambda hand: (order.get(hand.handedness, 2), hand.handedness))

