"""Static-sign classifier loading, UNKNOWN rejection, and token stabilization."""

from __future__ import annotations

import time
from collections import Counter, deque
from pathlib import Path
from typing import Any

import numpy as np

from .features import FEATURE_COUNT, FEATURE_VERSION


class StaticPredictor:
    def __init__(self, artifact_path: Path, threshold: float | None = None) -> None:
        if threshold is not None and not 0.0 < threshold <= 1.0:
            raise ValueError("Unknown threshold must be in (0, 1]")
        import joblib

        bundle = joblib.load(artifact_path)
        if bundle.get("feature_version") != FEATURE_VERSION:
            raise ValueError("Model feature version does not match this service")
        self._model = bundle["model"]
        self.model_version = bundle["model_version"]
        self.threshold = float(bundle["unknown_threshold"] if threshold is None else threshold)

    def predict(self, features: list[float], timestamp_ms: int) -> dict[str, Any]:
        vector = np.asarray(features, dtype=np.float32)
        if vector.shape != (FEATURE_COUNT,) or not np.isfinite(vector).all():
            raise ValueError(f"features must contain {FEATURE_COUNT} finite values")
        started = time.perf_counter()
        probabilities = self._model.predict_proba(vector.reshape(1, -1))[0]
        index = int(np.argmax(probabilities))
        confidence = float(probabilities[index])
        known = confidence >= self.threshold
        return {
            "label": str(self._model.classes_[index]) if known else "UNKNOWN",
            "confidence": confidence,
            "is_known": known,
            "timestamp_ms": timestamp_ms,
            "model_version": self.model_version,
            "inference_latency_ms": (time.perf_counter() - started) * 1000.0,
        }


class PredictionStabilizer:
    """Require a majority in a short window and suppress repeated output tokens."""

    def __init__(self, window_size: int = 5, required_votes: int = 3, debounce_ms: int = 800) -> None:
        if window_size < 1 or not 1 <= required_votes <= window_size or debounce_ms < 0:
            raise ValueError("Invalid smoothing window or debounce interval")
        self._window: deque[dict[str, Any]] = deque(maxlen=window_size)
        self._required_votes = required_votes
        self._debounce_ms = debounce_ms
        self._last_emitted: tuple[str, int] | None = None

    def update(self, prediction: dict[str, Any]) -> dict[str, Any] | None:
        if prediction["label"] == "UNKNOWN" or not prediction["is_known"]:
            self._window.clear()
            return None
        self._window.append(prediction)
        counts = Counter(item["label"] for item in self._window)
        label, votes = counts.most_common(1)[0]
        if votes < self._required_votes:
            return None
        consensus = [item for item in self._window if item["label"] == label]
        confidence = float(np.mean([item["confidence"] for item in consensus]))
        timestamp = int(prediction["timestamp_ms"])
        if self._last_emitted and self._last_emitted[0] == label:
            if timestamp - self._last_emitted[1] < self._debounce_ms:
                return None
        self._last_emitted = (label, timestamp)
        return {**prediction, "label": label, "confidence": confidence, "is_known": True}
