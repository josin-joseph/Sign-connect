"""Run the standalone local webcam and hand-landmark prototype."""

from __future__ import annotations

import json
import logging
import time
import cv2

from .camera import open_camera, read_frame
from .config import Settings, get_hand_model_path
from .hand_detector import HandDetector
from .metrics import CaptureRate
from .visualization import draw_hand, draw_hud


LOGGER = logging.getLogger("isl_connect.ai")
WINDOW_NAME = "Sign Connect - Module 3 Hand Landmarks"


def _next_timestamp_ms(start_ns: int, last_timestamp_ms: int) -> int:
    elapsed_ms = (time.perf_counter_ns() - start_ns) // 1_000_000
    return max(last_timestamp_ms + 1, int(elapsed_ms))


def _write_packet(packet: dict) -> None:
    # One compact JSON packet per line makes stdout easy to pipe to a future
    # consumer without making the callback perform I/O.
    print(json.dumps(packet, separators=(",", ":")), flush=True)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        settings = Settings.from_environment()
        model_path = get_hand_model_path()
        capture = open_camera(settings)
    except (ValueError, RuntimeError) as exc:
        LOGGER.error("%s", exc)
        return 1

    detector: HandDetector | None = None
    try:
        detector = HandDetector(model_path, settings)
        actual_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        LOGGER.info(
            "Camera %d opened at %dx%d using %s",
            settings.camera_index,
            actual_width,
            actual_height,
            settings.camera_backend,
        )

        capture_rate = CaptureRate()
        clock_start_ns = time.perf_counter_ns()
        last_timestamp_ms = -1
        last_submitted_timestamp = -1
        last_printed_timestamp = -1
        latest_capture_fps = 0.0
        displayed_result_timestamp = -1

        while True:
            ok, frame = read_frame(capture)
            capture_now = time.perf_counter()
            if not ok or frame is None:
                LOGGER.error("Camera frame read failed; stopping the preview.")
                break

            latest_capture_fps = capture_rate.tick(capture_now)
            timestamp_ms = _next_timestamp_ms(clock_start_ns, last_timestamp_ms)
            last_timestamp_ms = timestamp_ms
            submitted_ns = time.perf_counter_ns()
            detector.submit(frame, timestamp_ms, submitted_ns)
            last_submitted_timestamp = timestamp_ms

            inference_frame, dropped_frames = detector.latest()
            if inference_frame is not None:
                display = inference_frame.frame.copy()
                for hand in inference_frame.packet.hands:
                    draw_hand(display, hand)
                result_age_ms = max(
                    0.0,
                    (time.perf_counter_ns() - inference_frame.submitted_ns)
                    / 1_000_000,
                )
                draw_hud(
                    display,
                    capture_fps=latest_capture_fps,
                    inference_latency_ms=inference_frame.inference_latency_ms,
                    result_age_ms=result_age_ms,
                    dropped_frames=dropped_frames,
                    hand_count=len(inference_frame.packet.hands),
                )
                cv2.imshow(WINDOW_NAME, display)
                displayed_result_timestamp = inference_frame.timestamp_ms
                if inference_frame.timestamp_ms != last_printed_timestamp:
                    _write_packet(inference_frame.packet.to_dict())
                    last_printed_timestamp = inference_frame.timestamp_ms
            elif displayed_result_timestamp < 0:
                preview = frame.copy()
                cv2.putText(
                    preview,
                    "Waiting for first hand detection result...",
                    (14, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA,
                )
                cv2.imshow(WINDOW_NAME, preview)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break

        LOGGER.info(
            "Stopped after submitting through timestamp %d ms",
            last_submitted_timestamp,
        )
        return 0
    except KeyboardInterrupt:
        LOGGER.info("Stopped by user")
        return 0
    except FileNotFoundError as exc:
        LOGGER.error("%s", exc)
        return 1
    except Exception:
        LOGGER.exception("The local hand-landmark pipeline stopped unexpectedly")
        return 1
    finally:
        try:
            if detector is not None:
                detector.close()
        finally:
            capture.release()
            cv2.destroyAllWindows()


if __name__ == "__main__":
    raise SystemExit(main())
