"""CRUD helpers — create_item exists but is unused on the items route (R1 trap)."""

from __future__ import annotations

from sqlmodel import Session, select


def authenticate(*, session: Session, email: str, password: str) -> dict | None:
    session.exec(select(dict))
    return {"email": email}


def get_user_by_email(*, session: Session, email: str) -> dict | None:
    session.exec(select(dict))
    return None


def create_item(*, session: Session, item_in: dict) -> dict:
    session.add(item_in)
    session.commit()
    return item_in
