"""Main FastAPI Application Entry Point

Mounts all API routers including email action approvals, enables CORS,
and initializes database storage on startup.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.database import repo
from backend.app.api.topic_routes import router as topic_router
from backend.app.api.script_routes import router as script_router
from backend.app.api.avatar_routes import router as avatar_router
from backend.app.api.video_routes import router as video_router
from backend.app.api.publishing_routes import router as publishing_router
from backend.app.api.settings_routes import router as settings_router
from backend.app.api.email_action_routes import router as email_action_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Telugu AI & Quantum YouTube Automation Platform - Production API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Routers
app.include_router(topic_router, prefix="/api")
app.include_router(script_router, prefix="/api")
app.include_router(avatar_router, prefix="/api")
app.include_router(video_router, prefix="/api")
app.include_router(publishing_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(email_action_router, prefix="/api")


@app.on_event("startup")
async def on_startup():
    await repo.init_db()


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "youtube_channel": settings.YOUTUBE_CHANNEL_HANDLE,
        "notification_email": settings.NOTIFICATION_EMAIL,
        "drive_folder": settings.GOOGLE_DRIVE_FOLDER_NAME
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
