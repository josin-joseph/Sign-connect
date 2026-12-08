# Sign Connect Module 3 Analysis and Implementation Plan

## Purpose and conclusion

The supplied camera and hand pose guide describes **Module 3**, not Module 2. The repository already has the Module 2 meeting foundation documented in `docs/module-2-analysis-and-implementation.md`. Module 3 adds a local computer vision service that captures camera frames, detects hands, extracts and normalizes landmarks, visualizes results, measures performance, and publishes a defined input packet for the future Module 4 recognizer. It does not recognize or translate ISL signs.

The recommended first release is a standalone Python prototype under `services/ai`, as the guide specifies. It should open its own webcam, perform hand detection, render a live skeleton, and expose deterministic landmark data. Pose detection should remain an optional follow-up after the hand pipeline works and experiments show that arm or body context is needed. This prototype must not imply that it is already processing a participant's LiveKit camera feed.

## Scope from the guide

### Required for the first useful milestone

- Reproducible Python environment and documented, pinned dependencies.
- Camera capture with configurable device, resolution, and Windows capture backend; clear errors and guaranteed release on exit.
- MediaPipe Tasks Hand Landmarker using the current Tasks API, with a maximum of two hands.
- Left/right handedness and confidence retained for each detected hand.
- Exactly 21 image-coordinate and 21 world-coordinate landmarks per detected hand, with an explicit no-hand result when detection is empty.
- A deterministic, documented normalization function and bounded temporal sequence buffer.
- A live preview with landmark skeleton, basic capture FPS, inference latency, and dropped or stale-result visibility.
- A stable, versioned data contract that can be consumed by Module 4 without depending on the camera or MediaPipe object types.
- Unit tests for normalization and data conversion plus a manual camera and robustness verification plan.
- In-memory processing by default; no raw video or frame persistence.

### Optional or deferred

- Pose Landmarker and pose model download. Add only after the hand-only path has been measured and evaluated against sign requirements.
- A browser overlay or connection to the running LiveKit meeting.
- Network APIs, model training, ISL labels, predictions, captions, speech output, and dataset recording.
- GPU-specific optimization or production deployment.

## Guide review

The guide has a useful staged approach: validate the webcam first, then image/video inference, then asynchronous live detection, drawing, normalization, buffering, and performance. Its strongest architectural boundary is separating sensing from recognition. It also correctly calls out camera privacy, missing or occluded hands, model files outside Git, and the distinction between the Python webcam prototype and the meeting camera.

The following details should be tightened in the implementation so that the prototype remains safe to extend:

1. **Pin and verify package versions.** `pip install mediapipe opencv-python numpy python-dotenv` followed by `pip freeze` makes one machine's environment repeatable after installation, but does not define a reviewed compatibility set for a clean install. Select Python and dependency versions, verify the MediaPipe Tasks imports and model on the target Windows machine, and commit the tested requirements. Keep dotenv only if configuration is actually read from an environment file.
2. **Associate each asynchronous result with its source frame.** MediaPipe live-stream inference is asynchronous and may drop inputs. Callbacks provide a timestamp; the loop must retain the matching frame or reject late results rather than drawing old landmarks on a newer frame. Protect shared callback state with a lock or a thread-safe queue, and expire stale results. The guide's compact `latest["result"]` example does not do these things.
3. **Use monotonic, strictly increasing task timestamps.** Derive timestamps from a monotonic clock and enforce strictly increasing integer millisecond values before calling `detect_async`. The same source timestamp should flow through the result packet and temporal sequence.
4. **Separate detection confidence from prediction confidence.** The hand result includes a handedness category score. The guide's sample packet uses a generic `confidence`; name it `handedness_confidence` unless a separate detection confidence is available from the chosen API.
5. **Make missing data explicit.** An empty hand list means no hand was detected; do not silently fill missing hands with zero landmarks. The normalization function's zero-scale fallback should return a validity/status value as well as its array so a degenerate feature vector cannot be mistaken for a real pose.
6. **Define coordinate semantics.** Document that image coordinates are normalized to image dimensions, that z is not a world-space camera depth in the same sense as x/y, and that world landmarks use the detector's hand-centered coordinate system. Include whether frames are mirrored before inference and visualization; mirroring can affect how users interpret left/right labels and horizontal motion.
7. **Version the feature contract.** Include a `schema_version`, source timestamp, coordinate-space names, handedness and score, raw image landmarks, normalized landmarks, and a stable representation for optional pose. Define how two hands are ordered (for example by handedness) rather than relying on detector return order. Decide whether the bounded sequence is a separate packet or included in the frame packet.
8. **Be precise about normalization.** Wrist translation and scaling by wrist-to-middle-finger MCP distance removes translation and approximate size variation, but does not remove rotation, camera perspective, or signer/body-relative position. Preserve raw coordinates alongside normalized coordinates and treat this first representation as a baseline, as the guide suggests. Handle non-finite input, wrong landmark counts, and near-zero scale explicitly.
9. **Define runtime and shutdown behavior.** Handle camera open/read failures, absent model files, detector initialization errors, keyboard exit, window closure, and Ctrl+C through one cleanup path. Report the actual camera resolution returned by the device instead of assuming the requested resolution succeeded.
10. **Keep pose results aligned if enabled.** Separate asynchronous hand and pose tasks can complete at different times and may skip different inputs. Match by source timestamp or choose a unified processing approach; never combine pose from one frame with hands from another. Keep pose disabled in the first hand milestone.
11. **Clarify measurement definitions.** Report capture FPS over a moving interval, inference latency from submission to callback, and result age at display. These are different measures. Treat 25–30 FPS as a preview target, not a guarantee that inference produces landmarks at that rate.
12. **Make external assets and data boundaries explicit.** Provide an operator step to obtain the official `.task` model and configure its path, but do not check model binaries or raw datasets into Git by default. Ensure `.gitignore` covers the actual model formats and both raw and processed datasets.

## Current repository fit

- The repo contains the Module 1 and Module 2 web/backend implementation and their analysis notes.
- There is currently no `services/ai` directory, Python AI environment, camera pipeline, landmark contract, or AI test suite.
- The meeting room already owns browser camera and microphone capture through LiveKit. The guide's local OpenCV camera is a separate camera consumer and, in a typical device setup, should not be expected to share an already-open webcam reliably.
- Therefore, a standalone AI prototype can be implemented without changing the meeting system. Processing the actual in-call camera later requires a separate architecture decision: browser-side inference on the existing video track, or a carefully designed local inference bridge. The Python prototype by itself does not establish that integration.
- Existing README text correctly lists sign recognition and translation as future work, but should be updated to describe the Module 3 prototype after implementation is accepted and completed.

## Proposed build sequence

1. Create `services/ai` with a README, pinned requirements, configuration, model directory placeholders, and ignore rules. Keep binaries and data out of Git.
2. Implement a camera-only command and confirm start, frame read, resolution reporting, and clean repeated start/stop behavior.
3. Add still-image hand detection with the MediaPipe Tasks API and a clear model-path check.
4. Add the live-stream callback with timestamp/frame association, safe callback state, two-hand handling, and hand identity preservation.
5. Extract a detector-independent landmark data model and schema version. Add validation for exactly 21 finite points per detected hand.
6. Add deterministic normalization, explicit invalid/absent states, and bounded sequence buffering. Test these parts with synthetic input so tests do not require a camera or downloaded model.
7. Draw landmarks on the corresponding frame and add capture FPS, inference latency, and result age.
8. Verify one-hand and two-hand behavior, handedness, no-hand behavior, camera failures, lighting/occlusion cases, and a sustained run on the target Windows machine.
9. Only after these pass, decide whether pose is necessary. If it is, specify its schema and timestamp synchronization before enabling the model.
10. Keep the final acceptance boundary at “Module 4 can consume stable landmark packets.” Add no classifier or ISL label logic to Module 3.

## Acceptance checklist

- A clean setup can install the documented Python environment and run the camera-only command.
- Camera and model failures explain what needs to be corrected and do not leave the device or window open.
- The selected supported MediaPipe Tasks API detects up to two hands and returns 21 points for each detected hand.
- Handedness and its score stay attached to the correct landmark set, and output order is stable by contract.
- Results are rendered against the matching frame, with stale results rejected or clearly indicated.
- Normalization is deterministic, validated, and tested for wrist origin, scale behavior, invalid input, and degenerate scale.
- Sequence storage is bounded and carries timestamps and feature schema version.
- No raw frames are saved by default; model files and datasets are ignored by Git.
- Runtime metrics distinguish camera capture rate, inference latency, and displayed result age.
- A dummy consumer can read the packet without importing OpenCV or MediaPipe.
- Pose remains off unless separately justified and synchronized.

## Decisions to confirm before implementation

1. **Module numbering:** The attached file is titled “Module 3” and describes itself as the step after Module 2. Should the analysis and build proceed as Module 3, or is this guide intended to replace/relabel Module 2?
2. **First delivery:** Should I build only the standalone local Windows webcam prototype described in the guide? This is the safest scope implied by the document.
3. **Meeting integration:** Do you want the first build to connect to the LiveKit meeting camera, or should that remain a later decision after the standalone pipeline works?
4. **Pose:** The guide recommends hand-first and optional pose. I recommend deferring pose initially; confirm if you want it included in the first build.
5. **Model assets:** The guide leaves model download selection to the official model page and says not to commit binaries by default. I recommend a documented local download/setup step with the model excluded from Git.

## Technical references checked

The implementation direction was checked against the official [MediaPipe Hand Landmarker Python guide](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker/python), [Hand Landmarker API reference](https://ai.google.dev/edge/api/mediapipe/python/mp/tasks/vision/HandLandmarker), [Pose Landmarker Python guide](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python), and [MediaPipe PyPI package page](https://pypi.org/project/mediapipe/). The API reference confirms that live-stream calls use monotonically increasing timestamps, callbacks are asynchronous, and frames may be dropped; the result structure exposes handedness plus image and world landmarks. Dependency pins and model behavior still need to be verified on the actual development machine during implementation.
