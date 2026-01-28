from __future__ import annotations

import streamlit as st


def login(*, role: str, user_id: int) -> None:
    st.session_state["role"] = role
    st.session_state["user_id"] = user_id


def logout() -> None:
    st.session_state["role"] = None
    st.session_state["user_id"] = None
    st.session_state["selected_exam_id"] = None


def require_role(role: str) -> None:
    if st.session_state.get("role") != role or not st.session_state.get("user_id"):
        st.warning("You must log in to access this page.")
        st.stop()

