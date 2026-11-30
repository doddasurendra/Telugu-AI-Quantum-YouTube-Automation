"""Main FastAPI Application Entry Point

Serves the visual Studio Dashboard at root URL (/ and /dashboard),
mounts all API routers, enables CORS, and initializes database storage.
"""

import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from backend.app.core.config import settings
from backend.app.core.database import repo
from backend.app.api.topic_routes import router as topic_router
from backend.app.api.script_routes import router as script_router
from backend.app.api.avatar_routes import router as avatar_router
from backend.app.api.video_routes import router as video_router
from backend.app.api.publishing_routes import router as publishing_router
from backend.app.api.settings_routes import router as settings_router
from backend.app.api.email_action_routes import router as email_action_router

# Path to Dashboard HTML
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DASHBOARD_PATH = os.path.join(BASE_DIR, "frontend", "dashboard.html")
STORAGE_PATH = os.path.join(BASE_DIR, "storage")
os.makedirs(STORAGE_PATH, exist_ok=True)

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

# Mount Static Storage
app.mount("/storage", StaticFiles(directory=STORAGE_PATH), name="storage")

# Mount API Routers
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


@app.get("/", response_class=HTMLResponse)
async def serve_root():
    """Serves the complete 10-tab Studio Dashboard at the root web URL."""
    if os.path.exists(DASHBOARD_PATH):
        return FileResponse(DASHBOARD_PATH)
    return "<h1>Telugu AI & Quantum Studio Dashboard loading...</h1>"


@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    """Direct alias to Studio Dashboard."""
    if os.path.exists(DASHBOARD_PATH):
        return FileResponse(DASHBOARD_PATH)
    return "<h1>Dashboard file not found</h1>"


@app.get("/health")
async def health_check(request: Request):
    """Health check endpoint. Renders interactive UI when opened in browser, JSON for APIs."""
    accept_header = request.headers.get("accept", "")
    
    # If viewed in a web browser, display a visual health card with 1-click button to dashboard
    if "text/html" in accept_header:
        return HTMLResponse(content=f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
          <meta charset="UTF-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>System Status - Telugu AI & Quantum Studio</title>
          <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
          <style>
            body {{
              background-color: #0a0d14;
              color: #f0f4f8;
              font-family: 'Plus Jakarta Sans', sans-serif;
              display: flex;
              align-items: center;
              justify-content: center;
              min-height: 100vh;
              margin: 0;
            }}
            .card {{
              background: #121722;
              border: 1px solid #1e2638;
              border-radius: 16px;
              padding: 32px 36px;
              max-width: 540px;
              width: 90%;
              box-shadow: 0 12px 36px rgba(0,0,0,0.5);
              text-align: center;
            }}
            .badge-pulse {{
              display: inline-flex;
              align-items: center;
              gap: 8px;
              background: rgba(0, 230, 118, 0.15);
              border: 1px solid #00e676;
              color: #00e676;
              padding: 6px 14px;
              border-radius: 20px;
              font-size: 13px;
              font-weight: 700;
              margin-bottom: 16px;
            }}
            .dot {{
              width: 8px;
              height: 8px;
              border-radius: 50%;
              background: #00e676;
              box-shadow: 0 0 10px #00e676;
            }}
            h2 {{ font-size: 22px; margin: 0 0 8px; font-weight: 800; }}
            p {{ color: #8a99ad; font-size: 13.5px; margin: 0 0 24px; }}
            .details {{
              background: #161d2d;
              border-radius: 10px;
              padding: 16px;
              text-align: left;
              font-size: 13px;
              line-height: 1.8;
              margin-bottom: 24px;
            }}
            .btn {{
              background: linear-gradient(135deg, #00f2fe, #4facfe);
              color: #000;
              padding: 12px 24px;
              border-radius: 8px;
              text-decoration: none;
              font-weight: 700;
              font-size: 14px;
              display: inline-block;
              box-shadow: 0 4px 16px rgba(0, 242, 254, 0.3);
            }}
          </style>
        </head>
        <body>
          <div class="card">
            <div class="badge-pulse">
              <div class="dot"></div>
              SYSTEM STATUS: HEALTHY & ONLINE
            </div>
            <h2>Telugu AI & Quantum Studio</h2>
            <p>Production server is running on port 8500.</p>
            <div class="details">
              <div>▶ <strong>YouTube Channel:</strong> <span style="color:#ff5252">{settings.YOUTUBE_CHANNEL_HANDLE}</span></div>
              <div>✉️ <strong>Notification Email:</strong> <span style="color:#00f2fe">{settings.NOTIFICATION_EMAIL}</span></div>
              <div>📁 <strong>Drive Folder:</strong> {settings.GOOGLE_DRIVE_FOLDER_NAME}</div>
              <div>⏰ <strong>Daily Cadence:</strong> {settings.VIDEOS_PER_DAY} Video / Day ({settings.DAILY_RESEARCH_TIME} IST)</div>
            </div>
            <a href="/" class="btn">🚀 Open Full Studio Dashboard →</a>
          </div>
        </body>
        </html>
        """)

    # Return pure JSON for API / programmatic checks
    return JSONResponse(content={
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "youtube_channel": settings.YOUTUBE_CHANNEL_HANDLE,
        "notification_email": settings.NOTIFICATION_EMAIL,
        "drive_folder": settings.GOOGLE_DRIVE_FOLDER_NAME
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8500, reload=True)
