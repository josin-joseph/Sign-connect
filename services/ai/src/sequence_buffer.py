"""Bounded in-memory normalized landmark sequence storage."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from .landmarks import HandPacket


class SequenceBuffer:
    def __init__(self, max_length: int = 30) -> None:
        if max_length <= 0:
            raise ValueError("max_length must be greater than zero")
        self._max_length = max_length
        self._by_handedness: dict[str, deque[dict[str, Any]]] = defaultdict(
            lambda: deque(maxlen=self._max_length)
        )

    def append(self, timestamp_ms: int, hands: list[HandPacket]) -> None:
        for hand in hands:
            if not hand.normalization_valid or hand.normalized_landmarks is None:
                continue
            self._by_handedness[hand.handedness].append(
                {
                    "timestamp_ms": timestamp_ms,
                    "landmarks": hand.normalized_landmarks,
                }
            )

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        return {
            label: list(frames)
            for label, frames in sorted(self._by_handedness.items())
        }

