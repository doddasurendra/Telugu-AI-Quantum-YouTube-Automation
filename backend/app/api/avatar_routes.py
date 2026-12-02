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
    # Every field must be supplied by the human reviewer; nothing defaults to PASS.
    required = ("decision", "lips_match", "framing_accurate", "energetic_appearance")
    missing = [k for k in required if k not in payload]
    if missing:
        raise HTTPException(status_code=422, detail=f"Human review fields required: {missing}")
    decision = payload["decision"]
    if decision not in ("PASS", "FAIL"):
        raise HTTPException(status_code=422, detail="decision must be PASS or FAIL")
    if not bool(payload["lips_match"]):
        decision = "FAIL"
    lip_sync = "human: lips match" if payload["lips_match"] else "human: lips do NOT match"
    framing_ok = bool(payload["framing_accurate"])
    energy_ok = bool(payload["energetic_appearance"])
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
