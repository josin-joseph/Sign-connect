# Sign Connect Module 3 AI Prototype

This local Python application opens its own webcam, detects up to two hands with MediaPipe Tasks, draws landmarks on the matching inference frame, and writes versioned JSON packets to standard output. It is a standalone sensing prototype. It does not connect to a LiveKit meeting, save camera frames, detect poses, or recognize ISL signs.

## Requirements

- Windows 11 with Python 3.11 (64-bit recommended).
- A webcam available to desktop applications.
- The Hand Landmarker `.task` model downloaded from the [official MediaPipe model section](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker#models).

Save the selected model to `services/ai/models/hand/hand_landmarker.task`. The repository ignores model binaries. To use a different local path, set `ISL_HAND_MODEL_PATH` to an absolute path or a path relative to the repository root.

## Setup and run

From the repository root in PowerShell:

```powershell
py -3.11 -m venv services\ai\.venv
services\ai\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r services\ai\requirements.txt
Set-Location services\ai
python -m src.main
```

Press `Q` or `Esc` in the preview window to stop. The application releases the webcam and closes its windows during normal exit, camera errors, and Ctrl+C.

## Configuration

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `ISL_CAMERA_INDEX` | `0` | OpenCV camera device index |
| `ISL_FRAME_WIDTH` | `1280` | Requested camera width |
| `ISL_FRAME_HEIGHT` | `720` | Requested camera height |
| `ISL_CAMERA_BACKEND` | `DSHOW` | `DSHOW`, `MSMF`, or `ANY` |
| `ISL_SEQUENCE_LENGTH` | `30` | Maximum normalized samples retained per handedness |
| `ISL_MAX_PENDING_FRAMES` | `64` | Maximum source frames held for asynchronous callbacks |
| `ISL_HAND_MODEL_PATH` | `models/hand/hand_landmarker.task` | Model path override |

Set an override for one PowerShell session with `$env:ISL_CAMERA_INDEX = "1"`. If the camera does not open, check Windows camera privacy settings, close other camera applications, and try another index or backend.

## Output packet

One compact JSON object is written per completed inference frame. It contains:

- `schema_version`, source `timestamp_ms`, and source frame dimensions.
- Explicit image and world coordinate space names and the `mirrored` flag.
- A stably sorted `hands` list with handedness, handedness score, image landmarks, world landmarks, normalized landmarks, and normalization validity.
- A bounded in-memory `sequences` map keyed by `Left` or `Right`, containing timestamped normalized landmarks.

No-hand frames are emitted with an empty `hands` array. The wrist is translated to the origin and points are scaled by the wrist-to-middle-finger MCP distance. Invalid or degenerate normalization is represented by `normalized_landmarks: null` and a reason, not a zero-filled feature vector. The normalized feature is an initial baseline and is not rotation invariant.

The camera preview displays the exact frame associated with the latest inference callback. Its displayed result can be older than the live camera; the HUD shows capture FPS, callback latency, result age, and pending frames that were evicted before a callback or callbacks that arrived after their frame expired. MediaPipe may drop submitted frames under load; its API does not report each dropped input directly.

## Module 4 static recognition foundation

Module 4 now has an independent static-sign training and inference path. It consumes Module 3 JSON packets; it does not import OpenCV or MediaPipe. Its feature contract is `hand2x21x3_wrist_scale_v2`: canonical Left and Right slots, 21 normalized XYZ values per hand, followed by two presence flags (128 values total). Missing or invalid hands use zero coordinates with a zero presence flag. The model is a Random Forest baseline; confidence is a model probability and must be evaluated on signer-held-out validation data before it is used to produce user-facing sign tokens.

The Prathum Arikeri and Vaishnavi image folders have been inspected locally. All 42,000 Vaishnavi files are byte-for-byte identical to files at the same relative paths in the 42,745-image Prathum folder; the latter also has 745 extra images in C, I, O, and V. Do not combine these folders as independent data or use one as a held-out test set. The extractor below uses the Prathum superset once and removes exact duplicate files within that source. Kaggle's current license metadata still needs a human check before model or data redistribution.

The image folders contain class labels but no signer/session identifiers. The image training path therefore uses a seeded stratified image split, which is only a first engineering baseline and does not measure generalization to unseen signers. The current run reached 99.91% accuracy on its random image test split; this high score is preliminary and may reflect the dataset's repeated capture conditions. A separate signer-recorded test set is needed before claiming real-world recognition quality. Keep labels within the reviewed A-Z and 1-9 character vocabulary; these datasets do not provide dynamic word signs.

From `services/ai`, install the updated dependencies and extract features with the same MediaPipe hand model used by Module 3:

```powershell
pip install -r requirements.txt
python -m src.extract_static_images --images data/raw/prathumarikeri_isl --output data/processed/prathumarikeri_static_features.npz --min-detection-confidence 0.25
python -m src.train_static data/processed/prathumarikeri_static_features.npz --output models/static/baseline.joblib
```

The extractor writes normalized 128-value features, labels, source paths, and a metadata report. It records images where MediaPipe found no usable hand instead of labeling them as valid zero features. The default image extraction confidence is 0.25; its value is saved in the metadata and may differ from the webcam prototype's detector threshold. Use `--max-images-per-class 5` for a small extraction preview. The feature archive and report live under the ignored `data/processed/` path. Training on the `.npz` archive uses a deterministic stratified image split because signer identity is unavailable; packet-manifest training continues to require signer-disjoint splits.

For other labeled Module 3 packet data, prepare a UTF-8 CSV manifest with columns `sample_id,signer_id,session_id,label,hand_count,source_file`. Run `python -m src.split_manifest data/manifests/your_manifest.csv --output data/manifests/your_manifest_split.csv`, then review the split file and run `python -m src.train_static data/manifests/your_manifest_split.csv --output models/static/baseline.joblib`. Training requires every label to appear in train, validation, and test, with signer groups disjoint across those splits. It writes the model and a neighboring `.metrics.json` report. Existing model artifacts are not overwritten unless `--overwrite` is supplied.

For a new-signer evaluation pilot, follow [the Module 4 signer recording guide](../../docs/module-4-signer-pilot-recording-guide.md) and start from `data/manifests/signer_pilot_template.csv`. The packet manifest expects one saved Module 3 JSON packet per sample; the current app does not yet have a labeled capture UI.

The API loads the model once at startup and accepts the 128-value feature vector at `POST /predict`; `/health` reports whether a compatible trained artifact is installed. Start it with `python -m uvicorn src.api:app --host 127.0.0.1 --port 8010` from this directory. Without a trained model, prediction returns HTTP 503. The service applies an UNKNOWN threshold saved with the model (overridable with `ISL_UNKNOWN_THRESHOLD`) and reports model version and inference latency. `PredictionStabilizer` provides a short vote window and duplicate-token debounce for a future Module 5 handoff; the API itself does not turn outputs into text. Keep the API bound to localhost during development; production requires authenticated application traffic and deployment controls.

Motion signs, LSTM/GRU training, landmark extraction from video, collection UI, and LiveKit/browser integration are still follow-up work. The current baseline covers only these static character classes. Although it has been trained on the downloaded ISL-labeled image set, its held-out split shares the same source dataset and is not an independent signer evaluation.

## Privacy and scope

Frames and landmarks remain in memory unless a future feature explicitly adds storage. Standard output contains landmark packets, so avoid piping it to a persistent file when working with sensitive live camera data. MediaPipe documents that task input processing is on-device and that its Tasks APIs send performance and utilization metrics; review its [privacy notice](https://pypi.org/project/mediapipe/) before using this prototype with other people's data. A future in-meeting implementation must be designed around the browser's existing camera track or a deliberate inference bridge; this local webcam process does not share the LiveKit capture.

