from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.security import require_admin
from app.services.settings_store import SettingsRefused, get_studio_settings, update_studio_settings

router = APIRouter(prefix="/api")


@router.get("/settings")
def read_settings(session: Session = Depends(get_session)) -> dict:
    return get_studio_settings(session).model_dump()


@router.put("/settings")
def write_settings(
    patch: dict[str, Any] = Body(...), actor: str = Depends(require_admin), session: Session = Depends(get_session)
) -> dict:
    try:
        new = update_studio_settings(session, patch, actor)
    except ValidationError as exc:
        raise HTTPException(422, [{"field": ".".join(map(str, er["loc"])), "error": er["msg"]} for er in exc.errors()]) from exc
    except SettingsRefused as exc:
        raise HTTPException(409, str(exc)) from exc
    session.commit()
    return new.model_dump()


class KillSwitch(BaseModel):
    on: bool


@router.post("/kill-switch")
def kill_switch(body: KillSwitch, actor: str = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    new = update_studio_settings(session, {"kill_switch": body.on}, actor)
    session.commit()
    return {"kill_switch": new.kill_switch}
