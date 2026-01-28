from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

from src.services.attempt_service import AttemptService
from src.services.exam_service import ExamService
from src.ui.bootstrap import bootstrap


bootstrap(page_title="Judge Mode • Proctoring System")

st.title("Judge Mode (Competition Demo)")
st.caption("A judge-friendly visualization of OBSERVE → ANALYZE → DECIDE → ACT → LEARN → REPORT for one attempt.")


def stage_for_event(event_type: str) -> str:
    if event_type.startswith("monitor."):
        return "OBSERVE"
    if event_type.startswith("analysis."):
        return "ANALYZE"
    if event_type.startswith("action."):
        return "ACT"
    if event_type.startswith("learn."):
        return "LEARN"
    if event_type.startswith("report."):
        return "REPORT"
    return "OTHER"


st.subheader("Select Attempt")
exam_list = ExamService.list_active_exams()
all_exams = exam_list
if not all_exams:
    st.info("No active exams yet. Create one from Admin Dashboard or seed demo data.")
    st.stop()

exam_id = st.selectbox("Exam", options=[e.id for e in all_exams], format_func=lambda x: f"{x} • {next(e.title for e in all_exams if e.id==x)}")
attempt_rows = AttemptService.list_attempts_for_exam(exam_id=int(exam_id))
if not attempt_rows:
    st.info("No attempts for this exam yet. Have a student start + submit an attempt.")
    st.stop()

attempt_id = st.selectbox(
    "Attempt",
    options=[int(r["attempt_id"]) for r in attempt_rows],
    format_func=lambda x: f"Attempt {x} • {next(r['student_name'] for r in attempt_rows if int(r['attempt_id'])==x)}",
)

overview = AttemptService.get_attempt_overview(attempt_id=int(attempt_id))
events = AttemptService.list_events_for_attempt(attempt_id=int(attempt_id))

if not overview:
    st.error("Attempt not found.")
    st.stop()

st.divider()
st.subheader("Outcome Summary")
cols = st.columns(4)
cols[0].metric("Score", f"{overview['score']}/{overview['max_score']}")
cols[1].metric("Cheating Score", f"{float(overview['cheating_score']):.1f} / 100")
cols[2].metric("Integrity", str(overview["integrity_status"]))
cols[3].metric("Status", str(overview["status"]))

st.caption(f"Student: **{overview['student_name']}** • PRN `{overview['prn_number']}` • Exam: **{overview['exam_title']}**")

st.divider()
st.subheader("Timeline (Explainable, non-binary)")
if not events:
    st.info("No proctor events recorded for this attempt yet.")
else:
    df = pd.DataFrame(events)
    df["occurred_at"] = pd.to_datetime(df["occurred_at"], utc=True)
    df["t"] = df["occurred_at"].dt.strftime("%H:%M:%S")
    df["stage"] = df["event_type"].map(stage_for_event)

    # Simple chart via Streamlit native line chart (keeps dependencies minimal)
    chart_df = df[["occurred_at", "running_score"]].set_index("occurred_at")
    st.line_chart(chart_df, height=220)

    st.caption("Running score is derived from persisted event deltas (audit trail).")

    with st.expander("Event table (agent actions + explanations)", expanded=True):
        show = df[["t", "stage", "event_type", "severity", "score_delta", "running_score", "agent_name", "action_taken", "explanation"]].copy()
        st.dataframe(show, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Report (Audit)")
if overview.get("report_path"):
    st.write(f"Report path: `{overview['report_path']}`")
    if st.button("Verify PDF Signature", type="primary"):
        v = AttemptService.verify_report_for_attempt(attempt_id=int(attempt_id))
        if v.get("ok"):
            st.success(str(v.get("message")))
        else:
            st.error(str(v.get("message")))
else:
    st.info("Report not generated yet (student must submit).")

st.divider()
st.subheader("Judge explanation (what to say)")
st.markdown(
    """
- **OBSERVE**: monitoring events (webcam/mic/tab focus) become standardized `monitor.*` signals.
- **ANALYZE**: those signals are converted into a time-aware, non-binary risk signal (cheating score trajectory).
- **DECIDE/ACT**: the system takes least-intrusive actions (warn → pause → escalate) and records them for audit.
- **LEARN**: thresholds adapt and persist per student via the risk profile (reduces false positives over time).
- **REPORT**: a signed PDF is generated and can be verified (tamper-evident).
"""
)

