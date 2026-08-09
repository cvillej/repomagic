"""Login route — R1 r1-http-login-db pressure."""

from __future__ import annotations

from fastapi import APIRouter

from app import crud
from app.api import deps
from app.core import security
from app.core.config import settings

router = APIRouter()


@router.post("/login/access-token")
def login_access_token(session: deps.SessionDep) -> dict:
    user = crud.authenticate(session=session, email="a@b.com", password="secret")
    if user is None:
        return {"ok": False}
    token = security.create_access_token(
        subject=user["email"],
        expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )
    return {"access_token": token}
