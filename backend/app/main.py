"""FastAPI application entry point.

* Structured JSON logging with secret redaction.
* Alembic migrations applied on startup (relational schema in backend/app/db).
* CORS restricted to configured origins; every state-changing /api request
  must carry `X-Studio-Token` (forces a CORS preflight, blocking cross-site
  requests from other web pages to localhost).
* /health reports real integration status. Nothing is reported as connected
  unless credentials exist, and nothing as verified unless checked.
"""

import hmac
import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.core.config import settings
from backend.app.core.database import repo
from backend.app.core.health import database_status, integration_status
from backend.app.core.logging_config import configure_logging
from backend.app.api.topic_routes import router as topic_router
from backend.app.api.script_routes import router as script_router
from backend.app.api.avatar_routes import router as avatar_router
from backend.app.api.video_routes import router as video_router
from backend.app.api.publishing_routes import router as publishing_router
from backend.app.api.settings_routes import router as settings_router
from backend.app.api.email_action_routes import router as email_action_router
from backend.app.api.whatsapp_routes import api_router as whatsapp_api_router
from backend.app.api.whatsapp_routes import webhook_router as whatsapp_webhook_router

configure_logging()
logger = logging.getLogger("studio")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DASHBOARD_PATH = os.path.join(BASE_DIR, "frontend", "dashboard.html")
STORAGE_PATH = os.path.join(BASE_DIR, "storage")
os.makedirs(STORAGE_PATH, exist_ok=True)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION,
              description="Telugu AI & Quantum YouTube Automation Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Studio-Token"],
)


@app.middleware("http")
async def require_admin_for_mutations(request: Request, call_next):
    if request.method not in SAFE_METHODS and request.url.path.startswith("/api/"):
        configured = settings.STUDIO_ADMIN_TOKEN.get_secret_value()
        if not configured:
            return JSONResponse(status_code=503, content={
                "detail": "STUDIO_ADMIN_TOKEN is not configured; state-changing actions are disabled. See .env.example."})
        supplied = request.headers.get("x-studio-token", "")
        if not hmac.compare_digest(supplied, configured):
            return JSONResponse(status_code=401, content={"detail": "Missing or invalid X-Studio-Token header."})
    return await call_next(request)


# NOTE: /storage serves local renders for preview on localhost only. It must
# not be exposed publicly (contains unpublished videos).
app.mount("/storage", StaticFiles(directory=STORAGE_PATH), name="storage")

for r in (topic_router, script_router, avatar_router, video_router,
          publishing_router, settings_router, email_action_router, whatsapp_api_router):
    app.include_router(r, prefix="/api")
# Authenticated by Meta's HMAC signature, not the admin token (see whatsapp_routes.py).
app.include_router(whatsapp_webhook_router)


@app.on_event("startup")
async def on_startup():
    from backend.app.db.session import upgrade_to_head
    upgrade_to_head()
    await repo.init_db()  # legacy key-value store used by pre-M1 routes
    logger.info("startup complete", extra={"ctx": {"db": database_status()}})


@app.get("/", response_class=HTMLResponse)
async def serve_root():
    if os.path.exists(DASHBOARD_PATH):
        return FileResponse(DASHBOARD_PATH)
    return "<h1>Dashboard file not found</h1>"


@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    return await serve_root()


@app.get("/health/live")
async def liveness():
    return {"status": "alive"}


@app.get("/health")
async def health_check():
    db = database_status()
    return JSONResponse(content={
        "status": "ok" if db["status"] == "OK" else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database": db,
        "production_mode_default": settings.PRODUCTION_MODE.value,
        "integrations": integration_status(),
        "legacy_pipeline_notice": (
            "Pre-M1 services (brain/research/script/factory) produce SAMPLE data only, "
            "labelled is_mock=true. See docs/AUDIT.md."
        ),
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8500, reload=True)
