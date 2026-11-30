"""Topic Discovery & Human Gate 1 API Routes"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from backend.app.services.orchestrator import orchestrator
from backend.app.core.database import repo
from backend.app.models.schemas import TopicCandidate

router = APIRouter(prefix="/topics", tags=["Topics"])


@router.get("/candidates")
async def list_candidates() -> List[Dict[str, Any]]:
    """Lists current candidate topics."""
    topics = await repo.list_all("topics")
    return topics


@router.post("/scout")
async def run_morning_scout():
    """Triggers Stage 0 morning trend scout."""
    result = await orchestrator.run_stage_0_scout()
    return result


@router.post("/select/{topic_id}")
async def select_topic(topic_id: str, actor: str = "creator"):
    """Human Gate 1: Select a topic from the 3 shortlist candidates."""
    try:
        res = await orchestrator.gate_1_select_topic(topic_id, actor=actor)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/auto-select-check")
async def auto_select_check():
    """Checks and performs auto-selection if enabled and past deadline."""
    top = await orchestrator.brain.auto_select_top_candidate()
    if top:
        return {"status": "AUTO_SELECTED", "topic": top.model_dump()}
    return {"status": "NO_AUTO_SELECT"}
