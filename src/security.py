from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any

import bcrypt
from cryptography.fernet import Fernet

from .config import AppConfig, load_config


@dataclass(frozen=True)
class CryptoContext:
    cfg: AppConfig
    fernet: Fernet


def get_crypto() -> CryptoContext:
    cfg = load_config()
    return CryptoContext(cfg=cfg, fernet=Fernet(cfg.fernet_key))


def hash_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hmac_sha256_hex(key: bytes, data: bytes) -> str:
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def encrypt_json(payload: dict[str, Any]) -> str:
    crypto = get_crypto()
    b = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    token = crypto.fernet.encrypt(b)
    return token.decode("utf-8")


def decrypt_json(token: str) -> dict[str, Any]:
    crypto = get_crypto()
    b = crypto.fernet.decrypt(token.encode("utf-8"))
    return json.loads(b.decode("utf-8"))

