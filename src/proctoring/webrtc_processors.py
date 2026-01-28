from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class MonitorConfig:
    # Strictness scales how quickly we trigger (lower thresholds for strict).
    strictness_level: int  # 1..5
    face_absent_seconds: float = 4.0
    noise_burst_rms_threshold: float = 0.08


def _scale_by_strictness(base: float, strictness: int, *, min_scale: float = 0.6, max_scale: float = 1.2) -> float:
    s = max(1, min(5, int(strictness)))
    # strict=1 => lenient => higher thresholds/time; strict=5 => lower thresholds/time
    # scale ranges from ~1.2 down to ~0.6
    scale = max_scale - (s - 1) * ((max_scale - min_scale) / 4.0)
    return base * scale


class ProctorVideoProcessor:
    """
    streamlit-webrtc video processor:
    - Face present / multiple faces (MediaPipe face_detection)
    - Temporal: sustained face absence triggers monitor.face_absent
    """

    def __init__(self) -> None:
        self._initialized = False
        self._cfg: Optional[MonitorConfig] = None
        self._emit = None

        self._last_face_seen_ts = time.time()
        self._last_absent_emitted_ts = 0.0
        self._last_multi_emitted_ts = 0.0

        self._mp_face_detection = None
        self._face_detection = None

    def init(self, *, cfg: MonitorConfig, emit) -> None:
        self._cfg = cfg
        self._emit = emit
        if self._initialized:
            return

        # Optional import; keep app runnable without proctoring extras.
        import mediapipe as mp  # type: ignore

        self._mp_face_detection = mp.solutions.face_detection
        self._face_detection = self._mp_face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.6)
        self._initialized = True

    def recv(self, frame):  # streamlit-webrtc callback signature
        import numpy as np  # type: ignore
        import cv2  # type: ignore

        img = frame.to_ndarray(format="bgr24")
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        if not (self._cfg and self._emit and self._face_detection):
            return frame

        res = self._face_detection.process(rgb)
        detections = res.detections or []
        face_count = len(detections)

        now = time.time()
        if face_count >= 1:
            self._last_face_seen_ts = now

        # draw boxes for demo (no storage)
        for d in detections[:3]:
            b = d.location_data.relative_bounding_box
            h, w, _ = img.shape
            x1 = int(b.xmin * w)
            y1 = int(b.ymin * h)
            x2 = int((b.xmin + b.width) * w)
            y2 = int((b.ymin + b.height) * h)
            cv2.rectangle(img, (x1, y1), (x2, y2), (124, 58, 237), 2)

        # multiple faces
        if face_count >= 2 and (now - self._last_multi_emitted_ts) > 2.0:
            self._last_multi_emitted_ts = now
            self._emit(
                "monitor.multiple_faces",
                severity=5,
                payload={"face_count": face_count},
                explanation=f"Multiple faces detected (count={face_count}).",
            )

        # sustained absence
        absent_for = now - self._last_face_seen_ts
        absent_thresh = _scale_by_strictness(self._cfg.face_absent_seconds, self._cfg.strictness_level)
        if absent_for >= absent_thresh and (now - self._last_absent_emitted_ts) > absent_thresh:
            self._last_absent_emitted_ts = now
            self._emit(
                "monitor.face_absent",
                severity=4,
                payload={"absent_for_seconds": round(absent_for, 2), "threshold_seconds": round(absent_thresh, 2)},
                explanation=f"Face absent for {absent_for:.1f}s (threshold {absent_thresh:.1f}s).",
            )

        return frame.from_ndarray(img, format="bgr24")


class ProctorAudioProcessor:
    """
    streamlit-webrtc audio processor:
    - Noise burst detection using RMS energy
    """

    def __init__(self) -> None:
        self._cfg: Optional[MonitorConfig] = None
        self._emit = None
        self._last_emit_ts = 0.0
        self._ema_rms = 0.02

    def init(self, *, cfg: MonitorConfig, emit) -> None:
        self._cfg = cfg
        self._emit = emit

    def recv(self, frame):  # streamlit-webrtc callback signature
        import numpy as np  # type: ignore

        if not (self._cfg and self._emit):
            return frame

        # frame: av.AudioFrame
        samples = frame.to_ndarray()
        # Normalize to float32
        x = samples.astype("float32")
        if x.size == 0:
            return frame

        # int16 typical
        denom = 32768.0 if x.dtype != "float32" else 1.0
        x = x / denom

        rms = float(np.sqrt(np.mean(x * x)))
        self._ema_rms = 0.92 * self._ema_rms + 0.08 * rms

        strict = max(1, min(5, int(self._cfg.strictness_level)))
        thresh = _scale_by_strictness(self._cfg.noise_burst_rms_threshold, strict, min_scale=0.7, max_scale=1.3)

        now = time.time()
        if rms > max(thresh, self._ema_rms * 2.4) and (now - self._last_emit_ts) > 2.0:
            self._last_emit_ts = now
            self._emit(
                "monitor.noise_burst",
                severity=2,
                payload={"rms": round(rms, 4), "ema_rms": round(self._ema_rms, 4), "threshold": round(thresh, 4)},
                explanation=f"Audio anomaly: rms={rms:.3f} exceeds threshold.",
            )

        return frame

