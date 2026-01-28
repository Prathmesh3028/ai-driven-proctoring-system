from __future__ import annotations

import datetime as dt

import streamlit as st

from src.services.attempt_service import AttemptService
from src.services.exam_service import ExamService
from src.services.question_service import QuestionService
from src.services.risk_profile_service import RiskProfileService
from src.services.user_service import UserService
from src.ui.bootstrap import bootstrap
from src.ui.session import require_role


bootstrap(page_title="Admin Dashboard • Proctoring System")
require_role("admin")

admin = UserService.get_admin(st.session_state["user_id"])
st.title("Admin Dashboard")

if not admin:
    st.error("Admin account not found.")
    st.stop()

st.caption(f"Logged in as **{admin.full_name}** • Subject: **{admin.subject_name}** • Email: `{admin.institutional_email}`")

st.subheader("Create Exam")
with st.form("create_exam", clear_on_submit=True):
    title = st.text_input("Exam Name / Title", key="create_exam_title")
    subject = st.text_input("Subject", value=admin.subject_name, key="create_exam_subject")
    instructions = st.text_area("Instructions for Students", height=120, key="create_exam_instructions")
    scheduled = st.date_input("Exam Date (optional)", value=None, key="create_exam_date")
    scheduled_time = st.time_input("Exam Time (optional)", value=None, key="create_exam_time")
    duration = st.number_input("Duration (minutes)", min_value=1, max_value=300, value=30, step=5, key="create_exam_duration")
    num_q = st.number_input("Number of Questions", min_value=1, max_value=200, value=10, step=1, key="create_exam_num_q")
    strict = st.slider("Proctoring Strictness (1=Lenient, 5=Strict)", min_value=1, max_value=5, value=2, key="create_exam_strict")
    is_active = st.checkbox("Publish (Active)", value=True, key="create_exam_active")

    submitted = st.form_submit_button("Create Exam", type="primary")
    if submitted:
        scheduled_at = None
        if scheduled and scheduled_time:
            scheduled_at = dt.datetime.combine(scheduled, scheduled_time, tzinfo=dt.timezone.utc)

        res = ExamService.create_exam(
            admin_id=admin.id,
            title=title,
            subject=subject,
            instructions=instructions,
            scheduled_at=scheduled_at,
            duration_minutes=int(duration),
            num_questions=int(num_q),
            strictness_level=int(strict),
            is_active=is_active,
        )
        if res.ok:
            st.success(f"{res.message} (Exam ID: {res.id})")
        else:
            st.error(res.message)

st.divider()
st.subheader("Your Exams")
exams = ExamService.list_admin_exams(admin_id=admin.id)
if not exams:
    st.info("No exams created yet.")
    st.stop()

for e in exams:
    with st.container(border=True):
        cols = st.columns([2.5, 1.2, 1, 1, 1.1, 1.1])
        cols[0].markdown(f"**{e.title}**  \nSubject: `{e.subject}`  \nExam ID: `{e.id}`")
        cols[1].write(f"Duration: **{e.duration_minutes}** min")
        cols[2].write(f"Qns: **{e.num_questions}**")
        cols[3].write(f"Strict: **{e.strictness_level}**")
        cols[4].write("Status:")
        new_active = cols[4].toggle("Active", value=bool(e.is_active), key=f"toggle_{e.id}")
        if new_active != bool(e.is_active):
            ExamService.set_active(exam_id=e.id, is_active=new_active)
            st.rerun()

        if cols[5].button("Delete", key=f"del_{e.id}"):
            ExamService.delete_exam(exam_id=e.id)
            st.rerun()

        if e.instructions:
            with st.expander("Instructions"):
                st.write(e.instructions)

        with st.expander("Questions (Create / Manage)", expanded=False):
            qs = QuestionService.list_questions(exam_id=e.id)
            if not qs:
                st.info("No questions yet. Add some below.")
            else:
                for q in qs:
                    qcols = st.columns([6, 1])
                    qcols[0].markdown(f"- **Q{q.id}**: {q.prompt[:120]}")
                    if qcols[1].button("Delete", key=f"del_q_{q.id}"):
                        QuestionService.delete_question(question_id=q.id)
                        st.rerun()

            with st.form(f"add_q_{e.id}", clear_on_submit=True):
                prompt = st.text_area("Prompt", height=90, key=f"q_prompt_{e.id}")
                oa = st.text_input("Option A", key=f"q_oa_{e.id}")
                ob = st.text_input("Option B", key=f"q_ob_{e.id}")
                oc = st.text_input("Option C", key=f"q_oc_{e.id}")
                od = st.text_input("Option D", key=f"q_od_{e.id}")
                correct = st.selectbox("Correct Option", options=["A", "B", "C", "D"], key=f"q_correct_{e.id}")
                points = st.number_input("Points", min_value=0.5, max_value=10.0, value=1.0, step=0.5, key=f"q_points_{e.id}")
                add = st.form_submit_button("Add Question", type="primary")
                if add:
                    res = QuestionService.add_question(
                        exam_id=e.id,
                        prompt=prompt,
                        option_a=oa,
                        option_b=ob,
                        option_c=oc,
                        option_d=od,
                        correct_option=correct,
                        points=float(points),
                    )
                    if res.ok:
                        st.success(res.message)
                        st.rerun()
                    else:
                        st.error(res.message)

        with st.expander("Participation & Reports (PDF)", expanded=False):
            attempts = AttemptService.list_attempts_for_exam(exam_id=e.id)
            if not attempts:
                st.info("No attempts yet.")
            else:
                for row in attempts:
                    st.markdown(
                        f"**{row['student_name']}** • PRN `{row['prn_number']}` • "
                        f"Score {row['score']}/{row['max_score']} • "
                        f"Cheating {row['cheating_score']:.1f} • Status **{row['integrity_status']}**"
                    )
                    if row.get("report_path"):
                        vcols = st.columns([1, 2])
                        if vcols[0].button("Verify Signature", key=f"verify_{row['attempt_id']}"):
                            v = AttemptService.verify_report_for_attempt(attempt_id=int(row["attempt_id"]))  # type: ignore[arg-type]
                            if v.get("ok"):
                                vcols[1].success(str(v.get("message")))
                            else:
                                vcols[1].error(str(v.get("message")))

                        fb = st.columns([1, 1, 2])
                        if fb[0].button("HITL: False Positive", key=f"fp_{row['attempt_id']}"):
                            # reduce unfair punishment by relaxing thresholds for this student
                            prn = str(row.get("prn_number") or "")
                            # we have student_id in DB; use AttemptService helper by resolving attempt id
                            student_id = AttemptService.get_student_id_for_attempt(attempt_id=int(row["attempt_id"]))
                            if student_id:
                                r = RiskProfileService.mark_false_positive(student_id=student_id)
                                fb[2].info(r.message)
                            else:
                                fb[2].error("Unable to resolve student for attempt.")
                        if fb[1].button("HITL: Confirmed Violation", key=f"cv_{row['attempt_id']}"):
                            student_id = AttemptService.get_student_id_for_attempt(attempt_id=int(row["attempt_id"]))
                            if student_id:
                                r = RiskProfileService.mark_confirmed_violation(student_id=student_id)
                                fb[2].warning(r.message)
                            else:
                                fb[2].error("Unable to resolve student for attempt.")

                        try:
                            pdf_bytes = AttemptService.read_report_bytes(report_path=row["report_path"])
                            st.download_button(
                                "Download Signed PDF",
                                data=pdf_bytes,
                                file_name=row.get("report_filename", "report.pdf"),
                                mime="application/pdf",
                                key=f"dl_{row['attempt_id']}",
                            )
                        except Exception as ex:
                            st.error(f"Report file missing/unreadable: {ex}")
                    else:
                        st.caption("Report not generated yet (student must submit).")

st.divider()
st.subheader("Next step")
st.success("Participation + signed PDF downloads are now available per exam once students submit.")

