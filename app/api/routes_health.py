from __future__ import annotations

import html

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.health import build_health
from app.services.settings_store import get_studio_settings

router = APIRouter()

COLORS = {"OK": "#1b7f3b", "CONFIGURED_NOT_VERIFIED": "#9a6700", "NOT_CONNECTED": "#b42318", "MISSING": "#b42318", "ERROR": "#b42318"}


@router.get("/api/health")
def health_json(request: Request, session: Session = Depends(get_session)) -> dict:
    return build_health(request.app.state.env, get_studio_settings(session), request.app.state.engine)


@router.get("/health", response_class=HTMLResponse)
def health_page(request: Request, session: Session = Depends(get_session)) -> str:
    data = build_health(request.app.state.env, get_studio_settings(session), request.app.state.engine)
    e = html.escape

    def rows(section: dict) -> str:
        out = []
        for name, svc in section.items():
            color = COLORS.get(svc["status"], "#444")
            extra = ""
            if svc.get("setup"):
                extra += f"<div class=setup>Setup: {e(svc['setup'])}</div>"
            if svc.get("live_check_added_in"):
                extra += f"<div class=setup>Live check / agent arrives in {e(svc['live_check_added_in'])}</div>"
            out.append(
                f"<tr><td>{e(name)}</td><td><b style='color:{color}'>{e(svc['status'])}</b></td>"
                f"<td>{e(svc['detail'])}{extra}</td></tr>"
            )
        return "".join(out)

    controls = "".join(f"<tr><td>{e(k)}</td><td colspan=2>{e(str(v))}</td></tr>" for k, v in data["controls"].items())
    return f"""<!DOCTYPE html><html><head><meta charset=utf-8><title>Studio health</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;max-width:1000px}}table{{border-collapse:collapse;width:100%;margin-bottom:2rem}}
td,th{{border-bottom:1px solid #ddd;padding:.5rem;text-align:left;vertical-align:top}}.setup{{color:#555;font-size:.85rem;margin-top:.25rem}}</style>
</head><body><h1>Studio health</h1>
<p>Checked when this page loaded. <b>OK</b> = tested live just now. <b>CONFIGURED_NOT_VERIFIED</b> = credentials present but not tested yet.
<b>NOT_CONNECTED</b> = credentials missing. Nothing here is shown as connected unless it was really checked.</p>
<h2>Services</h2><table><tr><th>Service</th><th>Status</th><th>Detail</th></tr>{rows(data['services'])}</table>
<h2>Security</h2><table><tr><th>Item</th><th>Status</th><th>Detail</th></tr>{rows(data['security'])}</table>
<h2>Controls</h2><table>{controls}</table>
<p>JSON version: <a href="/api/health">/api/health</a></p></body></html>"""
