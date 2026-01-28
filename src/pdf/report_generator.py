from __future__ import annotations

import datetime as dt
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..config import load_config
from ..paths import PROJECT_ROOT
from ..security import hmac_sha256_hex, sha256_hex


@dataclass(frozen=True)
class PdfBuildResult:
    file_path: str
    sha256_hex: str
    hmac_hex: str
    key_id: str


def _reports_dir() -> Path:
    p = PROJECT_ROOT / "reports"
    p.mkdir(parents=True, exist_ok=True)
    return p


def build_attempt_report_pdf(*, payload: dict[str, Any], filename_hint: str) -> PdfBuildResult:
    """
    Creates a tamper-evident PDF.
    - sha256: hash of pdf bytes
    - hmac: HMAC-SHA256 over (sha256 + canonical payload json)
    """
    cfg = load_config()
    styles = getSampleStyleSheet()

    safe = "".join(ch for ch in filename_hint if ch.isalnum() or ch in ("-", "_")).strip("_-") or "report"
    out_path = _reports_dir() / f"{safe}.pdf"

    doc = SimpleDocTemplate(str(out_path), pagesize=A4, title="Proctoring Report")
    story: list[Any] = []

    story.append(Paragraph("<b>OFFICIAL AI Proctoring Report</b>", styles["Title"]))
    story.append(Paragraph("Agentic AI-Based Adaptive Proctoring System", styles["Normal"]))
    story.append(Spacer(1, 12))

    meta = payload.get("meta", {})
    story.append(Paragraph("<b>Student</b>", styles["Heading2"]))
    story.append(Paragraph(f"Name: <b>{meta.get('student_name','')}</b>", styles["Normal"]))
    story.append(Paragraph(f"PRN: <b>{meta.get('prn_number','')}</b>", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Exam</b>", styles["Heading2"]))
    story.append(Paragraph(f"Exam: <b>{meta.get('exam_title','')}</b>", styles["Normal"]))
    story.append(Paragraph(f"Subject: <b>{meta.get('subject','')}</b>", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Outcome</b>", styles["Heading2"]))
    story.append(Paragraph(f"Score: <b>{payload.get('score',0)}</b> / {payload.get('max_score',0)}", styles["Normal"]))
    story.append(Paragraph(f"Final Cheating Score: <b>{payload.get('cheating_score',0):.1f}</b> / 100", styles["Normal"]))
    story.append(Paragraph(f"Integrity Status: <b>{payload.get('integrity_status','')}</b>", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Explainable AI Justification</b>", styles["Heading2"]))
    story.append(Paragraph(payload.get("xai_summary", ""), styles["Normal"]))
    story.append(Spacer(1, 12))

    events = payload.get("events", [])
    story.append(Paragraph("<b>Malicious / Suspicious Activity Timeline</b>", styles["Heading2"]))
    if not events:
        story.append(Paragraph("No suspicious activities recorded.", styles["Normal"]))
    else:
        data = [["Timestamp (UTC)", "Type", "Severity", "Action", "Explanation"]]
        for e in events:
            data.append(
                [
                    e.get("occurred_at", ""),
                    e.get("event_type", ""),
                    str(e.get("severity", "")),
                    e.get("action_taken", ""),
                    e.get("explanation", "")[:160],
                ]
            )
        tbl = Table(data, colWidths=[100, 100, 55, 75, 200])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111A2E")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
                ]
            )
        )
        story.append(tbl)

    story.append(Spacer(1, 14))
    generated_at = dt.datetime.now(dt.timezone.utc).isoformat()
    story.append(Paragraph("<b>AI System Digital Signature</b>", styles["Heading2"]))
    story.append(Paragraph(f"Generated at (UTC): {generated_at}", styles["Normal"]))

    # Build the PDF first
    doc.build(story)

    pdf_bytes = out_path.read_bytes()
    pdf_sha = sha256_hex(pdf_bytes)

    canonical_payload = json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
    sig_material = (pdf_sha + ".").encode("utf-8") + canonical_payload
    sig = hmac_sha256_hex(cfg.hmac_key, sig_material)

    # Append signature note by writing a small JSON sidecar (audit-ready, not user-facing).
    # PDF itself is still tamper-evident via stored sha256+hmac in DB.
    sidecar = out_path.with_suffix(".sig.json")
    sidecar.write_text(
        json.dumps(
            {"sha256_hex": pdf_sha, "hmac_hex": sig, "key_id": cfg.key_id, "generated_at_utc": generated_at},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return PdfBuildResult(file_path=str(out_path), sha256_hex=pdf_sha, hmac_hex=sig, key_id=cfg.key_id)

