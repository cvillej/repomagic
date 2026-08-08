"""Security helpers."""

from __future__ import annotations


def create_access_token(*, subject: str) -> str:
    return f"token:{subject}"
