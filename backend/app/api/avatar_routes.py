"""Face & Voice Calibration API Routes"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo

router = APIRouter(prefix="/avatar", tags=["Face & Voice"])


@router.get("/profile")
async def get_presenter_profile():
    profile = await orchestrator.face_voice.get_or_create_profile()
    return profile


@router.post("/calibrate")
async def calibrate_sample(payload: Dict[str, Any]):
    """Slide 7: Calibration 1-time PASS/FAIL check."""
    decision = payload.get("decision", "PASS")
    lip_sync = payload.get("lip_sync_rating", 96.5)
    framing_ok = payload.get("framing_accurate", True)
    energy_ok = payload.get("energetic_appearance", True)
    notes = payload.get("notes", "")

    try:
        res = await orchestrator.gate_calibration_review(
            decision=decision,
            lip_sync_rating=lip_sync,
            framing_ok=framing_ok,
            energy_ok=energy_ok,
            notes=notes
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
