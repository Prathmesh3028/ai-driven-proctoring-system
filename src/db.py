from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .paths import PROJECT_ROOT


def _default_db_path() -> str:
    """
    IMPORTANT: must be stable across Streamlit pages/ports.
    Default DB lives in the project root, not current working directory.
    Override with PROCTOR_DB_PATH (absolute or relative to project root).
    """
    p = os.getenv("PROCTOR_DB_PATH")
    if p:
        pp = Path(p)
        if not pp.is_absolute():
            pp = PROJECT_ROOT / pp
        return str(pp)
    return str(PROJECT_ROOT / "proctoring.sqlite3")


DB_PATH = _default_db_path()
ENGINE = create_engine(f"sqlite:///{DB_PATH}", future=True)
SessionLocal = sessionmaker(bind=ENGINE, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    # Import models so metadata is registered
    from . import models  # noqa: F401
    from .migrations import apply_migrations

    # Apply lightweight migrations first (SQLite-friendly)
    with ENGINE.begin() as conn:
        apply_migrations(conn)

    Base.metadata.create_all(bind=ENGINE)

