"""Engine / session factory and Alembic migration helpers."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import settings

ROOT_DIR = Path(__file__).resolve().parents[3]
ALEMBIC_INI = ROOT_DIR / "alembic.ini"


def make_engine(url: Optional[str] = None) -> Engine:
    url = url or settings.DATABASE_URL
    kwargs = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {}
    eng = create_engine(url, future=True, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _fk_on(dbapi_conn, _):  # enforce foreign keys on SQLite
            dbapi_conn.execute("PRAGMA foreign_keys=ON")
    return eng


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


@contextmanager
def session_scope(factory: sessionmaker = SessionLocal) -> Iterator[Session]:
    s = factory()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def alembic_config(url: Optional[str] = None):
    from alembic.config import Config
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(ROOT_DIR / "backend" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url or settings.DATABASE_URL)
    return cfg


def upgrade_to_head(url: Optional[str] = None) -> None:
    from alembic import command
    command.upgrade(alembic_config(url), "head")


def current_revision(eng: Optional[Engine] = None) -> Optional[str]:
    from alembic.runtime.migration import MigrationContext
    with (eng or engine).connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def head_revision() -> Optional[str]:
    from alembic.script import ScriptDirectory
    return ScriptDirectory.from_config(alembic_config()).get_current_head()
