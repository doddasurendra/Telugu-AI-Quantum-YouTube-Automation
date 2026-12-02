# Telugu AI & Quantum YouTube Automation

Daily content studio for a Telugu AI / quantum-technology YouTube channel (target: **@SurendraTechVerse**, configurable). It discovers topics, researches and fact-checks them, writes Telugu narration with English on-screen text, produces faceless (default) or optional avatar videos, runs QC, waits for **your authenticated approval**, then uploads to the verified channel.

> **Current status: Milestone 1 of 7 (foundation).** Topic discovery, research, scripting, rendering, QC and publishing are **not live yet**. Legacy screens and services produce clearly labelled **SAMPLE data** (`is_mock: true`) that can never be approved or uploaded. See [`docs/AUDIT.md`](docs/AUDIT.md) for the full audit and plan, and `GET /health` for the real status of every integration.

## What works now (M1)

- Typed, validated configuration (`backend/app/core/config.py`, `.env.example`)
- Relational schema + Alembic migrations (`backend/app/db`, `backend/migrations`), applied automatically on startup
- Per-project pipeline state machine (Part D5). Persisted and audited, with database-checked gates: script approval bound to its content hash, QC bound to the file hash, final approval bound to the render hash, mock output never passes, and a publish requires a real YouTube video id (`backend/app/core/pipeline.py`)
- Signed, expiring, single-use approval-link tokens; admin token required on every state-changing API call; restricted CORS
- Structured JSON logs with secret redaction
- Honest `/health`: each integration reports `NOT_CONNECTED`, `CONFIGURED_UNVERIFIED` or `NOT_IMPLEMENTED`
- YouTube OAuth that saves the token **only** if the connected channel matches `EXPECTED_CHANNEL_HANDLE`

## Setup (fresh clone, Windows PowerShell)

```powershell
cd Telugu-AI-Quantum-YouTube-Automation
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
# Generate two secrets and paste them into .env as APP_SECRET_KEY and STUDIO_ADMIN_TOKEN:
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Run the tests:

```powershell
$env:PYTHONPATH = "."
python -m pytest backend/tests -q
```

Start the API (binds to localhost only):

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8500
```

Then:
- `http://localhost:8500/health`: real integration status
- `http://localhost:8500/docs`: API docs
- `http://localhost:8500/`: dashboard. Paste your `STUDIO_ADMIN_TOKEN` into the banner. Most panels are still pre-M1 mock-ups.

Database migrations can also be applied manually: `python -m alembic upgrade head`.

## Connecting YouTube (when ready for M6)

1. In Google Cloud Console, create an OAuth client (type "Web application") with redirect URI `http://localhost:8500/api/delivery/youtube/callback`, and enable *YouTube Data API v3*.
2. Put `YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET` in `.env`.
3. Open `http://localhost:8500/api/delivery/youtube/connect` and sign in with the account that owns @SurendraTechVerse (choose the Brand Account if asked). If the connected channel's handle does not match, the token is **not** saved.

Public publishing stays disabled (`PUBLIC_PUBLISHING_ENABLED=false`) until a private/unlisted test upload and the approval flow have passed.

## Layout

```
backend/app/core/      config, security, logging, health, pipeline (D5 state machine), legacy state_machine
backend/app/db/        SQLAlchemy models + session/migration helpers
backend/migrations/    Alembic migrations
backend/app/services/  legacy BRAIN/FACTORY/DELIVERY services (sample data, to be replaced by D3 agents)
backend/app/adapters/  provider adapters (YouTube, LLM, avatar, storage)
backend/tests/         49 tests
frontend/dashboard.html
video_factory/         plan schema, sample plan, component list, motion rules
skills/                editorial / research / QC instruction files
docs/                  AUDIT.md, TRACEABILITY_MATRIX.md, ARCHITECTURE, OPERATIONS, COSTS
```
