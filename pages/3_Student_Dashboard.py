from __future__ import annotations

import datetime as dt

import streamlit as st

from src.services.exam_service import ExamService
from src.services.user_service import UserService
from src.ui.bootstrap import bootstrap
from src.ui.session import require_role


bootstrap(page_title="Student Dashboard • Proctoring System")
require_role("student")

student = UserService.get_student(st.session_state["user_id"])
st.title("Student Dashboard")

if not student:
    st.error("Student account not found.")
    st.stop()

st.caption(f"Logged in as **{student.full_name}** • PRN: `{student.prn_number}` • Dept: {student.department}")

st.subheader("Active Exams")
exams = ExamService.list_active_exams()

if not exams:
    st.info("No active exams yet. Ask your teacher/admin to publish an exam.")
    st.stop()

rows = []
for e in exams:
    when = e.scheduled_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if e.scheduled_at else "Not scheduled"
    rows.append(
        {
            "Exam ID": e.id,
            "Title": e.title,
            "Subject": e.subject,
            "Duration (min)": e.duration_minutes,
            "Scheduled": when,
            "Strictness": e.strictness_level,
            "Status": "Active" if e.is_active else "Inactive",
        }
    )

st.dataframe(rows, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Start Exam")
exam_ids = [e.id for e in exams]
selected = st.selectbox("Choose an exam to view instructions / start", options=exam_ids, format_func=lambda x: f"{x} • {next(e.title for e in exams if e.id==x)}")
chosen_exam = next(e for e in exams if e.id == selected)

with st.expander("Exam Instructions", expanded=True):
    st.write(chosen_exam.instructions or "No instructions provided.")
    st.write(f"Duration: **{chosen_exam.duration_minutes} min** • Strictness: **{chosen_exam.strictness_level}/5**")

if st.button("Start Exam (Proctoring Initiates)", type="primary"):
    st.session_state["selected_exam_id"] = int(chosen_exam.id)
    st.switch_page("pages/5_Exam_Attempt.py")

