from __future__ import annotations

import json
import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import AuditLog
from app.logging_setup import redact_obj

log = logging.getLogger("studio.audit")


def audit(session: Session, actor: str, event: str, project_id: Optional[int] = None, **detail: Any) -> None:
    safe = redact_obj(detail)
    session.add(AuditLog(project_id=project_id, actor=actor, event=event, detail_json=json.dumps(safe, default=str)))
    log.info(event, extra={"ctx": {"actor": actor, "project_id": project_id, **safe}})
