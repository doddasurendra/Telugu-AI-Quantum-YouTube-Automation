"""Kill switch and budget stop checks, shared by the state machine and the agent runner."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import CostEntry
from app.db.session import utcnow
from app.settings import StudioSettings


@dataclass
class StopCheck:
    stopped: bool
    reasons: list[str]


def _local_period_starts_utc(tz_name: str, now_utc: datetime) -> tuple[datetime, datetime]:
    tz = ZoneInfo(tz_name)
    local = now_utc.replace(tzinfo=timezone.utc).astimezone(tz)
    day_start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = day_start.replace(day=1)
    to_utc = lambda d: d.astimezone(timezone.utc).replace(tzinfo=None)  # noqa: E731
    return to_utc(day_start), to_utc(month_start)


def spent(session: Session, *, project_id: Optional[int] = None, since: Optional[datetime] = None) -> float:
    stmt = select(func.coalesce(func.sum(CostEntry.amount_usd), 0.0))
    if project_id is not None:
        stmt = stmt.where(CostEntry.project_id == project_id)
    if since is not None:
        stmt = stmt.where(CostEntry.created_at >= since)
    return float(session.execute(stmt).scalar_one())


def check_stop(
    session: Session,
    settings: StudioSettings,
    project_id: Optional[int] = None,
    extra_cost_usd: float = 0.0,
    now_utc: Optional[datetime] = None,
) -> StopCheck:
    """Is all work stopped? ``extra_cost_usd`` is the estimated cost of the work about to start."""
    now_utc = now_utc or utcnow()
    reasons: list[str] = []
    if settings.kill_switch:
        reasons.append("Kill switch is ON: all agents are stopped.")
    day_start, month_start = _local_period_starts_utc(settings.timezone, now_utc)
    day = spent(session, since=day_start)
    month = spent(session, since=month_start)
    if day >= settings.daily_budget_usd or day + extra_cost_usd > settings.daily_budget_usd:
        reasons.append(f"Daily budget reached: spent ${day:.2f} of ${settings.daily_budget_usd:.2f}.")
    if month >= settings.monthly_budget_usd or month + extra_cost_usd > settings.monthly_budget_usd:
        reasons.append(f"Monthly budget reached: spent ${month:.2f} of ${settings.monthly_budget_usd:.2f}.")
    if project_id is not None:
        proj = spent(session, project_id=project_id)
        if proj >= settings.max_cost_per_video_usd or proj + extra_cost_usd > settings.max_cost_per_video_usd:
            reasons.append(
                f"Per-video budget reached: this project spent ${proj:.2f} of ${settings.max_cost_per_video_usd:.2f}."
            )
    return StopCheck(stopped=bool(reasons), reasons=reasons)
