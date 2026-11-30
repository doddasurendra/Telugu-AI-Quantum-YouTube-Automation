"""Video Factory & Human Gate 3 Final Approval API Routes"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo

router = APIRouter(prefix="/video", tags=["Video Factory"])


@router.get("/renders")
async def list_renders():
    renders = await repo.list_all("renders")
    return renders


@router.get("/qc-reports")
async def list_qc_reports():
    reports = await repo.list_all("qc_reports")
    return reports


@router.post("/final-approval")
async def final_approval(payload: Dict[str, Any]):
    """Human Gate 3: Final video preview, hash approval."""
    decision = payload.get("decision", "APPROVED")
    actor = payload.get("actor", "creator")

    try:
        res = await orchestrator.gate_3_final_approval(decision=decision, actor=actor)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
