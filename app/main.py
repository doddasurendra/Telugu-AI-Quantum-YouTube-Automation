from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.api import routes_actions, routes_health, routes_projects, routes_settings
from app.db.migrate import upgrade_to_head
from app.db.session import make_engine, make_session_factory
from app.logging_setup import configure_logging
from app.settings import EnvSettings, get_env_settings


def create_app(env: Optional[EnvSettings] = None, run_migrations: bool = True) -> FastAPI:
    env = env or get_env_settings()
    configure_logging(env.secret_values(), env.log_level, env.log_json)
    if run_migrations:
        upgrade_to_head(env.database_url)
    engine = make_engine(env.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        engine.dispose()

    app = FastAPI(title="YouTube Automation Studio", version=__version__, lifespan=lifespan, docs_url="/docs", redoc_url=None)
    app.state.env = env
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    # Reject requests whose Host header is not localhost (DNS-rebinding protection).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=env.allowed_hosts)
    # No CORS middleware: the dashboard is served from this same origin, so
    # cross-origin browser requests are refused by default.

    app.include_router(routes_health.router)
    app.include_router(routes_settings.router)
    app.include_router(routes_projects.router)
    app.include_router(routes_actions.router)
    return app
