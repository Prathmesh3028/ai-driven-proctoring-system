from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from ..db import SessionLocal
from ..models import Admin, Student
from ..security import hash_password, verify_password


@dataclass(frozen=True)
class AuthResult:
    ok: bool
    message: str
    user_id: int | None = None
    role: str | None = None  # "student" | "admin"


def _norm_email(email: str) -> str:
    return (email or "").strip().lower()


def _norm_prn(prn: str) -> str:
    return (prn or "").strip()


class AuthService:
    @staticmethod
    def register_student(*, full_name: str, department: str, roll_number: str, prn_number: str, gmail_id: str, password: str) -> AuthResult:
        prn = _norm_prn(prn_number)
        gmail = _norm_email(gmail_id)
        if not prn:
            return AuthResult(False, "PRN Number is required.")
        if not gmail.endswith("@gmail.com"):
            return AuthResult(False, "Gmail ID must be a valid Gmail address (…@gmail.com).")

        try:
            pwd_hash = hash_password(password)
        except ValueError as e:
            return AuthResult(False, str(e))

        with SessionLocal() as db:
            exists = db.execute(select(Student).where(Student.prn_number == prn)).scalar_one_or_none()
            if exists:
                return AuthResult(False, "PRN Number already registered.")

            s = Student(
                full_name=full_name.strip(),
                department=department.strip(),
                roll_number=roll_number.strip(),
                prn_number=prn,
                gmail_id=gmail,
                password_hash=pwd_hash,
            )
            db.add(s)
            db.commit()
            db.refresh(s)
            return AuthResult(True, "Student registered successfully.", user_id=s.id, role="student")

    @staticmethod
    def authenticate_student(*, prn_number: str, password: str) -> AuthResult:
        prn = _norm_prn(prn_number)
        if not prn:
            return AuthResult(False, "PRN Number is required.")
        with SessionLocal() as db:
            s = db.execute(select(Student).where(Student.prn_number == prn, Student.is_active.is_(True))).scalar_one_or_none()
            if not s:
                return AuthResult(False, "Invalid PRN or password.")
            if not verify_password(password, s.password_hash):
                return AuthResult(False, "Invalid PRN or password.")
            return AuthResult(True, "Login successful.", user_id=s.id, role="student")

    @staticmethod
    def register_admin(*, full_name: str, subject_name: str, institutional_email: str, password: str) -> AuthResult:
        email = _norm_email(institutional_email)
        if not email or "@" not in email:
            return AuthResult(False, "Institutional Email is required.")

        try:
            pwd_hash = hash_password(password)
        except ValueError as e:
            return AuthResult(False, str(e))

        with SessionLocal() as db:
            exists = db.execute(select(Admin).where(Admin.institutional_email == email)).scalar_one_or_none()
            if exists:
                return AuthResult(False, "Admin email already registered.")

            a = Admin(full_name=full_name.strip(), subject_name=subject_name.strip(), institutional_email=email, password_hash=pwd_hash)
            db.add(a)
            db.commit()
            db.refresh(a)
            return AuthResult(True, "Admin registered successfully.", user_id=a.id, role="admin")

    @staticmethod
    def authenticate_admin(*, institutional_email: str, password: str) -> AuthResult:
        email = _norm_email(institutional_email)
        if not email:
            return AuthResult(False, "Institutional Email is required.")
        with SessionLocal() as db:
            a = db.execute(select(Admin).where(Admin.institutional_email == email, Admin.is_active.is_(True))).scalar_one_or_none()
            if not a:
                return AuthResult(False, "Invalid email or password.")
            if not verify_password(password, a.password_hash):
                return AuthResult(False, "Invalid email or password.")
            return AuthResult(True, "Login successful.", user_id=a.id, role="admin")

