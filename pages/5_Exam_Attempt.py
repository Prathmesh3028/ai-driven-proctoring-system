from __future__ import annotations

import json
from typing import Any

import streamlit as st

from src.agents.agents import build_agent_system, find_monitoring_agent
from src.agents.events import ProctorEventMsg
from src.services.attempt_service import AttemptService
from src.services.exam_service import ExamService
from src.services.risk_profile_service import RiskProfileService
from src.services.seb_service import SebService
from src.services.user_service import UserService
from src.ui.bootstrap import bootstrap
from src.ui.session import require_role


bootstrap(page_title="Exam Attempt • Proctoring System")
require_role("student")

student = UserService.get_student(st.session_state["user_id"])
exam_id = st.session_state.get("selected_exam_id")

st.title("Exam Attempt")

if not student:
    st.error("Student not found.")
    st.stop()
if not exam_id:
    st.warning("No exam selected. Go to Student Dashboard to start an exam.")
    st.stop()

exam, questions = ExamService.get_exam_with_questions(int(exam_id))
if not exam:
    st.error("Exam not found.")
    st.stop()

# SEB gate (if required)
def _get_query_param(name: str) -> str:
    try:
        # Streamlit 1.30+
        return str(st.query_params.get(name, "") or "")
    except Exception:
        qp = st.experimental_get_query_params()
        return str((qp.get(name, [""]) or [""])[0])


if bool(getattr(exam, "require_seb", False)):
    token = _get_query_param("seb_token")
    v = SebService.validate_and_mark_used(exam_id=exam.id, token=token, student_id=student.id)
    if not v.ok:
        st.error("This exam requires Safe Exam Browser (SEB).")
        st.info("Open the exam using the provided .seb configuration file from your admin/teacher.")
        st.caption(f"Reason: {v.message}")
        st.stop()

# Create or fetch attempt
attempt = AttemptService.get_or_create_attempt(exam_id=exam.id, student_id=student.id)

st.caption(f"Student: **{student.full_name}** • PRN: `{student.prn_number}` • Exam: **{exam.title}** (Strictness {exam.strictness_level}/5)")


def _ensure_agentic_runtime() -> None:
    key = f"proctor_ctx_{attempt.id}"
    if key in st.session_state:
        return

    # Persistent memory: load per-student thresholds
    profile = RiskProfileService.get_or_create(student_id=student.id)

    ctx = build_agent_system(strictness_level=int(exam.strictness_level))

    mem = ctx.memory.get(attempt.id)
    mem.risk_warn_threshold = float(profile.risk_warn_threshold)
    mem.risk_pause_threshold = float(profile.risk_pause_threshold)
    mem.risk_escalate_threshold = float(profile.risk_escalate_threshold)

    # Persist events to DB + also keep a small UI feed
    ui_feed: list[dict[str, Any]] = []

    def persist(msg: ProctorEventMsg) -> None:
        payload_json = json.dumps(msg.payload, separators=(",", ":"), ensure_ascii=False)
        score_delta = 0.0
        action_taken = "none"

        if msg.type == "analysis.risk_update":
            # Map analysis delta to a bounded cheating-score increment
            delta = float(msg.payload.get("delta", 0.0))
            score_delta = float(min(10.0, max(0.0, delta / 3.0)))
        elif msg.type.startswith("action."):
            action_taken = msg.type.split(".", 1)[1]

        AttemptService.record_event(
            attempt_id=msg.attempt_id,
            event_type=str(msg.type),
            severity=int(msg.severity),
            score_delta=score_delta,
            explanation=msg.explanation,
            agent_name=msg.agent,
            action_taken=action_taken,
            payload_json=payload_json,
        )

        ui_feed.append(
            {
                "type": msg.type,
                "severity": msg.severity,
                "agent": msg.agent,
                "explanation": msg.explanation,
            }
        )
        # keep only recent
        if len(ui_feed) > 50:
            del ui_feed[:10]

        # Persist learning updates to the student's risk profile
        if msg.type == "learn.threshold_update":
            RiskProfileService.update_thresholds(
                student_id=student.id,
                risk_warn_threshold=float(msg.payload.get("risk_warn_threshold", mem.risk_warn_threshold)),
                risk_pause_threshold=float(msg.payload.get("risk_pause_threshold", mem.risk_pause_threshold)),
                risk_escalate_threshold=float(msg.payload.get("risk_escalate_threshold", mem.risk_escalate_threshold)),
            )

    ctx.bus.subscribe("monitor.", persist)
    ctx.bus.subscribe("analysis.", persist)
    ctx.bus.subscribe("action.", persist)
    ctx.bus.subscribe("learn.", persist)

    st.session_state[key] = {"ctx": ctx, "ui_feed": ui_feed}


_ensure_agentic_runtime()
runtime = st.session_state[f"proctor_ctx_{attempt.id}"]
ctx = runtime["ctx"]
ui_feed = runtime["ui_feed"]
monitor = find_monitoring_agent(ctx)

st.divider()
left, right = st.columns([1.3, 1])

with left:
    st.subheader("Questions")
    if not questions:
        st.warning("This exam has no questions yet. Ask the admin to add questions in Admin Dashboard.")
    else:
        saved_answers = json.loads(attempt.answers_json or "{}")
        answers: dict[str, str] = {}
        for q in questions:
            st.markdown(f"**Q{q.id}.** {q.prompt}")
            chosen = st.radio(
                "Choose one",
                options=["A", "B", "C", "D"],
                index=["A", "B", "C", "D"].index(saved_answers.get(str(q.id), "A")) if saved_answers.get(str(q.id)) else 0,
                key=f"q_{q.id}",
                horizontal=True,
            )
            answers[str(q.id)] = chosen
            st.caption(f"A) {q.option_a}  •  B) {q.option_b}  •  C) {q.option_c}  •  D) {q.option_d}")
            st.divider()

        col_save, col_submit = st.columns([1, 1])
        with col_save:
            if st.button("Save Progress"):
                AttemptService.save_answers(attempt_id=attempt.id, answers=answers)
                st.success("Saved.")
        with col_submit:
            if st.button("Submit Exam", type="primary"):
                AttemptService.save_answers(attempt_id=attempt.id, answers=answers)
                res = AttemptService.submit_attempt(attempt_id=attempt.id)
                if res.ok:
                    st.success(res.message)
                    st.info("Your attempt is submitted. Admin can download the signed PDF report.")
                else:
                    st.error(res.message)

with right:
    st.subheader("Live Proctoring (Agentic AI)")
    st.caption("Demo mode (always available) + Real mode (requires proctoring extras).")

    with st.expander("Real proctoring (Webcam + Mic)", expanded=False):
        st.write("If installed, the webcam/mic stream feeds the Monitoring Agent (no raw video stored).")
        st.code("pip install -r requirements-proctoring.txt", language="bash")

        try:
            from streamlit_webrtc import webrtc_streamer  # type: ignore
            from src.proctoring.webrtc_processors import MonitorConfig, ProctorAudioProcessor, ProctorVideoProcessor

            cfg = MonitorConfig(strictness_level=int(exam.strictness_level))

            def emit(event_type: str, *, severity: int, payload: dict[str, Any], explanation: str) -> None:
                ctx.bus.publish(
                    ProctorEventMsg(
                        attempt_id=attempt.id,
                        type=event_type,  # type: ignore[arg-type]
                        severity=severity,
                        payload=payload,
                        explanation=explanation,
                        agent="MonitoringAgent(WebRTC)",
                    )
                )

            video_processor = ProctorVideoProcessor()
            audio_processor = ProctorAudioProcessor()
            video_processor.init(cfg=cfg, emit=emit)
            audio_processor.init(cfg=cfg, emit=emit)

            webrtc_streamer(
                key=f"webrtc_{attempt.id}",
                video_processor_factory=lambda: video_processor,
                audio_processor_factory=lambda: audio_processor,
                media_stream_constraints={"video": True, "audio": True},
                async_processing=True,
            )

            st.caption("Tip: multiple faces / face absent / noise bursts will automatically generate proctor events.")
        except Exception as ex:
            st.warning(f"Real proctoring not available in this environment: {ex}")

    if st.button("Simulate: Focus Lost (Tab Switch)"):
        monitor.observe_simulated(attempt.id, kind="focus_lost")
        st.rerun()
    if st.button("Simulate: Noise Burst"):
        monitor.observe_simulated(attempt.id, kind="noise_burst")
        st.rerun()
    if st.button("Simulate: Gaze Away"):
        monitor.observe_simulated(attempt.id, kind="gaze_away")
        st.rerun()
    if st.button("Simulate: Face Absent"):
        monitor.observe_simulated(attempt.id, kind="face_absent")
        st.rerun()
    if st.button("Simulate: Multiple Faces"):
        monitor.observe_simulated(attempt.id, kind="multiple_faces")
        st.rerun()

    st.divider()
    st.subheader("Explainable Agent Feed")
    if not ui_feed:
        st.info("No proctoring events yet.")
    else:
        for item in reversed(ui_feed[-12:]):
            st.markdown(f"**{item['type']}** • severity {item['severity']} • _{item['agent']}_")
            if item.get("explanation"):
                st.caption(item["explanation"])

    st.divider()
    st.subheader("Cheating Score (non-binary)")
    # refresh latest attempt state from DB
    latest = AttemptService.get_or_create_attempt(exam_id=exam.id, student_id=student.id)
    st.metric("Current score (0-100)", f"{float(latest.cheating_score or 0.0):.1f}", help="Derived from event deltas; not a binary cheating verdict.")
    st.write(f"Integrity status: **{latest.integrity_status}**")

