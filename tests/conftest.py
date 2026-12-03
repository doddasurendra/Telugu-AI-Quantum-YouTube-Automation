from __future__ import annotations

import itertools

import pytest
from fastapi.testclient import TestClient

from app.db.migrate import upgrade_to_head
from app.db.session import make_engine, make_session_factory
from app.main import create_app
from app.pipeline.state_machine import StateMachine
from tests.helpers import ADMIN, Flow, make_env

_counter = itertools.count()


@pytest.fixture
def env(tmp_path):
    return make_env(tmp_path)


@pytest.fixture
def session(env):
    upgrade_to_head(env.database_url)
    engine = make_engine(env.database_url)
    s = make_session_factory(engine)()
    yield s
    s.close()
    engine.dispose()


@pytest.fixture
def sm(session, env):
    return StateMachine(session, env)


@pytest.fixture
def new_flow(sm, tmp_path):
    def _make(is_sample: bool = False) -> Flow:
        p = sm.create_project(f"test:{next(_counter)}", "Test project", "test", is_sample=is_sample)
        return Flow(sm, p, tmp_path / "media")

    return _make


@pytest.fixture
def flow(new_flow):
    return new_flow()


@pytest.fixture
def app(env):
    return create_app(env)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def admin():
    return {"X-Admin-Token": ADMIN}
