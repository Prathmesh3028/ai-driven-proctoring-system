from __future__ import annotations

from sqlalchemy import text


def _has_column(conn, table: str, column: str) -> bool:
    rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    return any(r[1] == column for r in rows)  # (cid, name, type, notnull, dflt_value, pk)


def apply_migrations(conn) -> None:
    """
    Lightweight SQLite migrations for demo/competition:
    - Adds new columns without requiring Alembic.
    """
    # exams.require_seb
    if conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='exams'")).fetchone():
        if not _has_column(conn, "exams", "require_seb"):
            # SQLite uses INTEGER for booleans
            conn.execute(text("ALTER TABLE exams ADD COLUMN require_seb INTEGER NOT NULL DEFAULT 0"))

    # Ensure seb_access_tokens table exists for token gating.
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS seb_access_tokens (
              id INTEGER PRIMARY KEY,
              exam_id INTEGER NOT NULL,
              token VARCHAR(80) NOT NULL UNIQUE,
              created_at DATETIME,
              expires_at DATETIME,
              used_at DATETIME,
              used_by_student_id INTEGER,
              FOREIGN KEY(exam_id) REFERENCES exams(id),
              FOREIGN KEY(used_by_student_id) REFERENCES students(id)
            )
            """
        )
    )

