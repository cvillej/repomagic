"""FastAPI R1 pin slice — minimal login/create paths."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

router = APIRouter()


def get_db() -> Session:
    raise NotImplementedError


SessionDep = Annotated[Session, Depends(get_db)]


def get_current_user(session: SessionDep) -> dict:
    return {"id": 1}


CurrentUser = Annotated[dict, Depends(get_current_user)]
