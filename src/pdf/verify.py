from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config import load_config
from ..security import hmac_sha256_hex, sha256_hex


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    message: str
    sha256_hex: str | None = None
    hmac_hex: str | None = None


def verify_pdf_tamper_evident(*, pdf_path: str, payload: dict[str, Any], expected_sha256: str, expected_hmac: str) -> VerifyResult:
    cfg = load_config()
    p = Path(pdf_path)
    if not p.exists():
        return VerifyResult(False, "PDF file does not exist.")

    pdf_bytes = p.read_bytes()
    actual_sha = sha256_hex(pdf_bytes)
    if actual_sha != expected_sha256:
        return VerifyResult(False, "SHA256 mismatch: PDF bytes changed (tampering or corruption).", sha256_hex=actual_sha)

    canonical_payload = json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
    sig_material = (actual_sha + ".").encode("utf-8") + canonical_payload
    actual_hmac = hmac_sha256_hex(cfg.hmac_key, sig_material)

    if actual_hmac != expected_hmac:
        return VerifyResult(False, "HMAC mismatch: signature invalid for this report payload.", sha256_hex=actual_sha, hmac_hex=actual_hmac)

    return VerifyResult(True, "Verified: PDF and signature match stored audit record.", sha256_hex=actual_sha, hmac_hex=actual_hmac)

