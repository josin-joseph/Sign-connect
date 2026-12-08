"""Extract Module 3-compatible static hand features from labeled image folders."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

from .config import get_hand_model_path, Settings
from .features import FEATURE_VERSION, packet_to_static_features
from .landmarks import SCHEMA_VERSION, make_hand_packet, sort_hands


LOGGER = logging.getLogger("isl_connect.ai.dataset")
EXPECTED_LABELS = {*(str(number) for number in range(1, 10)), *"ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


def _extract_one(
    detector: mp.tasks.vision.HandLandmarker, image_path: Path
) -> tuple[np.ndarray | None, int, str | None, bool]:
    frame = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if frame is None:
        return None, 0, "image could not be decoded by OpenCV", False
    height, width = frame.shape[:2]
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    hands = []
    for index, points in enumerate(result.hand_landmarks):
        if index >= len(result.handedness) or index >= len(result.hand_world_landmarks):
            continue
        if not result.handedness[index]:
            continue
        hands.append(make_hand_packet(
            result.handedness[index][0], points, result.hand_world_landmarks[index]
        ))
    hands = sort_hands(hands)
    categories = [hand.handedness for hand in hands]
    used_screen_order_fallback = len(categories) == 2 and categories[0] == categories[1]
    if not hands:
        return None, 0, "MediaPipe did not detect a hand", False
    packet = {
        "schema_version": SCHEMA_VERSION,
        "timestamp_ms": 0,
        "frame_width": width,
        "frame_height": height,
        "hands": [asdict(hand) for hand in hands],
    }
    try:
        features = packet_to_static_features(packet)
    except ValueError as exc:
        return None, len(hands), str(exc), used_screen_order_fallback
    return features, len(hands), None, used_screen_order_fallback


def extract_dataset(
    image_root: Path,
    output_path: Path,
    model_path: Path,
    max_images_per_class: int | None = None,
    min_detection_confidence: float = 0.25,
) -> dict:
    if not image_root.is_dir():
        raise FileNotFoundError(f"Image dataset directory not found: {image_root}")
    if not model_path.is_file():
        raise FileNotFoundError(f"Hand Landmarker model not found: {model_path}")
    class_dirs = sorted((path for path in image_root.iterdir() if path.is_dir()), key=lambda p: p.name)
    labels = {path.name for path in class_dirs}
    if labels != EXPECTED_LABELS:
        missing, extra = sorted(EXPECTED_LABELS-labels), sorted(labels-EXPECTED_LABELS)
        raise ValueError(f"Expected class folders 1-9 and A-Z; missing={missing}, extra={extra}")

    features: list[np.ndarray] = []
    sample_labels: list[str] = []
    source_files: list[str] = []
    failures: list[dict[str, str]] = []
    seen_hashes: dict[str, tuple[str, str]] = {}
    counts: Counter[str] = Counter()
    hand_counts: Counter[str] = Counter()
    duplicate_count = 0
    screen_order_fallback_count = 0
    settings = Settings()
    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_hands=settings.max_hands,
        min_hand_detection_confidence=min_detection_confidence,
        min_hand_presence_confidence=min_detection_confidence,
        min_tracking_confidence=min_detection_confidence,
    )
    with mp.tasks.vision.HandLandmarker.create_from_options(options) as detector:
        for class_dir in class_dirs:
            before_valid = len(features)
            before_failures = len(failures)
            before_duplicates = duplicate_count
            before_screen_fallbacks = screen_order_fallback_count
            candidates = sorted(
                (path for path in class_dir.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS),
                key=lambda p: str(p).casefold(),
            )
            if max_images_per_class is not None:
                candidates = candidates[:max_images_per_class]
            if not candidates:
                raise ValueError(f"Class folder has no supported images: {class_dir}")
            for image_path in candidates:
                relative_path = image_path.relative_to(image_root).as_posix()
                digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
                previous = seen_hashes.get(digest)
                if previous:
                    if previous[0] != class_dir.name:
                        raise ValueError(
                            f"Identical image bytes have conflicting labels: {previous[1]} and {relative_path}"
                        )
                    duplicate_count += 1
                    continue
                seen_hashes[digest] = (class_dir.name, relative_path)
                try:
                    vector, hand_count, error, used_screen_order_fallback = _extract_one(detector, image_path)
                    screen_order_fallback_count += int(used_screen_order_fallback)
                except Exception as exc:
                    vector, hand_count, error, used_screen_order_fallback = None, 0, f"{type(exc).__name__}: {exc}", False
                if vector is None:
                    failures.append({"source_file": relative_path, "label": class_dir.name, "error": error or "unknown"})
                    continue
                features.append(vector)
                sample_labels.append(class_dir.name)
                source_files.append(relative_path)
                counts[class_dir.name] += 1
                hand_counts[str(hand_count)] += 1
            LOGGER.info(
                "Class %s: %d images extracted, %d failed, %d exact duplicates skipped",
                class_dir.name,
                len(features) - before_valid,
                len(failures) - before_failures,
                duplicate_count - before_duplicates,
            )

    if not features:
        raise RuntimeError("No valid hand features were extracted")
    matrix = np.stack(features).astype(np.float32)
    label_array = np.asarray(sample_labels, dtype="U1")
    path_array = np.asarray(source_files, dtype=str)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        features=matrix,
        labels=label_array,
        source_files=path_array,
        feature_version=np.asarray(FEATURE_VERSION),
    )
    metadata = {
        "feature_version": FEATURE_VERSION,
        "module3_schema_version": SCHEMA_VERSION,
        "input_directory": str(image_root.resolve()),
        "model_path": str(model_path.resolve()),
        "min_detection_confidence": min_detection_confidence,
        "sample_count": len(features),
        "unique_image_count": len(features) + len(failures),
        "duplicate_images_skipped": duplicate_count,
        "same_handedness_two_hand_samples": screen_order_fallback_count,
        "failed_images": len(failures),
        "hand_detection_rate": len(features) / max(1, len(features) + len(failures)),
        "class_counts": dict(sorted(counts.items())),
        "hand_count_distribution": dict(sorted(hand_counts.items())),
        "failures": failures,
        "split_protocol": "not assigned; dataset has no signer/session metadata",
    }
    metadata_path = output_path.with_suffix(".metadata.json")
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=Path("data/raw/prathumarikeri_isl"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/prathumarikeri_static_features.npz"))
    parser.add_argument("--model", type=Path, default=get_hand_model_path())
    parser.add_argument("--max-images-per-class", type=int, help="Small preview run; omit to extract all images")
    parser.add_argument("--min-detection-confidence", type=float, default=0.25)
    parser.add_argument("--overwrite", action="store_true", help="Replace existing feature and metadata files")
    args = parser.parse_args()
    if args.max_images_per_class is not None and args.max_images_per_class <= 0:
        parser.error("--max-images-per-class must be positive")
    if not 0.0 < args.min_detection_confidence <= 1.0:
        parser.error("--min-detection-confidence must be in (0, 1]")
    if args.output.exists() and not args.overwrite:
        parser.error(f"Refusing to overwrite {args.output}; pass --overwrite deliberately")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        metadata = extract_dataset(
            args.images.resolve(), args.output.resolve(), args.model.resolve(),
            args.max_images_per_class, args.min_detection_confidence,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        LOGGER.error("%s", exc)
        return 1
    print(json.dumps({key: metadata[key] for key in ("sample_count", "unique_image_count", "duplicate_images_skipped", "same_handedness_two_hand_samples", "failed_images", "hand_detection_rate")}, indent=2))
    print(f"Features: {args.output.resolve()}")
    print(f"Metadata: {args.output.resolve().with_suffix('.metadata.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
