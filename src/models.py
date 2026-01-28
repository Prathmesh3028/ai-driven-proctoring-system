from __future__ import annotations

import datetime as dt
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    department: Mapped[str] = mapped_column(String(200), nullable=False)
    roll_number: Mapped[str] = mapped_column(String(50), nullable=False)
    prn_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    gmail_id: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    attempts: Mapped[list["ExamAttempt"]] = relationship(back_populates="student", cascade="all, delete-orphan")


class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(200), nullable=False)
    institutional_email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    exams: Mapped[list["Exam"]] = relationship(back_populates="created_by", cascade="all, delete-orphan")


class Exam(Base):
    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, default="")
    scheduled_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    num_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    strictness_level: Mapped[int] = mapped_column(Integer, nullable=False, default=2)  # 1..5
    require_seb: Mapped[bool] = mapped_column(Boolean, default=False)  # Safe Exam Browser required
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))

    created_by_admin_id: Mapped[int] = mapped_column(Integer, ForeignKey("admins.id"), nullable=False, index=True)
    created_by: Mapped["Admin"] = relationship(back_populates="exams")

    questions: Mapped[list["ExamQuestion"]] = relationship(back_populates="exam", cascade="all, delete-orphan")
    attempts: Mapped[list["ExamAttempt"]] = relationship(back_populates="exam", cascade="all, delete-orphan")


class ExamQuestion(Base):
    __tablename__ = "exam_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("exams.id"), nullable=False, index=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    option_a: Mapped[str] = mapped_column(Text, nullable=False)
    option_b: Mapped[str] = mapped_column(Text, nullable=False)
    option_c: Mapped[str] = mapped_column(Text, nullable=False)
    option_d: Mapped[str] = mapped_column(Text, nullable=False)
    correct_option: Mapped[str] = mapped_column(String(1), nullable=False)  # A/B/C/D
    points: Mapped[float] = mapped_column(Float, default=1.0)

    exam: Mapped["Exam"] = relationship(back_populates="questions")

    __table_args__ = (
        CheckConstraint("correct_option IN ('A','B','C','D')", name="ck_correct_option"),
    )


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("exams.id"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id"), nullable=False, index=True)

    started_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))
    submitted_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="in_progress", index=True)  # in_progress/submitted/paused

    score: Mapped[float] = mapped_column(Float, default=0.0)
    max_score: Mapped[float] = mapped_column(Float, default=0.0)

    cheating_score: Mapped[float] = mapped_column(Float, default=0.0)
    integrity_status: Mapped[str] = mapped_column(String(30), default="pending", index=True)  # pending/cleared/suspicious/confirmed

    answers_json: Mapped[str] = mapped_column(Text, default="{}")  # simple demo storage

    exam: Mapped["Exam"] = relationship(back_populates="attempts")
    student: Mapped["Student"] = relationship(back_populates="attempts")
    events: Mapped[list["ProctorEvent"]] = relationship(back_populates="attempt", cascade="all, delete-orphan")
    report: Mapped[Optional["PdfReport"]] = relationship(back_populates="attempt", cascade="all, delete-orphan", uselist=False)

    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_attempt_exam_student"),
        Index("ix_attempt_exam_status", "exam_id", "status"),
    )


class ProctorEvent(Base):
    __tablename__ = "proctor_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("exam_attempts.id"), nullable=False, index=True)

    occurred_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc), index=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)  # tab_switch, multiple_faces, gaze_away, noise, ...
    severity: Mapped[int] = mapped_column(Integer, default=1)  # 1..5
    score_delta: Mapped[float] = mapped_column(Float, default=0.0)
    explanation: Mapped[str] = mapped_column(Text, default="")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")  # derived metrics only; no raw media

    agent_name: Mapped[str] = mapped_column(String(80), default="unknown")
    action_taken: Mapped[str] = mapped_column(String(80), default="none")  # warn, pause, escalate, ...

    attempt: Mapped["ExamAttempt"] = relationship(back_populates="events")


class PdfReport(Base):
    __tablename__ = "pdf_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(Integer, ForeignKey("exam_attempts.id"), nullable=False, unique=True, index=True)

    generated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    sha256_hex: Mapped[str] = mapped_column(String(64), nullable=False)
    hmac_hex: Mapped[str] = mapped_column(String(64), nullable=False)
    signer_key_id: Mapped[str] = mapped_column(String(64), nullable=False, default="local-dev")

    attempt: Mapped["ExamAttempt"] = relationship(back_populates="report")


class StudentRiskProfile(Base):
    """
    Persistent learning & memory across sessions (per student).
    Stores adaptive thresholds + counters influenced by HITL feedback.
    """

    __tablename__ = "student_risk_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id"), nullable=False, unique=True, index=True)

    risk_warn_threshold: Mapped[float] = mapped_column(Float, default=25.0)
    risk_pause_threshold: Mapped[float] = mapped_column(Float, default=55.0)
    risk_escalate_threshold: Mapped[float] = mapped_column(Float, default=75.0)

    false_positive_count: Mapped[int] = mapped_column(Integer, default=0)
    confirmed_violation_count: Mapped[int] = mapped_column(Integer, default=0)

    last_updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))


class SebAccessToken(Base):
    __tablename__ = "seb_access_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("exams.id"), nullable=False, index=True)
    token: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc))
    expires_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    used_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    used_by_student_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("students.id"), nullable=True)

