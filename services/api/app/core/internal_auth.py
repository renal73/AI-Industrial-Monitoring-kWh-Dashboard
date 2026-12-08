"""HMAC authentication shared with the AHU monitoring project.

The kWh dashboard's ``x-ioa-role`` header is a UI affordance only. Internal
server-to-server calls use a timestamped HMAC over method, path, timestamp and
the SHA-256 digest of the raw body. The secret is ``IOA_INTERNAL_TOKEN``.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Mapping

from .config import settings

MAX_SKEW_SECONDS = 300
HEADER = "x-ioa-internal-token"


def _secret() -> bytes:
    value = os.getenv("IOA_INTERNAL_TOKEN", "").strip()
    if not value:
        value = settings.ioa_internal_token.strip()
    return value.encode("utf-8")


def configured() -> bool:
    return bool(_secret())


def _canonical(method: str, path: str, timestamp: str, body: bytes) -> str:
    return f"{method.upper()}\n{path}\n{timestamp}\n{hashlib.sha256(body or b'').hexdigest()}"


def sign(method: str, path: str, body: bytes = b"", timestamp: int | None = None) -> dict[str, str] | None:
    secret = _secret()
    if not secret:
        return None
    stamp = str(int(timestamp if timestamp is not None else time.time()))
    signature = hmac.new(
        secret, _canonical(method, path, stamp, body).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {HEADER: f"v1:{stamp}:{signature}"}


def verify(headers: Mapping[str, str], method: str, path: str, body: bytes = b"") -> bool:
    secret = _secret()
    parts = headers.get(HEADER, "").split(":")
    if not secret or len(parts) != 3 or parts[0] != "v1":
        return False
    try:
        stamp = int(parts[1])
    except ValueError:
        return False
    if abs(int(time.time()) - stamp) > MAX_SKEW_SECONDS:
        return False
    expected = hmac.new(
        secret, _canonical(method, path, parts[1], body).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(parts[2], expected)
