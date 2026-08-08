"""Create-item route — R1 r1-http-create-item-db pressure."""

from __future__ import annotations

from fastapi import APIRouter
from sqlmodel import Session

from app.api import deps

router = APIRouter()


class Item:
    @classmethod
    def model_validate(cls, data: dict) -> "Item":
        return cls()


@router.post("/items/")
def create_item(session: deps.SessionDep, current_user: deps.CurrentUser) -> dict:
    item = Item.model_validate({"title": "x", "owner_id": current_user["id"]})
    session.add(item)
    session.commit()
    session.refresh(item)
    return {"id": 1}
