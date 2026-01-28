from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any, Literal


EventType = Literal[
    "monitor.face_absent",
    "monitor.multiple_faces",
    "monitor.gaze_away",
    "monitor.noise_burst",
    "monitor.focus_lost",
    "analysis.risk_update",
    "action.warning",
    "action.pause",
    "action.escalate_admin",
    "learn.threshold_update",
    "report.finalized",
]


@dataclass(frozen=True)
class ProctorEventMsg:
    attempt_id: int
    type: EventType
    occurred_at: dt.datetime = field(default_factory=lambda: dt.datetime.now(dt.timezone.utc))
    severity: int = 1  # 1..5
    payload: dict[str, Any] = field(default_factory=dict)
    explanation: str = ""
    agent: str = "unknown"

