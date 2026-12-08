"""Capture-rate measurement over a rolling time window."""

from __future__ import annotations

from collections import deque


class CaptureRate:
    def __init__(self, window_seconds: float = 2.0) -> None:
        self._window_seconds = window_seconds
        self._timestamps: deque[float] = deque()

    def tick(self, now_seconds: float) -> float:
        self._timestamps.append(now_seconds)
        cutoff = now_seconds - self._window_seconds
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()
        if len(self._timestamps) < 2:
            return 0.0
        elapsed = self._timestamps[-1] - self._timestamps[0]
        return (len(self._timestamps) - 1) / elapsed if elapsed > 0 else 0.0

