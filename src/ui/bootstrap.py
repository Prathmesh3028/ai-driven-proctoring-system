from __future__ import annotations

import streamlit as st

from ..db import init_db


def ensure_session_keys() -> None:
    st.session_state.setdefault("role", None)  # "student" | "admin"
    st.session_state.setdefault("user_id", None)
    st.session_state.setdefault("selected_exam_id", None)


def bootstrap(*, page_title: str) -> None:
    st.set_page_config(
        page_title=page_title,
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    ensure_session_keys()
    init_db()

