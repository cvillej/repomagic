"""Security helpers."""

from __future__ import annotations


def create_access_token(*, subject: str, expires_minutes: int = 30) -> str:
    return f"token:{subject}:{expires_minutes}"
