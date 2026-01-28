from __future__ import annotations

from sqlalchemy import select

from ..db import SessionLocal
from ..models import Admin, Student


class UserService:
    @staticmethod
    def get_student(student_id: int) -> Student | None:
        with SessionLocal() as db:
            return db.execute(select(Student).where(Student.id == student_id)).scalar_one_or_none()

    @staticmethod
    def get_admin(admin_id: int) -> Admin | None:
        with SessionLocal() as db:
            return db.execute(select(Admin).where(Admin.id == admin_id)).scalar_one_or_none()

