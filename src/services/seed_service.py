from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from ..db import SessionLocal
from ..models import Admin, Exam, Student
from .auth_service import AuthService
from .exam_service import ExamService
from .question_service import QuestionService


@dataclass(frozen=True)
class SeedResult:
    ok: bool
    message: str
    admin_email: str | None = None
    admin_password: str | None = None
    student_prn: str | None = None
    student_password: str | None = None
    exam_id: int | None = None


class SeedService:
    @staticmethod
    def seed_demo_data() -> SeedResult:
        """
        Idempotent demo seed:
        - Creates 1 admin, 1 student, 1 exam, and a few questions if missing.
        """
        admin_email = "demo.admin@institute.edu"
        admin_pwd = "DemoAdmin@123"
        student_prn = "PRN-DEMO-001"
        student_pwd = "DemoStudent@123"

        # Admin
        with SessionLocal() as db:
            admin = db.execute(select(Admin).where(Admin.institutional_email == admin_email)).scalar_one_or_none()
        if not admin:
            r = AuthService.register_admin(full_name="Demo Admin", subject_name="Artificial Intelligence", institutional_email=admin_email, password=admin_pwd)
            if not r.ok:
                return SeedResult(False, f"Failed to create admin: {r.message}")

        # Student
        with SessionLocal() as db:
            student = db.execute(select(Student).where(Student.prn_number == student_prn)).scalar_one_or_none()
        if not student:
            r = AuthService.register_student(
                full_name="Demo Student",
                department="CSE (AI)",
                roll_number="01",
                prn_number=student_prn,
                gmail_id="demo.student@gmail.com",
                password=student_pwd,
            )
            if not r.ok:
                return SeedResult(False, f"Failed to create student: {r.message}")

        # Exam (owned by admin)
        with SessionLocal() as db:
            admin = db.execute(select(Admin).where(Admin.institutional_email == admin_email)).scalar_one()
            exam = db.execute(select(Exam).where(Exam.created_by_admin_id == admin.id, Exam.title == "Demo Integrity Exam")).scalar_one_or_none()

        if not exam:
            res = ExamService.create_exam(
                admin_id=admin.id,
                title="Demo Integrity Exam",
                subject="Artificial Intelligence",
                instructions=(
                    "Rules:\n"
                    "- Keep your face visible.\n"
                    "- Avoid switching tabs.\n"
                    "- No external assistance.\n"
                    "The proctoring system uses least-intrusive interventions and may request human review."
                ),
                scheduled_at=None,
                duration_minutes=15,
                num_questions=3,
                strictness_level=3,
                is_active=True,
            )
            if not res.ok or not res.id:
                return SeedResult(False, f"Failed to create exam: {res.message}")
            exam_id = res.id
        else:
            exam_id = exam.id

        # Questions
        existing = QuestionService.list_questions(exam_id=exam_id)
        if len(existing) < 3:
            QuestionService.add_question(
                exam_id=exam_id,
                prompt="Which property best describes a non-binary cheating decision in ethical proctoring?",
                option_a="Always ban immediately",
                option_b="Use a continuous risk score with explainability",
                option_c="Store all webcam videos for proof",
                option_d="Ignore anomalies",
                correct_option="B",
                points=1.0,
            )
            QuestionService.add_question(
                exam_id=exam_id,
                prompt="What is the purpose of human-in-the-loop in this system?",
                option_a="To increase punishments automatically",
                option_b="To remove explainability",
                option_c="To reduce unfair punishment and provide final review",
                option_d="To disable proctoring",
                correct_option="C",
                points=1.0,
            )
            QuestionService.add_question(
                exam_id=exam_id,
                prompt="Which is stored for audit in this project?",
                option_a="Raw video frames",
                option_b="Only derived events, scores, and signed reports",
                option_c="Student passwords in plaintext",
                option_d="Browser history",
                correct_option="B",
                points=1.0,
            )

        return SeedResult(
            True,
            "Demo data seeded (idempotent).",
            admin_email=admin_email,
            admin_password=admin_pwd,
            student_prn=student_prn,
            student_password=student_pwd,
            exam_id=exam_id,
        )

