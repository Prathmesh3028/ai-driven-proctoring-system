from __future__ import annotations

import streamlit as st

from src.services.seed_service import SeedService
from src.ui.bootstrap import bootstrap


bootstrap(page_title="Demo Setup • Proctoring System")

st.title("Demo Setup")
st.caption("One-click seeding for judge demos (creates demo admin, student, exam, questions).")

st.warning("Use only for demos. This writes into the local SQLite DB.")

confirm = st.text_input("Type SEED to enable demo seeding", placeholder="SEED")
if st.button("Seed Demo Data", type="primary", disabled=(confirm.strip().upper() != "SEED")):
    res = SeedService.seed_demo_data()
    if res.ok:
        st.success(res.message)
        st.subheader("Demo Credentials")
        st.code(
            f"Admin Email: {res.admin_email}\nAdmin Password: {res.admin_password}\n\nStudent PRN: {res.student_prn}\nStudent Password: {res.student_password}\n\nExam ID: {res.exam_id}",
            language="text",
        )
        st.info("Next: login as Admin to verify the exam and add questions, or login as Student to start the exam.")
    else:
        st.error(res.message)

