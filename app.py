from __future__ import annotations

import streamlit as st

from src.ui.bootstrap import bootstrap
from src.ui.session import logout
from src.db import DB_PATH


bootstrap(page_title="Agentic AI Adaptive Proctoring System")

st.title("Agentic AI-Based Adaptive Proctoring System")
st.caption("Secure and ethical online examinations with multi-agent autonomy, explainability, and audit-ready reporting.")

role = st.session_state.get("role")
user_id = st.session_state.get("user_id")

with st.sidebar:
    st.subheader("Navigation")
    st.page_link("pages/0_Demo_Setup.py", label="Demo Setup", icon="🧪")
    st.page_link("pages/1_Student_Auth.py", label="Student Auth", icon="🎓")
    st.page_link("pages/2_Admin_Auth.py", label="Admin Auth", icon="🧑‍🏫")
    st.page_link("pages/3_Student_Dashboard.py", label="Student Dashboard", icon="📚")
    st.page_link("pages/4_Admin_Dashboard.py", label="Admin Dashboard", icon="🗂️")
    st.page_link("pages/5_Exam_Attempt.py", label="Exam Attempt", icon="📝")
    st.page_link("pages/6_Judge_Mode.py", label="Judge Mode", icon="🏆")
    st.page_link("pages/7_SEB_Setup.py", label="SEB Setup", icon="🔒")
    st.divider()
    st.write(f"**Session**: `{role or 'anonymous'}`")
    st.caption(f"DB: `{DB_PATH}`")
    if role and user_id:
        if st.button("Logout", use_container_width=True):
            logout()
            st.rerun()

col1, col2 = st.columns([1.2, 1])
with col1:
    st.subheader("What judges will see in the demo")
    st.markdown(
        """
- **Two independent login systems** (Student PRN, Admin email)
- **Exam management** (Admin creates, activates/deactivates)
- **Agentic proctoring loop** (next step): agents coordinate via an event bus
- **Explainable cheating score** (non-binary) with ethical escalation
- **Signed PDF report** (next step): tamper-evident, audit-ready, downloadable
"""
    )

with col2:
    st.subheader("Get started")
    if not role:
        st.info("Choose one of the auth pages from the sidebar to register/login.")
    else:
        st.success(f"Logged in as **{role}** (id={user_id}). Use the sidebar to open your dashboard.")

st.divider()
st.subheader("Ethics & privacy baseline (enforced)")
st.markdown(
    """
- No raw video is stored (events only).
- Interventions follow **least intrusive** principle.
- Decisions are **explainable** and logged for audit.
"""
)

