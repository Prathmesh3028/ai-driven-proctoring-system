from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv
import base64

from .paths import PROJECT_ROOT


@dataclass(frozen=True)
class AppConfig:
    hmac_key: bytes
    fernet_key: bytes
    key_id: str


def _ensure_env_key(name: str, generator) -> str:
    v = os.getenv(name)
    if v:
        return v

    # Demo-friendly: if missing, write to .env (gitignored) so keys persist.
    new_v = generator()
    env_path = PROJECT_ROOT / ".env"
    existing = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    with env_path.open("a", encoding="utf-8") as f:
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(f"{name}={new_v}\n")
    os.environ[name] = new_v
    return new_v


def load_config() -> AppConfig:
    load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)

    # 32+ bytes recommended for HMAC; stored as urlsafe base64 for convenience.
    # We keep it as raw bytes in config.
    hmac_b64 = _ensure_env_key("PROCTOR_HMAC_KEY_B64", lambda: Fernet.generate_key().decode("utf-8"))
    fernet_b64 = _ensure_env_key("PROCTOR_FERNET_KEY_B64", lambda: Fernet.generate_key().decode("utf-8"))
    key_id = os.getenv("PROCTOR_KEY_ID", "local-dev")

    # HMAC key is stored as urlsafe-base64 in env; decode to raw bytes.
    hmac_key_raw = base64.urlsafe_b64decode(hmac_b64.encode("utf-8"))

    # Fernet expects the base64 key bytes (not decoded to raw).
    fernet_key_b = fernet_b64.encode("utf-8")

    return AppConfig(hmac_key=hmac_key_raw, fernet_key=fernet_key_b, key_id=key_id)

