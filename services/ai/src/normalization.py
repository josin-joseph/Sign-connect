"""Deterministic translation and scale normalization for hand landmarks."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray


LANDMARK_COUNT = 21
COORDINATE_COUNT = 3
SCALE_LANDMARK_INDEX = 9  # Middle-finger MCP, measured from wrist index 0.
MIN_SCALE = 1e-6


@dataclass(frozen=True)
class NormalizationResult:
    values: NDArray[np.float32] | None
    valid: bool
    reason: str | None = None


def normalize_hand(points: ArrayLike) -> NormalizationResult:
    """Move the wrist to the origin and scale by wrist-to-middle-MCP distance.

    The output is an initial feature representation. It is not rotation
    invariant and should not be treated as a final ISL feature definition.
    """
    array = np.asarray(points, dtype=np.float32)
    if array.shape != (LANDMARK_COUNT, COORDINATE_COUNT):
        return NormalizationResult(
            values=None,
            valid=False,
            reason=f"expected shape (21, 3), received {array.shape}",
        )
    if not np.isfinite(array).all():
        return NormalizationResult(
            values=None,
            valid=False,
            reason="landmarks contain a non-finite coordinate",
        )

    translated = array - array[0]
    scale = float(np.linalg.norm(translated[SCALE_LANDMARK_INDEX]))
    if not np.isfinite(scale) or scale < MIN_SCALE:
        return NormalizationResult(
            values=None,
            valid=False,
            reason="wrist-to-middle-finger MCP scale is too small",
        )

    normalized = translated / scale
    return NormalizationResult(values=normalized.astype(np.float32), valid=True)

