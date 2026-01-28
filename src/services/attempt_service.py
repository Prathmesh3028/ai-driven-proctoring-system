from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from ..audit_log import append_encrypted_event
from ..db import SessionLocal
from ..models import Exam, ExamAttempt, ExamQuestion, PdfReport, ProctorEvent, Student
from ..pdf.report_generator import build_attempt_report_pdf
from ..pdf.verify import verify_pdf_tamper_evident


@dataclass(frozen=True)
class ServiceResult:
    ok: bool
    message: str
    id: int | None = None


def _integrity_label(score: float) -> str:
    if score < 25:
        return "cleared"
    if score < 60:
        return "suspicious"
    return "confirmed"


class AttemptService:
    @staticmethod
    def get_or_create_attempt(*, exam_id: int, student_id: int) -> ExamAttempt:
        with SessionLocal() as db:
            a = db.execute(select(ExamAttempt).where(ExamAttempt.exam_id == exam_id, ExamAttempt.student_id == student_id)).scalar_one_or_none()
            if a:
                return a
            a = ExamAttempt(exam_id=exam_id, student_id=student_id, status="in_progress", answers_json="{}")
            db.add(a)
            db.commit()
            db.refresh(a)
            return a

    @staticmethod
    def record_event(
        *,
        attempt_id: int,
        event_type: str,
        severity: int,
        score_delta: float,
        explanation: str,
        agent_name: str,
        action_taken: str = "none",
        payload_json: str = "{}",
    ) -> None:
        with SessionLocal() as db:
            a = db.get(ExamAttempt, attempt_id)
            if not a:
                return
            e = ProctorEvent(
                attempt_id=attempt_id,
                occurred_at=dt.datetime.now(dt.timezone.utc),
                event_type=event_type,
                severity=int(severity),
                score_delta=float(score_delta),
                explanation=explanation,
                payload_json=payload_json,
                agent_name=agent_name,
                action_taken=action_taken,
            )
            a.cheating_score = float(min(100.0, max(0.0, (a.cheating_score or 0.0) + float(score_delta))))
            a.integrity_status = _integrity_label(a.cheating_score)
            db.add(e)
            db.commit()

        # Encrypted audit log (derived event only)
        append_encrypted_event(
            {
                "kind": "proctor_event",
                "attempt_id": attempt_id,
                "event_type": event_type,
                "severity": int(severity),
                "score_delta": float(score_delta),
                "agent_name": agent_name,
                "action_taken": action_taken,
            }
        )

    @staticmethod
    def save_answers(*, attempt_id: int, answers: dict[str, str]) -> None:
        with SessionLocal() as db:
            a = db.get(ExamAttempt, attempt_id)
            if not a:
                return
            a.answers_json = json.dumps(answers, separators=(",", ":"), ensure_ascii=False)
            db.commit()

    @staticmethod
    def submit_attempt(*, attempt_id: int) -> ServiceResult:
        with SessionLocal() as db:
            attempt = db.get(ExamAttempt, attempt_id)
            if not attempt:
                return ServiceResult(False, "Attempt not found.")
            exam = db.get(Exam, attempt.exam_id)
            student = db.get(Student, attempt.student_id)
            if not exam or not student:
                return ServiceResult(False, "Exam or student not found.")

            answers = json.loads(attempt.answers_json or "{}")
            questions = list(db.execute(select(ExamQuestion).where(ExamQuestion.exam_id == exam.id)).scalars().all())
            max_score = sum(float(q.points) for q in questions)
            score = 0.0
            for q in questions:
                chosen = (answers.get(str(q.id)) or "").upper()
                if chosen and chosen == q.correct_option:
                    score += float(q.points)

            attempt.score = float(score)
            attempt.max_score = float(max_score)
            attempt.submitted_at = dt.datetime.now(dt.timezone.utc)
            attempt.status = "submitted"
            attempt.integrity_status = _integrity_label(float(attempt.cheating_score or 0.0))

            # Build PDF payload (audit-ready)
            events = list(
                db.execute(select(ProctorEvent).where(ProctorEvent.attempt_id == attempt.id).order_by(ProctorEvent.occurred_at.asc())).scalars().all()
            )
            xai_summary = (
                "The cheating score is computed as a non-binary risk signal over time. "
                "Events are weighted by severity and strictness, then interventions are chosen using a least-intrusive ladder. "
                "Escalation indicates the system requests human review rather than auto-punishment."
            )
            pdf_payload = {
                "meta": {
                    "student_name": student.full_name,
                    "prn_number": student.prn_number,
                    "exam_title": exam.title,
                    "subject": exam.subject,
                },
                "score": attempt.score,
                "max_score": attempt.max_score,
                "cheating_score": float(attempt.cheating_score or 0.0),
                "integrity_status": attempt.integrity_status,
                "xai_summary": xai_summary,
                "events": [
                    {
                        "occurred_at": (e.occurred_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if e.occurred_at else ""),
                        "event_type": e.event_type,
                        "severity": e.severity,
                        "action_taken": e.action_taken,
                        "explanation": e.explanation,
                    }
                    for e in events
                ],
            }

            filename_hint = f"attempt_{attempt.id}_prn_{student.prn_number}"
            built = build_attempt_report_pdf(payload=pdf_payload, filename_hint=filename_hint)

            # Store report record
            rep = db.execute(select(PdfReport).where(PdfReport.attempt_id == attempt.id)).scalar_one_or_none()
            if not rep:
                rep = PdfReport(
                    attempt_id=attempt.id,
                    file_path=built.file_path,
                    sha256_hex=built.sha256_hex,
                    hmac_hex=built.hmac_hex,
                    signer_key_id=built.key_id,
                )
                db.add(rep)
            else:
                rep.file_path = built.file_path
                rep.sha256_hex = built.sha256_hex
                rep.hmac_hex = built.hmac_hex
                rep.signer_key_id = built.key_id

            db.commit()

            append_encrypted_event(
                {
                    "kind": "attempt_submitted",
                    "attempt_id": attempt.id,
                    "exam_id": exam.id,
                    "student_id": student.id,
                    "score": float(attempt.score or 0.0),
                    "max_score": float(attempt.max_score or 0.0),
                    "cheating_score": float(attempt.cheating_score or 0.0),
                    "integrity_status": attempt.integrity_status,
                    "report_path": built.file_path,
                    "report_sha256": built.sha256_hex,
                }
            )
            return ServiceResult(True, "Submitted. PDF report generated.", id=attempt.id)

    @staticmethod
    def list_attempts_for_exam(*, exam_id: int) -> list[dict[str, object]]:
        with SessionLocal() as db:
            attempts = list(db.execute(select(ExamAttempt).where(ExamAttempt.exam_id == exam_id).order_by(ExamAttempt.started_at.desc())).scalars().all())
            out: list[dict[str, object]] = []
            for a in attempts:
                s = db.get(Student, a.student_id)
                rep = db.execute(select(PdfReport).where(PdfReport.attempt_id == a.id)).scalar_one_or_none()
                out.append(
                    {
                        "attempt_id": a.id,
                        "student_name": (s.full_name if s else "Unknown"),
                        "prn_number": (s.prn_number if s else ""),
                        "score": float(a.score or 0.0),
                        "max_score": float(a.max_score or 0.0),
                        "cheating_score": float(a.cheating_score or 0.0),
                        "integrity_status": a.integrity_status,
                        "report_path": (rep.file_path if rep else None),
                        "report_filename": (Path(rep.file_path).name if rep else None),
                    }
                )
            return out

    @staticmethod
    def get_attempt_overview(*, attempt_id: int) -> dict[str, object] | None:
        with SessionLocal() as db:
            a = db.get(ExamAttempt, attempt_id)
            if not a:
                return None
            exam = db.get(Exam, a.exam_id)
            student = db.get(Student, a.student_id)
            rep = db.execute(select(PdfReport).where(PdfReport.attempt_id == a.id)).scalar_one_or_none()
            return {
                "attempt_id": a.id,
                "status": a.status,
                "started_at": a.started_at,
                "submitted_at": a.submitted_at,
                "score": float(a.score or 0.0),
                "max_score": float(a.max_score or 0.0),
                "cheating_score": float(a.cheating_score or 0.0),
                "integrity_status": a.integrity_status,
                "exam_id": a.exam_id,
                "exam_title": (exam.title if exam else ""),
                "subject": (exam.subject if exam else ""),
                "student_id": a.student_id,
                "student_name": (student.full_name if student else ""),
                "prn_number": (student.prn_number if student else ""),
                "report_path": (rep.file_path if rep else None),
                "report_sha256": (rep.sha256_hex if rep else None),
                "report_hmac": (rep.hmac_hex if rep else None),
            }

    @staticmethod
    def list_events_for_attempt(*, attempt_id: int) -> list[dict[str, object]]:
        with SessionLocal() as db:
            events = list(
                db.execute(select(ProctorEvent).where(ProctorEvent.attempt_id == attempt_id).order_by(ProctorEvent.occurred_at.asc())).scalars().all()
            )
            out: list[dict[str, object]] = []
            running = 0.0
            for e in events:
                running = float(min(100.0, max(0.0, running + float(e.score_delta or 0.0))))
                out.append(
                    {
                        "occurred_at": e.occurred_at,
                        "event_type": e.event_type,
                        "severity": int(e.severity),
                        "score_delta": float(e.score_delta or 0.0),
                        "running_score": running,
                        "agent_name": e.agent_name,
                        "action_taken": e.action_taken,
                        "explanation": e.explanation,
                    }
                )
            return out

    @staticmethod
    def read_report_bytes(*, report_path: str) -> bytes:
        p = Path(report_path)
        return p.read_bytes()

    @staticmethod
    def get_student_id_for_attempt(*, attempt_id: int) -> int | None:
        with SessionLocal() as db:
            a = db.get(ExamAttempt, attempt_id)
            return a.student_id if a else None

    @staticmethod
    def verify_report_for_attempt(*, attempt_id: int) -> dict[str, object]:
        """
        Verifies tamper-evidence by checking:
        - PDF sha256 matches stored sha256
        - HMAC matches recomputed HMAC using canonical payload used at generation time
        """
        with SessionLocal() as db:
            attempt = db.get(ExamAttempt, attempt_id)
            if not attempt:
                return {"ok": False, "message": "Attempt not found."}
            rep = db.execute(select(PdfReport).where(PdfReport.attempt_id == attempt_id)).scalar_one_or_none()
            if not rep:
                return {"ok": False, "message": "Report not found."}
            exam = db.get(Exam, attempt.exam_id)
            student = db.get(Student, attempt.student_id)
            if not exam or not student:
                return {"ok": False, "message": "Exam/student not found."}

            # Rebuild the canonical payload shape used by generation.
            events = list(
                db.execute(select(ProctorEvent).where(ProctorEvent.attempt_id == attempt.id).order_by(ProctorEvent.occurred_at.asc())).scalars().all()
            )
            xai_summary = (
                "The cheating score is computed as a non-binary risk signal over time. "
                "Events are weighted by severity and strictness, then interventions are chosen using a least-intrusive ladder. "
                "Escalation indicates the system requests human review rather than auto-punishment."
            )
            pdf_payload = {
                "meta": {
                    "student_name": student.full_name,
                    "prn_number": student.prn_number,
                    "exam_title": exam.title,
                    "subject": exam.subject,
                },
                "score": float(attempt.score or 0.0),
                "max_score": float(attempt.max_score or 0.0),
                "cheating_score": float(attempt.cheating_score or 0.0),
                "integrity_status": attempt.integrity_status,
                "xai_summary": xai_summary,
                "events": [
                    {
                        "occurred_at": (e.occurred_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if e.occurred_at else ""),
                        "event_type": e.event_type,
                        "severity": e.severity,
                        "action_taken": e.action_taken,
                        "explanation": e.explanation,
                    }
                    for e in events
                ],
            }

            v = verify_pdf_tamper_evident(
                pdf_path=rep.file_path,
                payload=pdf_payload,
                expected_sha256=rep.sha256_hex,
                expected_hmac=rep.hmac_hex,
            )
            return {"ok": v.ok, "message": v.message, "sha256_hex": v.sha256_hex, "hmac_hex": v.hmac_hex, "key_id": rep.signer_key_id}
