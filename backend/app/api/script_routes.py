"""Script Studio & Human Gate 2 API Routes"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo
from backend.app.models.schemas import ScriptVersion

router = APIRouter(prefix="/scripts", tags=["Scripts"])


@router.get("/active")
async def get_active_script():
    """Returns currently loaded production script."""
    scripts = await repo.list_all("scripts")
    if not scripts:
        return {"status": "NO_SCRIPT"}
    return scripts[-1]


@router.post("/approve/{script_id}")
async def approve_script(script_id: str, actor: str = "creator"):
    """Human Gate 2: Approve and lock the script."""
    try:
        res = await orchestrator.gate_2_approve_script(script_id, actor=actor)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/edit-line")
async def edit_script_line(payload: Dict[str, Any]):
    """Human script review: mark 2-3 specific line changes."""
    script_id = payload.get("script_id")
    scene_id = payload.get("scene_id")
    new_telugu = payload.get("spoken_telugu")
    new_english = payload.get("screen_text_english")

    data = await repo.get("scripts", script_id)
    if not data:
        raise HTTPException(status_code=404, detail="Script not found")

    script = ScriptVersion(**data)
    for s in script.scenes:
        if s.scene_id == scene_id:
            if new_telugu:
                s.spoken_telugu = new_telugu
            if new_english:
                s.screen_text_english = new_english

    # Increment revision
    script.version_number += 1
    await repo.put("scripts", script.id, script.model_dump())
    return script
