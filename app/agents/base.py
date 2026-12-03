"""The contract every agent follows, and the runner that records every run.

An agent:
  * has a typed input model and a typed output model (Pydantic),
  * does only its own job and never calls another agent or changes project state
    (only the Orchestrator moves projects, through the StateMachine),
  * reports its real cost.

``run_agent`` refuses to start when the kill switch is on or a budget would be
exceeded, and writes one ``agent_runs`` row per attempt (start, end, cost,
result, error) plus a ``cost_ledger`` row for any cost.

The 17 concrete agents are added milestone by milestone (M2-M7); M1 ships only
this contract so no empty placeholder agent can pretend to work.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Generic, Optional, TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import AgentRun, CostEntry
from app.db.session import utcnow
from app.logging_setup import redact_obj
from app.services.budget import check_stop
from app.services.settings_store import get_studio_settings

In = TypeVar("In", bound=BaseModel)
Out = TypeVar("Out", bound=BaseModel)


@dataclass
class AgentResult(Generic[Out]):
    output: Out
    cost_usd: float = 0.0


class Agent(ABC, Generic[In, Out]):
    name: ClassVar[str]
    input_model: ClassVar[type[BaseModel]]
    output_model: ClassVar[type[BaseModel]]
    estimated_cost_usd: ClassVar[float] = 0.0

    @abstractmethod
    def run(self, session: Session, project_id: Optional[int], data: In) -> AgentResult[Out]: ...


class AgentBlocked(Exception):
    """The run was not started (kill switch / budget)."""


class AgentFailed(Exception):
    def __init__(self, run_id: int, error: str):
        self.run_id = run_id
        super().__init__(error)


def run_agent(session: Session, agent: Agent, project_id: Optional[int], data: BaseModel, attempt: int = 1):
    if not isinstance(data, agent.input_model):
        raise TypeError(f"{agent.name} expects {agent.input_model.__name__}, got {type(data).__name__}")
    run = AgentRun(
        project_id=project_id,
        agent_name=agent.name,
        status="RUNNING",
        attempt=attempt,
        input_json=json.dumps(redact_obj(data.model_dump(mode="json")), ensure_ascii=False),
    )
    session.add(run)
    session.flush()

    stop = check_stop(session, get_studio_settings(session), project_id=project_id, extra_cost_usd=agent.estimated_cost_usd)
    if stop.stopped:
        run.status = "BLOCKED"
        run.ended_at = utcnow()
        run.error = " ".join(stop.reasons)
        session.flush()
        raise AgentBlocked(run.error)

    try:
        result = agent.run(session, project_id, data)
        if not isinstance(result, AgentResult) or not isinstance(result.output, agent.output_model):
            raise TypeError(f"{agent.name} returned something that is not a {agent.output_model.__name__}")
        if result.cost_usd < 0:
            raise ValueError("cost cannot be negative")
    except Exception as exc:  # noqa: BLE001 - recorded, then re-raised as AgentFailed
        run.status = "FAILED"
        run.ended_at = utcnow()
        run.error = f"{type(exc).__name__}: {exc}"
        session.flush()
        raise AgentFailed(run.id, run.error) from exc

    run.status = "SUCCEEDED"
    run.ended_at = utcnow()
    run.cost_usd = result.cost_usd
    run.output_json = json.dumps(redact_obj(result.output.model_dump(mode="json")), ensure_ascii=False)
    if result.cost_usd:
        session.add(CostEntry(project_id=project_id, agent_run_id=run.id, amount_usd=result.cost_usd, description=f"{agent.name} run {run.id}"))
    session.flush()
    return result
