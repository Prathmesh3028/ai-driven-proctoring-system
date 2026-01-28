from __future__ import annotations

import datetime as dt
import secrets
from dataclasses import dataclass

from sqlalchemy import select

from ..db import SessionLocal
from ..models import Exam, SebAccessToken


@dataclass(frozen=True)
class SebTokenResult:
    ok: bool
    message: str
    token: str | None = None


class SebService:
    @staticmethod
    def issue_token(*, exam_id: int, ttl_minutes: int = 180) -> SebTokenResult:
        with SessionLocal() as db:
            exam = db.get(Exam, exam_id)
            if not exam:
                return SebTokenResult(False, "Exam not found.")

            token = secrets.token_urlsafe(24)  # ~32 chars
            expires_at = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=int(ttl_minutes))
            t = SebAccessToken(exam_id=exam_id, token=token, expires_at=expires_at)
            db.add(t)
            db.commit()
            return SebTokenResult(True, "Token issued.", token=token)

    @staticmethod
    def validate_and_mark_used(*, exam_id: int, token: str, student_id: int | None) -> SebTokenResult:
        tok = (token or "").strip()
        if not tok:
            return SebTokenResult(False, "Missing SEB token.")

        now = dt.datetime.now(dt.timezone.utc)
        with SessionLocal() as db:
            t = db.execute(select(SebAccessToken).where(SebAccessToken.exam_id == exam_id, SebAccessToken.token == tok)).scalar_one_or_none()
            if not t:
                return SebTokenResult(False, "Invalid SEB token.")
            if t.expires_at and now > t.expires_at:
                return SebTokenResult(False, "Expired SEB token.")

            # mark used (we allow reuse by same student if they refresh)
            if t.used_at is None:
                t.used_at = now
                t.used_by_student_id = student_id
                db.commit()
            elif student_id and t.used_by_student_id and int(t.used_by_student_id) != int(student_id):
                return SebTokenResult(False, "SEB token already used by a different student.")

            return SebTokenResult(True, "SEB token verified.", token=tok)

