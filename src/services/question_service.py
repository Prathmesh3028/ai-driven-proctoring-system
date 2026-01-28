from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import delete, select

from ..db import SessionLocal
from ..models import ExamQuestion


@dataclass(frozen=True)
class ServiceResult:
    ok: bool
    message: str
    id: int | None = None


class QuestionService:
    @staticmethod
    def add_question(
        *,
        exam_id: int,
        prompt: str,
        option_a: str,
        option_b: str,
        option_c: str,
        option_d: str,
        correct_option: str,
        points: float = 1.0,
    ) -> ServiceResult:
        co = (correct_option or "").strip().upper()
        if co not in {"A", "B", "C", "D"}:
            return ServiceResult(False, "Correct option must be A/B/C/D.")
        if not prompt.strip():
            return ServiceResult(False, "Prompt is required.")
        with SessionLocal() as db:
            q = ExamQuestion(
                exam_id=exam_id,
                prompt=prompt.strip(),
                option_a=option_a.strip(),
                option_b=option_b.strip(),
                option_c=option_c.strip(),
                option_d=option_d.strip(),
                correct_option=co,
                points=float(points),
            )
            db.add(q)
            db.commit()
            db.refresh(q)
            return ServiceResult(True, "Question added.", id=q.id)

    @staticmethod
    def list_questions(*, exam_id: int) -> list[ExamQuestion]:
        with SessionLocal() as db:
            return list(db.execute(select(ExamQuestion).where(ExamQuestion.exam_id == exam_id).order_by(ExamQuestion.id.asc())).scalars().all())

    @staticmethod
    def delete_question(*, question_id: int) -> ServiceResult:
        with SessionLocal() as db:
            db.execute(delete(ExamQuestion).where(ExamQuestion.id == question_id))
            db.commit()
            return ServiceResult(True, "Deleted.")

