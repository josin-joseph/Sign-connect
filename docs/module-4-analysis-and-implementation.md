# Module 4 Analysis and Implementation

## Purpose and current state

The Module 4 guide defines a recognition engine between Module 3 landmark sensing and Module 5 sign-to-text processing. It asks for static recognition first, a later sequence model for motion signs, signer-disjoint evaluation, an UNKNOWN result for uncertain predictions, and a small inference API independent from Django. It also emphasizes that labels and dataset terms need ISL review and permission.

The repository already had a Module 3 webcam process producing versioned packets with normalized 21-point hand landmarks. The static-sign foundation consumes those packets without importing the camera stack. Two character image datasets have since been placed under `services/ai/data/raw/` and audited. They cover 1-9 and A-Z, but have no signer/session metadata and Kaggle's license pages still need checking before redistribution. No trained classifier is shipped.

## Implemented

- Canonical 128-value static feature contract: Left and Right hand slots (21 normalized XYZ points each) and two presence flags. Missing/invalid hands have zero coordinates and an absent flag; detector output order is not used.
- Manifest parsing and signer-disjoint train/validation/test splits. The splitter refuses fewer than three signers or labels missing from any split. It uses deterministic group shuffling, then requires a human to inspect the split and collect more data if class coverage is insufficient.
- Random Forest baseline training with accuracy, balanced accuracy, macro/weighted F1, per-class report, confusion matrix, validation/test coverage and selective accuracy at a supplied UNKNOWN threshold, plus mean batch inference time.
- Model artifacts store feature version, model version, labels, training manifest path, and threshold. Existing artifacts are protected from accidental overwrite.
- A FastAPI inference service with a model health check, strict feature version and vector length validation, UNKNOWN rejection, model version, and inference latency. No artifact installed means HTTP 503 for predictions.
- An image-to-landmark extractor that runs the same MediaPipe hand model used by Module 3 and writes compact `.npz` feature arrays plus an extraction metadata report.
- A local Random Forest baseline trained from the extracted Prathum image features. The image-only random test split reached 99.91% accuracy, 99.91% balanced accuracy, and 99.91% macro F1; this is a dataset-specific smoke result, not evidence of unseen-signer accuracy.
- A temporal vote/debounce helper for the eventual Module 5 token boundary. It is not yet wired to the inference API or browser.
- Pinned training/API dependencies, manifest template, documentation, and ignore rules for private datasets and generated model artifacts.

## Guide review and implementation choices

1. **Static and motion signs require different inputs.** The first path uses a single normalized hand snapshot and intentionally covers only static or near-static signs. Temporal LSTM/GRU work is deferred until recording boundaries, signer counts, frame sampling, missing-hand handling, sequence lengths, and evaluation data are defined.
2. **A confidence number is not proof of correctness.** Random Forest `predict_proba` values are not guaranteed to be calibrated. The default threshold of 0.8 is only a starting value. Select it using signer-held-out validation data and report both coverage and selective accuracy; preserve a separate untouched test set.
3. **Random splits leak signer identity.** The generator groups by signer, not by individual frame. It errors if the vocabulary cannot appear in all three splits. This requires several signers to perform each class and can surface a real data-collection gap instead of hiding it.
4. **The Module 3 packet contract already has normalization.** Module 4 preserves that normalization function as the single source of truth. Its current wrist-origin/palm-scale feature does not remove rotation or signer/body context. Pose is not present in the current Module 3 packet and is therefore excluded from this feature version.
5. **API security is a deployment concern.** The local prototype binds to localhost by default in the documented command. The API has no authentication, request rate limiting, TLS, or production deployment configuration. Do not expose it publicly until it is integrated behind authenticated application traffic.
6. **A single packet is one static example.** The manifest `source_file` currently points to a saved Module 3 JSON packet, not a raw video. There is no consent-aware collection UI or video-to-landmark extraction tool yet. This keeps the first train path compact but makes data acquisition a necessary next step.
7. **Module boundaries remain intact.** Module 4 returns sign label and confidence; it does not generate sentences, translate to Malayalam, synthesize speech, or own camera capture/LiveKit media.
8. **Augmentation needs domain review.** No synthetic augmentation is applied in this baseline. Geometric transforms can change the meaning or handedness of signs; only apply transformations approved for the selected ISL vocabulary. Class weighting is enabled to reduce majority-class bias, but class-specific data quality still needs review.
9. **The downloaded character datasets are duplicates, not independent domains.** Local SHA-256 comparison found that all 42,000 Vaishnavi images are byte-identical to same-path Prathum images. Prathum contains 42,745 files total, including 745 additional examples in classes C, I, O, and V. Use the Prathum folder once; the Vaishnavi copy must not be treated as an external test set.
10. **The dataset does not identify signers or sessions.** The `.npz` training path uses a deterministic stratified image split for an initial baseline. It cannot support an unseen-signer claim. Collect a separate test set from consenting signers and split those recordings by signer/session before evaluating deployment readiness.
11. **Extraction audit and current baseline.** The Prathum superset produced 42,475 valid feature rows from 42,744 unique images (99.37% extraction success), skipped one exact duplicate, and retained 269 detector failures for review. The screen-position fallback resolved two-hand samples where MediaPipe returned the same handedness for both hands. The trained model's 99.91% random-split accuracy can be inflated by shared collection conditions and must not be presented as real-world recognition accuracy.

## Commands

From `services/ai` after installing `requirements.txt`:

```powershell
python -m src.split_manifest data/manifests/manifest.csv --output data/manifests/split.csv
python -m src.train_static data/manifests/split.csv --output models/static/baseline.joblib
python -m uvicorn src.api:app --host 127.0.0.1 --port 8010
```

The input manifest columns are `sample_id,signer_id,session_id,label,hand_count,source_file`. Each packet file should contain one Module 3 JSON packet. Labels must be an ISL-reviewed controlled vocabulary. `hand_count` and source provenance are retained for collection/review but features use actual normalized landmarks from the packet.

## Not completed and next decisions

- The downloaded character labels cover 1-9 and A-Z, but no ISL teacher review or license audit is recorded. There is no trained model artifact or empirical model evaluation.
- Data augmentation, explicit per-class sample balancing, automated test coverage, and target-machine webcam verification remain outstanding.
- Dynamic recognition (LSTM/GRU), real-time conversion from Module 3 packets into API calls, pose context, LiveKit/browser integration, authentication, and Module 5 wiring remain future work.
- Before building collection/training around real signers, choose the dataset source and terms, the first reviewed sign list, consent and retention rules, signer/session protocol, and whether initial delivery is a local demo or a browser meeting feature.

Recommended next step: settle the dataset and vocabulary with an ISL teacher/interpreter, then collect repeated examples from multiple signers and sessions. This makes the static baseline measurable and informs whether hand-only features need pose or motion sequences.
