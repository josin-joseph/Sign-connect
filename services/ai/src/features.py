"""Detector-independent feature contract for Module 4 static recognition."""

from __future__ import annotations

from typing import Any

import numpy as np


FEATURE_VERSION = "hand2x21x3_wrist_scale_v2"
FEATURE_COUNT = 128
_HAND_SIZE = 21 * 3


def packet_to_static_features(packet: dict[str, Any]) -> np.ndarray:
    """Convert one Module 3 packet to stable Left/Right hand slots.

    Each slot contains 21 normalized XYZ points; two presence flags finish the
    vector. Missing or invalid hands use zero coordinates plus a zero flag.
    If two hands have the same handedness category, assign the screen-left and
    screen-right hands to slots in that order; MediaPipe occasionally labels
    both visible hands with the same handedness in static images.
    """
    if packet.get("schema_version") != "1.0":
        raise ValueError("Unsupported Module 3 packet schema_version")
    slots = {"Left": np.zeros(_HAND_SIZE, dtype=np.float32),
             "Right": np.zeros(_HAND_SIZE, dtype=np.float32)}
    presence = {"Left": 0.0, "Right": 0.0}
    valid_hands: list[tuple[str, np.ndarray, float]] = []
    for hand in packet.get("hands", []):
        side = hand.get("handedness")
        if side not in slots:
            continue
        points = hand.get("normalized_landmarks")
        if not hand.get("normalization_valid") or points is None:
            continue
        values = np.asarray(points, dtype=np.float32)
        if values.shape != (21, 3) or not np.isfinite(values).all():
            raise ValueError(f"{side} hand must contain 21 finite normalized XYZ points")
        image_points = np.asarray(hand.get("image_landmarks"), dtype=np.float32)
        if image_points.shape != (21, 3) or not np.isfinite(image_points).all():
            raise ValueError(f"{side} hand must contain 21 finite image landmarks for slot ordering")
        center_x = float(image_points[:, 0].mean())
        valid_hands.append((side, values.reshape(-1), center_x))

    if len(valid_hands) > 2:
        raise ValueError("Static feature contract supports at most two hands")
    if len(valid_hands) == 2 and valid_hands[0][0] == valid_hands[1][0]:
        for slot, (_, values, _) in zip(("Left", "Right"), sorted(valid_hands, key=lambda item: item[2])):
            slots[slot] = values
            presence[slot] = 1.0
    else:
        for side, values, _ in valid_hands:
            if presence[side]:
                raise ValueError(f"Module 3 packet contains duplicate {side} hands")
            slots[side] = values
            presence[side] = 1.0
    vector = np.concatenate((slots["Left"], slots["Right"],
                             np.asarray([presence["Left"], presence["Right"]], dtype=np.float32)))
    if vector.shape != (FEATURE_COUNT,):
        raise AssertionError("Static feature contract length changed")
    return vector
