from __future__ import annotations

import streamlit as st

from src.seb.config_generator import SebConfig, generate_seb_plist_xml
from src.services.exam_service import ExamService
from src.services.seb_service import SebService
from src.ui.bootstrap import bootstrap
from src.ui.session import require_role


bootstrap(page_title="SEB Setup • Proctoring System")
require_role("admin")

st.title("Safe Exam Browser (SEB) Setup")
st.caption("Generate a SEB config file (.seb) that launches the exam in lockdown mode (best-effort).")

exams = ExamService.list_active_exams()
if not exams:
    st.info("No active exams. Create and publish an exam first.")
    st.stop()

exam_id = st.selectbox("Select exam", options=[e.id for e in exams], format_func=lambda x: f"{x} • {next(e.title for e in exams if e.id==x)}")
exam = ExamService.get_exam(int(exam_id))
if not exam:
    st.error("Exam not found.")
    st.stop()

st.divider()
st.subheader("1) Enforce SEB requirement for this exam")
require_seb = st.toggle("Require Safe Exam Browser to start exam", value=bool(getattr(exam, "require_seb", False)))
if require_seb != bool(getattr(exam, "require_seb", False)):
    # lightweight update without building a full edit flow
    ExamService.set_require_seb(exam_id=exam.id, require_seb=require_seb)
    st.success("Updated exam SEB requirement.")
    st.rerun()

st.divider()
st.subheader("2) Issue a tokenized SEB Start URL")
base_url = st.text_input(
    "Your deployment URL (base)",
    value="http://localhost:8503",
    help="In production set this to your real domain, e.g. https://your-app.example",
)
ttl = st.number_input("Token TTL (minutes)", min_value=15, max_value=720, value=180, step=15)

issued = None
if st.button("Issue SEB Token", type="primary"):
    r = SebService.issue_token(exam_id=exam.id, ttl_minutes=int(ttl))
    if r.ok and r.token:
        issued = r.token
        st.session_state["last_seb_token"] = issued
        st.success(r.message)
    else:
        st.error(r.message)

token = st.session_state.get("last_seb_token", "")
start_url = f"{base_url.rstrip('/')}/?exam_id={exam.id}&seb_token={token}"
st.code(start_url, language="text")

st.divider()
st.subheader("3) Download .seb configuration")
cfg_bytes = generate_seb_plist_xml(SebConfig(start_url=start_url, allow_quit=True, show_taskbar=False))
st.download_button(
    "Download SEB Config (.seb)",
    data=cfg_bytes,
    file_name=f"exam_{exam.id}_seb_config.seb",
    mime="application/octet-stream",
)

st.info(
    "Student workflow: install Safe Exam Browser → open this .seb file → SEB launches and loads the Start URL → "
    "the exam attempt page will verify the token and allow the attempt."
)

