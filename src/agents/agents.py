from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .bus import EventBus
from .events import ProctorEventMsg
from .memory import MemoryStore


@dataclass
class ProctorContext:
    bus: EventBus
    memory: MemoryStore
    strictness_level: int  # 1..5


class MonitoringAgent:
    name = "MonitoringAgent"

    def __init__(self, ctx: ProctorContext):
        self.ctx = ctx

    def observe_simulated(self, attempt_id: int, *, kind: str) -> None:
        # Demo-friendly: emit monitor.* events without requiring webcam/audio libs.
        mapping: dict[str, tuple[str, int, str]] = {
            "focus_lost": ("monitor.focus_lost", 3, "Window focus was lost (tab/app switch)."),
            "noise_burst": ("monitor.noise_burst", 2, "Short audio anomaly (noise burst) detected."),
            "gaze_away": ("monitor.gaze_away", 2, "Gaze away from screen beyond tolerance."),
            "face_absent": ("monitor.face_absent", 4, "Face not detected for a sustained interval."),
            "multiple_faces": ("monitor.multiple_faces", 5, "Multiple faces detected in frame."),
        }
        et, sev, why = mapping.get(kind, ("monitor.focus_lost", 2, "Suspicious activity detected."))
        self.ctx.bus.publish(
            ProctorEventMsg(
                attempt_id=attempt_id,
                type=et,  # type: ignore[arg-type]
                severity=sev,
                payload={"source": "simulated"},
                explanation=why,
                agent=self.name,
            )
        )


class BehaviorAnalysisAgent:
    name = "BehaviorAnalysisAgent"

    def __init__(self, ctx: ProctorContext):
        self.ctx = ctx
        self.risk_by_attempt: dict[int, float] = {}
        self.ctx.bus.subscribe("monitor.", self.on_monitor_event)

    def on_monitor_event(self, msg: ProctorEventMsg) -> None:
        # Convert monitor events into non-binary risk updates.
        strict = max(1, min(5, int(self.ctx.strictness_level)))
        weight = 1.0 + (strict - 1) * 0.15  # strictness increases sensitivity modestly

        base = {1: 2.0, 2: 5.0, 3: 9.0, 4: 14.0, 5: 20.0}.get(int(msg.severity), 5.0)
        delta = base * weight

        prev = self.risk_by_attempt.get(msg.attempt_id, 0.0)
        # temporal smoothing: decay + add delta
        new = max(0.0, prev * 0.92 + delta)
        new = float(min(100.0, new))
        self.risk_by_attempt[msg.attempt_id] = new

        explanation = (
            f"Risk updated because '{msg.type}' severity={msg.severity}. "
            f"Strictness={strict} amplifies delta to {delta:.1f}. "
            f"Smoothed risk: {prev:.1f} → {new:.1f}."
        )

        self.ctx.bus.publish(
            ProctorEventMsg(
                attempt_id=msg.attempt_id,
                type="analysis.risk_update",
                severity=max(1, min(5, int(math.ceil(new / 20)))),
                payload={"risk": new, "delta": delta, "source_event_type": msg.type},
                explanation=explanation,
                agent=self.name,
            )
        )


class InterventionAgent:
    name = "InterventionAgent"

    def __init__(self, ctx: ProctorContext):
        self.ctx = ctx
        self.last_action_at_risk_bucket: dict[int, int] = {}
        self.ctx.bus.subscribe("analysis.risk_update", self.on_risk)

    def on_risk(self, msg: ProctorEventMsg) -> None:
        risk = float(msg.payload.get("risk", 0.0))
        mem = self.ctx.memory.get(msg.attempt_id)

        # least-intrusive escalation ladder
        action: str | None = None
        if risk >= mem.risk_escalate_threshold:
            action = "action.escalate_admin"
        elif risk >= mem.risk_pause_threshold:
            action = "action.pause"
        elif risk >= mem.risk_warn_threshold:
            action = "action.warning"

        if not action:
            return

        # avoid spamming: only once per risk bucket (0..100 in 10-pt buckets)
        bucket = int(risk // 10)
        last = self.last_action_at_risk_bucket.get(msg.attempt_id, -1)
        if bucket <= last:
            return
        self.last_action_at_risk_bucket[msg.attempt_id] = bucket

        why = {
            "action.warning": "Issuing a warning (least intrusive) to nudge compliance.",
            "action.pause": "Temporarily pausing the exam due to sustained risk.",
            "action.escalate_admin": "Escalating to a human proctor/admin (HITL safeguard).",
        }[action]

        self.ctx.bus.publish(
            ProctorEventMsg(
                attempt_id=msg.attempt_id,
                type=action,  # type: ignore[arg-type]
                severity=msg.severity,
                payload={"risk": risk},
                explanation=f"{why} Current risk={risk:.1f}.",
                agent=self.name,
            )
        )


class LearningMemoryAgent:
    name = "LearningMemoryAgent"

    def __init__(self, ctx: ProctorContext):
        self.ctx = ctx
        self.ctx.bus.subscribe("action.", self.on_action)

    def on_action(self, msg: ProctorEventMsg) -> None:
        # Demo learning: after repeated interventions, slightly increase thresholds to reduce false positives.
        mem = self.ctx.memory.get(msg.attempt_id)
        mem.false_positive_count += 1
        if mem.false_positive_count % 4 == 0:
            mem.risk_warn_threshold = min(40.0, mem.risk_warn_threshold + 2.0)
            mem.risk_pause_threshold = min(70.0, mem.risk_pause_threshold + 2.0)
            mem.notes.append("Auto-adjusted thresholds upward to reduce repeated low-confidence triggers.")
            self.ctx.bus.publish(
                ProctorEventMsg(
                    attempt_id=msg.attempt_id,
                    type="learn.threshold_update",
                    severity=1,
                    payload={
                        "risk_warn_threshold": mem.risk_warn_threshold,
                        "risk_pause_threshold": mem.risk_pause_threshold,
                        "risk_escalate_threshold": mem.risk_escalate_threshold,
                    },
                    explanation="Thresholds updated based on intervention frequency (learning).",
                    agent=self.name,
                )
            )


class HumanInTheLoopAgent:
    name = "HumanInTheLoopAgent"

    def __init__(self, ctx: ProctorContext):
        self.ctx = ctx
        self.ctx.bus.subscribe("action.escalate_admin", self.on_escalate)

    def on_escalate(self, msg: ProctorEventMsg) -> None:
        # Ethical guard: escalation only; final judgement remains human-reviewed.
        self.ctx.bus.publish(
            ProctorEventMsg(
                attempt_id=msg.attempt_id,
                type="action.warning",
                severity=msg.severity,
                payload={"risk": msg.payload.get("risk", 0.0), "hitl": True},
                explanation="HITL: Admin has been notified; system continues with caution and avoids automatic punishment.",
                agent=self.name,
            )
        )


def build_agent_system(*, strictness_level: int) -> ProctorContext:
    bus = EventBus()
    memory = MemoryStore()
    ctx = ProctorContext(bus=bus, memory=memory, strictness_level=strictness_level)

    # Instantiate agents (subscriptions happen in constructors).
    MonitoringAgent(ctx)
    BehaviorAnalysisAgent(ctx)
    InterventionAgent(ctx)
    LearningMemoryAgent(ctx)
    HumanInTheLoopAgent(ctx)

    return ctx


def find_monitoring_agent(ctx: ProctorContext) -> MonitoringAgent:
    # In this simplified implementation, we don't keep references.
    # UI uses a lightweight helper that publishes simulated events directly.
    return MonitoringAgent(ctx)

