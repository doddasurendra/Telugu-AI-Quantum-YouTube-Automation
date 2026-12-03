from __future__ import annotations

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from pydantic import BaseModel

from app.agents.base import Agent, AgentBlocked, AgentFailed, AgentResult, run_agent
from app.db.models import AgentRun, CostEntry
from app.db.session import Base
from app.services.settings_store import update_studio_settings


class EchoIn(BaseModel):
    text: str


class EchoOut(BaseModel):
    text: str


class EchoAgent(Agent[EchoIn, EchoOut]):
    name = "echo"
    input_model = EchoIn
    output_model = EchoOut
    estimated_cost_usd = 0.10

    def __init__(self, fail: bool = False, bad_output: bool = False, cost: float = 0.05):
        self.fail, self.bad_output, self.cost = fail, bad_output, cost

    def run(self, session, project_id, data):
        if self.fail:
            raise RuntimeError("provider returned 500")
        if self.bad_output:
            return AgentResult(output={"text": "untyped"}, cost_usd=0)  # type: ignore[arg-type]
        return AgentResult(EchoOut(text=data.text), cost_usd=self.cost)


def test_successful_run_is_recorded_with_cost(session, flow):
    run_agent(session, EchoAgent(), flow.p.id, EchoIn(text="hi"))
    run = session.query(AgentRun).one()
    assert run.status == "SUCCEEDED" and run.ended_at and run.cost_usd == 0.05 and '"hi"' in run.output_json
    assert session.query(CostEntry).one().amount_usd == 0.05


def test_failed_run_is_recorded(session, flow):
    with pytest.raises(AgentFailed):
        run_agent(session, EchoAgent(fail=True), flow.p.id, EchoIn(text="x"))
    run = session.query(AgentRun).one()
    assert run.status == "FAILED" and "provider returned 500" in run.error


def test_untyped_output_is_a_failure(session, flow):
    with pytest.raises(AgentFailed, match="not a EchoOut"):
        run_agent(session, EchoAgent(bad_output=True), flow.p.id, EchoIn(text="x"))


def test_wrong_input_type_refused(session, flow):
    with pytest.raises(TypeError):
        run_agent(session, EchoAgent(), flow.p.id, EchoOut(text="x"))


def test_kill_switch_blocks_agents(session, flow):
    update_studio_settings(session, {"kill_switch": True}, "owner")
    with pytest.raises(AgentBlocked, match="Kill switch"):
        run_agent(session, EchoAgent(), flow.p.id, EchoIn(text="x"))
    assert session.query(AgentRun).one().status == "BLOCKED"


def test_budget_blocks_agent_before_it_starts(session, flow):
    update_studio_settings(session, {"max_cost_per_video_usd": 1}, "owner")
    session.add(CostEntry(project_id=flow.p.id, amount_usd=0.95, description="earlier"))
    session.flush()
    with pytest.raises(AgentBlocked, match="Per-video budget"):
        run_agent(session, EchoAgent(), flow.p.id, EchoIn(text="x"))  # 0.95 + 0.10 estimate > 1


def test_migrations_match_models(session):
    """The Alembic migration creates exactly the schema the models describe."""
    with session.get_bind().connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
