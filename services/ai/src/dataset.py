"""Manifest validation and signer-disjoint static dataset loading."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np

from .features import FEATURE_VERSION, packet_to_static_features


REQUIRED_COLUMNS = {"sample_id", "signer_id", "session_id", "label", "source_file", "split"}
SPLITS = {"train", "validation", "test"}


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Manifest is missing columns: {', '.join(sorted(missing))}")
        rows = list(reader)
    if not rows:
        raise ValueError("Manifest has no samples")
    ids: set[str] = set()
    signer_splits: dict[str, set[str]] = {}
    for row in rows:
        if not all(row.get(name, "").strip() for name in REQUIRED_COLUMNS):
            raise ValueError("Manifest rows must not contain blank required fields")
        if row["sample_id"] in ids:
            raise ValueError(f"Duplicate sample_id: {row['sample_id']}")
        ids.add(row["sample_id"])
        split = row["split"].lower()
        if split not in SPLITS:
            raise ValueError(f"Unknown split {split!r}; expected train, validation, or test")
        signer_splits.setdefault(row["signer_id"], set()).add(split)
    leaked = [signer for signer, groups in signer_splits.items() if len(groups) > 1]
    if leaked:
        raise ValueError("Signer leakage across splits: " + ", ".join(sorted(leaked)))
    return rows


def load_packet_features(rows: list[dict[str, str]], manifest_path: Path) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]]]:
    features, labels, metadata = [], [], []
    for row in rows:
        source = (manifest_path.parent / row["source_file"]).resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Packet file for {row['sample_id']} not found: {source}")
        packet = json.loads(source.read_text(encoding="utf-8"))
        features.append(packet_to_static_features(packet))
        labels.append(row["label"].strip().upper())
        metadata.append({key: row[key] for key in ("sample_id", "signer_id", "session_id", "split")})
    return np.stack(features), np.asarray(labels), metadata


def write_split_manifest(rows: list[dict[str, str]], output: Path) -> None:
    """Write a deterministic signer-level split; fail if a label lacks coverage."""
    from sklearn.model_selection import GroupShuffleSplit

    required = REQUIRED_COLUMNS - {"split"}
    if not rows or required - set(rows[0]):
        missing = required - set(rows[0] if rows else [])
        raise ValueError("Input manifest is empty or missing columns: " + ", ".join(sorted(missing)))
    labels = np.asarray([row["label"].strip().upper() for row in rows])
    groups = np.asarray([row["signer_id"] for row in rows])
    if len(set(groups)) < 3:
        raise ValueError("At least three distinct signers are required for train/validation/test")
    first = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    trainval_idx, test_idx = next(first.split(np.zeros(len(rows)), labels, groups))
    second = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=43)
    tr_idx, val_rel = next(second.split(np.zeros(len(trainval_idx)), labels[trainval_idx], groups[trainval_idx]))
    train_idx, val_idx = trainval_idx[tr_idx], trainval_idx[val_rel]
    assignment = {i: "train" for i in train_idx}
    assignment.update({i: "validation" for i in val_idx})
    assignment.update({i: "test" for i in test_idx})
    all_labels = set(labels)
    for name, indices in (("train", train_idx), ("validation", val_idx), ("test", test_idx)):
        missing = all_labels - set(labels[indices])
        if missing:
            raise ValueError(f"Cannot split so every label appears in {name}; collect more signer examples")
    fields = [*rows[0], "split"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for index, row in enumerate(rows):
            writer.writerow({**row, "split": assignment[index]})


def feature_version() -> str:
    return FEATURE_VERSION
