from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import select

from ..db import SessionLocal
from ..models import StudentRiskProfile


@dataclass(frozen=True)
class ProfileResult:
    ok: bool
    message: str


class RiskProfileService:
    @staticmethod
    def get_or_create(*, student_id: int) -> StudentRiskProfile:
        with SessionLocal() as db:
            p = db.execute(select(StudentRiskProfile).where(StudentRiskProfile.student_id == student_id)).scalar_one_or_none()
            if p:
                return p
            p = StudentRiskProfile(student_id=student_id)
            db.add(p)
            db.commit()
            db.refresh(p)
            return p

    @staticmethod
    def update_thresholds(
        *,
        student_id: int,
        risk_warn_threshold: float,
        risk_pause_threshold: float,
        risk_escalate_threshold: float,
    ) -> ProfileResult:
        with SessionLocal() as db:
            p = db.execute(select(StudentRiskProfile).where(StudentRiskProfile.student_id == student_id)).scalar_one_or_none()
            if not p:
                p = StudentRiskProfile(student_id=student_id)
                db.add(p)
                db.flush()

            p.risk_warn_threshold = float(risk_warn_threshold)
            p.risk_pause_threshold = float(risk_pause_threshold)
            p.risk_escalate_threshold = float(risk_escalate_threshold)
            p.last_updated_at = dt.datetime.now(dt.timezone.utc)
            db.commit()
            return ProfileResult(True, "Profile thresholds updated.")

    @staticmethod
    def mark_false_positive(*, student_id: int) -> ProfileResult:
        """
        HITL feedback: system was too strict. Slightly raise thresholds.
        """
        with SessionLocal() as db:
            p = db.execute(select(StudentRiskProfile).where(StudentRiskProfile.student_id == student_id)).scalar_one_or_none()
            if not p:
                p = StudentRiskProfile(student_id=student_id)
                db.add(p)
                db.flush()

            p.false_positive_count += 1
            p.risk_warn_threshold = min(45.0, float(p.risk_warn_threshold) + 2.5)
            p.risk_pause_threshold = min(75.0, float(p.risk_pause_threshold) + 2.5)
            p.risk_escalate_threshold = min(90.0, float(p.risk_escalate_threshold) + 1.5)
            p.last_updated_at = dt.datetime.now(dt.timezone.utc)
            db.commit()
            return ProfileResult(True, "Marked false positive: thresholds relaxed for this student.")

    @staticmethod
    def mark_confirmed_violation(*, student_id: int) -> ProfileResult:
        """
        HITL feedback: violation confirmed. Slightly lower thresholds.
        """
        with SessionLocal() as db:
            p = db.execute(select(StudentRiskProfile).where(StudentRiskProfile.student_id == student_id)).scalar_one_or_none()
            if not p:
                p = StudentRiskProfile(student_id=student_id)
                db.add(p)
                db.flush()

            p.confirmed_violation_count += 1
            p.risk_warn_threshold = max(15.0, float(p.risk_warn_threshold) - 2.0)
            p.risk_pause_threshold = max(35.0, float(p.risk_pause_threshold) - 2.0)
            p.risk_escalate_threshold = max(55.0, float(p.risk_escalate_threshold) - 1.0)
            p.last_updated_at = dt.datetime.now(dt.timezone.utc)
            db.commit()
            return ProfileResult(True, "Marked confirmed violation: thresholds tightened for this student.")

