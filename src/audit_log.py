from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from .security import encrypt_json
from .paths import PROJECT_ROOT


def _log_path() -> Path:
    p = PROJECT_ROOT / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p / "audit.log"


def append_encrypted_event(event: dict[str, Any]) -> None:
    """
    Append an encrypted JSON line to logs/audit.log.
    This is a demo-friendly, local audit trail (no raw media).
    """
    enriched = {
        "ts_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        **event,
    }
    token = encrypt_json(enriched)
    _log_path().open("a", encoding="utf-8").write(token + "\n")

