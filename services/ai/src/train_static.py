"""Train and evaluate the static Random Forest baseline from packets or image features."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             classification_report, confusion_matrix, f1_score)
from sklearn.model_selection import train_test_split

from .dataset import load_packet_features, read_manifest
from .features import FEATURE_VERSION


def _load_dataset(path: Path):
    """Load either a signer-split packet CSV or extracted static image NPZ."""
    if path.suffix.lower() == ".npz":
        with np.load(path, allow_pickle=False) as archive:
            X = archive["features"].astype(np.float32)
            y = archive["labels"].astype(str)
            feature_version = str(archive["feature_version"].item())
        if feature_version != FEATURE_VERSION:
            raise ValueError(f"Feature archive version {feature_version!r} does not match {FEATURE_VERSION!r}")
        if X.ndim != 2 or X.shape[1] != 128 or len(y) != len(X):
            raise ValueError("Feature archive must contain matching labels and (N, 128) features")
        indices = np.arange(len(y))
        train_val_idx, test_idx = train_test_split(
            indices, test_size=0.15, random_state=42, stratify=y
        )
        train_idx, val_idx = train_test_split(
            train_val_idx, test_size=(0.15 / 0.85), random_state=43,
            stratify=y[train_val_idx],
        )
        split = np.full(len(y), "", dtype="U10")
        split[train_idx], split[val_idx], split[test_idx] = "train", "validation", "test"
        metadata = {
            "split_protocol": "random_stratified_image_split; source has no signer/session IDs",
            "split_signers": None,
        }
        return X, y, split, metadata

    rows = read_manifest(path)
    X, y, _ = load_packet_features(rows, path)
    split = np.asarray([row["split"].lower() for row in rows])
    split_signers = {
        name: sorted({row["signer_id"] for row in rows if row["split"].lower() == name})
        for name in ("train", "validation", "test")
    }
    return X, y, split, {
        "split_protocol": "signer-disjoint manifest split",
        "split_signers": split_signers,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Signer-split packet CSV or extracted static image NPZ")
    parser.add_argument("--output", type=Path, default=Path("models/static/baseline.joblib"))
    parser.add_argument("--threshold", type=float, default=0.8)
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing model artifact")
    args = parser.parse_args()
    if not 0.0 < args.threshold <= 1.0:
        parser.error("--threshold must be in (0, 1]")
    args.output = args.output.resolve()
    if args.output.exists() and not args.overwrite:
        parser.error(f"Refusing to overwrite {args.output}; pass --overwrite deliberately")
    try:
        X, y, split, dataset_metadata = _load_dataset(args.dataset.resolve())
    except (ValueError, FileNotFoundError, KeyError) as exc:
        parser.error(str(exc))
    train, val, test = split == "train", split == "validation", split == "test"
    if min(int(train.sum()), int(val.sum()), int(test.sum())) == 0:
        parser.error("Manifest must include train, validation, and test rows")
    labels = set(y)
    for name, mask in (("train", train), ("validation", val), ("test", test)):
        absent = labels - set(y[mask])
        if absent:
            parser.error(f"Every split must include every label; {name} is missing {sorted(absent)}")
    model = RandomForestClassifier(n_estimators=300, random_state=42,
                                   class_weight="balanced_subsample", n_jobs=-1)
    model.fit(X[train], y[train])
    # Report validation coverage/selective accuracy for the supplied threshold;
    # use validation results to choose it before a final held-out test run.
    val_prob = model.predict_proba(X[val])
    val_conf = val_prob.max(axis=1)
    val_pred = model.classes_[val_prob.argmax(axis=1)]
    known_mask = val_conf >= args.threshold
    val_coverage = float(known_mask.mean())
    val_selective_accuracy = float((val_pred[known_mask] == y[val][known_mask]).mean()) if known_mask.any() else 0.0
    started = time.perf_counter()
    probabilities = model.predict_proba(X[test])
    latency_ms = (time.perf_counter() - started) * 1000 / int(test.sum())
    test_conf = probabilities.max(axis=1)
    test_pred = model.classes_[probabilities.argmax(axis=1)]
    accepted = test_conf >= args.threshold
    test_metrics = {
        "accuracy": float(accuracy_score(y[test], test_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y[test], test_pred)),
        "macro_f1": float(f1_score(y[test], test_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y[test], test_pred, average="weighted", zero_division=0)),
        "confusion_matrix_labels": model.classes_.tolist(),
        "confusion_matrix": confusion_matrix(y[test], test_pred, labels=model.classes_).tolist(),
        "classification_report": classification_report(y[test], test_pred, zero_division=0, output_dict=True),
        "unknown_threshold": args.threshold,
        "accepted_coverage": float(accepted.mean()),
        "selective_accuracy": float((test_pred[accepted] == y[test][accepted]).mean()) if accepted.any() else 0.0,
        "mean_batch_inference_latency_ms_per_sample": latency_ms,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    version = datetime.now(timezone.utc).strftime("static-%Y%m%dT%H%M%SZ")
    bundle = {"model": model, "feature_version": FEATURE_VERSION,
              "model_version": version, "unknown_threshold": args.threshold,
              "labels": model.classes_.tolist(), "training_data": str(args.dataset.resolve()),
              "split_protocol": dataset_metadata["split_protocol"]}
    joblib.dump(bundle, args.output)
    metrics_path = args.output.with_suffix(".metrics.json")
    metrics_path.write_text(json.dumps({
        "model_version": version, "feature_version": FEATURE_VERSION,
        "train_samples": int(train.sum()), "validation_samples": int(val.sum()),
        "test_samples": int(test.sum()), "validation_coverage": val_coverage,
        "validation_selective_accuracy": val_selective_accuracy,
        "test": test_metrics,
        **dataset_metadata,
    }, indent=2), encoding="utf-8")
    print(json.dumps({"model": str(args.output), "metrics": str(metrics_path), "test": test_metrics}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
