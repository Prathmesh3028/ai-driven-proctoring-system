from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import delete, select

from ..db import SessionLocal
from ..models import Exam, ExamQuestion


@dataclass(frozen=True)
class ServiceResult:
    ok: bool
    message: str
    id: int | None = None


class ExamService:
    @staticmethod
    def create_exam(
        *,
        admin_id: int,
        title: str,
        subject: str,
        instructions: str,
        scheduled_at: Optional[dt.datetime],
        duration_minutes: int,
        num_questions: int,
        strictness_level: int,
        is_active: bool = True,
    ) -> ServiceResult:
        if not title.strip():
            return ServiceResult(False, "Exam title is required.")
        if not subject.strip():
            return ServiceResult(False, "Subject is required.")
        if duration_minutes <= 0:
            return ServiceResult(False, "Duration must be > 0.")
        if num_questions <= 0:
            return ServiceResult(False, "Number of questions must be > 0.")
        if strictness_level < 1 or strictness_level > 5:
            return ServiceResult(False, "Strictness must be between 1 and 5.")

        with SessionLocal() as db:
            e = Exam(
                title=title.strip(),
                subject=subject.strip(),
                instructions=instructions.strip(),
                scheduled_at=scheduled_at,
                duration_minutes=duration_minutes,
                num_questions=num_questions,
                strictness_level=strictness_level,
                is_active=is_active,
                created_by_admin_id=admin_id,
            )
            db.add(e)
            db.commit()
            db.refresh(e)
            return ServiceResult(True, "Exam created.", id=e.id)

    @staticmethod
    def list_active_exams() -> list[Exam]:
        with SessionLocal() as db:
            return list(db.execute(select(Exam).where(Exam.is_active.is_(True)).order_by(Exam.created_at.desc())).scalars().all())

    @staticmethod
    def list_admin_exams(*, admin_id: int) -> list[Exam]:
        with SessionLocal() as db:
            return list(
                db.execute(select(Exam).where(Exam.created_by_admin_id == admin_id).order_by(Exam.created_at.desc())).scalars().all()
            )

    @staticmethod
    def set_active(*, exam_id: int, is_active: bool) -> ServiceResult:
        with SessionLocal() as db:
            e = db.get(Exam, exam_id)
            if not e:
                return ServiceResult(False, "Exam not found.")
            e.is_active = bool(is_active)
            db.commit()
            return ServiceResult(True, "Updated.")

    @staticmethod
    def delete_exam(*, exam_id: int) -> ServiceResult:
        with SessionLocal() as db:
            db.execute(delete(Exam).where(Exam.id == exam_id))
            db.commit()
            return ServiceResult(True, "Deleted.")

    @staticmethod
    def set_require_seb(*, exam_id: int, require_seb: bool) -> ServiceResult:
        with SessionLocal() as db:
            e = db.get(Exam, exam_id)
            if not e:
                return ServiceResult(False, "Exam not found.")
            # Column is added via migration for existing DBs.
            setattr(e, "require_seb", bool(require_seb))
            db.commit()
            return ServiceResult(True, "Updated.")

    @staticmethod
    def get_exam(exam_id: int) -> Exam | None:
        with SessionLocal() as db:
            return db.get(Exam, exam_id)

    @staticmethod
    def get_exam_with_questions(exam_id: int) -> tuple[Exam | None, list[ExamQuestion]]:
        with SessionLocal() as db:
            e = db.get(Exam, exam_id)
            qs = []
            if e:
                qs = list(db.execute(select(ExamQuestion).where(ExamQuestion.exam_id == exam_id).order_by(ExamQuestion.id.asc())).scalars().all())
            return e, qs
