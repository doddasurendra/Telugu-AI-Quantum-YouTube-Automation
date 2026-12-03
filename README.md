# YouTube Automation Studio â€” @SurendraTechVerse

A role-based multi-agent studio for a Telugu channel about AI and Quantum Technology.

**Status: Milestone 1 (Foundation) done.** No agent produces content yet. The scheduler, topic
finding, scripts, voice, video, email sending and YouTube upload arrive in M2â€“M7. What exists now
is the safe foundation they will run on:

- settings with validation
- the database and migrations
- the 21-step state machine with every gate checked in the database
- the admin token
- signed single-use email links
- logs that hide secrets
- an honest `/health` page
- 127 tests

## Setup on Windows (step by step)

1. **Install Python 3.12** from python.org. Tick "Add python.exe to PATH".
2. **Install FFmpeg** (needed from M4). Open PowerShell and run:
   `winget install Gyan.FFmpeg`
   Then close PowerShell and open a new one.
3. **Open PowerShell in this folder** and install the libraries:
   ```powershell
   python -m pip install -r requirements.txt
   ```
4. **Create your `.env`.** Copy the example:
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env` in Notepad. `.env` is git-ignored; never paste its values into a chat.
5. **Fill in the two required security lines.** Generate two different random values, one per line:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
   - `ADMIN_TOKEN=` â€” your admin password for every change (header `X-Admin-Token`).
   - `APP_SECRET_KEY=` â€” signs the approval links in emails.
6. **Fill in `OWNER_EMAIL=`** with the address that should receive topic, script and final-review emails.
7. **Start the studio:**
   ```powershell
   python -m app
   ```
   It creates or updates the database in `data\studio.db` automatically.
8. Open **http://127.0.0.1:8000/health** to see the real status of every connection.
   Open **http://127.0.0.1:8000/docs** for the API.

Keys for later milestones each go on their own `.env` line. `/health` tells you which line is missing:

| Service | `.env` lines | Needed from |
|---|---|---|
| Claude API | `ANTHROPIC_API_KEY` | M2 |
| Search | one of `TAVILY_API_KEY`, `BRAVE_API_KEY`, `SERPAPI_API_KEY` | M2 |
| Gmail (App Password, 2-Step Verification on) | `SMTP_USERNAME`, `SMTP_APP_PASSWORD`, `OWNER_EMAIL` | M2 |
| Telugu TTS | `ELEVENLABS_API_KEY`, or `GOOGLE_TTS_CREDENTIALS_FILE`, or `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` | M4 |
| YouTube | `YOUTUBE_CLIENT_SECRETS_FILE` (OAuth client JSON from Google Cloud) | M6 |
| Drive / Notion / Git archive | `GOOGLE_DRIVE_*`, `NOTION_*`, `ARCHIVE_GIT_REPO_PATH` | M7 |

## Run the tests

```powershell
python -m pytest
```

## Check M1 yourself

1. Go to `/health`. Every service without keys shows **NOT_CONNECTED** and names its `.env` line.
   - A key that is present but not tested yet shows **CONFIGURED_NOT_VERIFIED**, never "connected".
   - Only the database and FFmpeg are actually tested in M1.
2. Try a change without the admin token. It must answer **401**:
   ```powershell
   Invoke-RestMethod -Method Put http://127.0.0.1:8000/api/settings -Body '{"kill_switch":true}' -ContentType application/json
   ```
3. Try to switch off the final approval gate, or to add WhatsApp. Both answer **422**. No such setting exists:
   ```powershell
   $h = @{"X-Admin-Token" = "<your ADMIN_TOKEN from .env>"}
   Invoke-RestMethod -Method Put http://127.0.0.1:8000/api/settings -Headers $h -ContentType application/json -Body '{"final_approval_required":false}'
   Invoke-RestMethod -Method Put http://127.0.0.1:8000/api/settings -Headers $h -ContentType application/json -Body '{"notification_channel":"whatsapp"}'
   ```
4. Create a `[SAMPLE]` project and try to push it forward. The gate refuses with the reason:
   ```powershell
   $p = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/projects/sample -Headers $h -ContentType application/json -Body '{}'
   Invoke-RestMethod http://127.0.0.1:8000/api/projects/$($p.id)/check/THREE_TOPICS_READY
   ```
5. Turn on the kill switch:
   ```powershell
   Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/kill-switch -Headers $h -ContentType application/json -Body '{"on":true}'
   ```
   `/health` shows `kill_switch: ON`.

## How it is built

```
app/
  settings.py         .env settings (secrets) + owner-editable StudioSettings (validated, stored in DB)
  logging_setup.py    JSON logs, automatic secret redaction
  security.py         admin token; signed, expiring, single-use, version-bound email links
  health.py           honest per-service status
  db/                 SQLAlchemy models, session, Alembic migrations (run automatically)
  pipeline/
    states.py         the 21 steps and allowed moves; restart targets
    gates.py          one DB-checked gate per target state
    state_machine.py  the only code that moves projects; audit trail; kill switch / budget stop
    decisions.py      owner decisions at Gates 1-3, version binding, conflict -> pause
    versions.py       current script hash / video+thumbnail hashes (re-hashed from disk) / metadata version
  agents/base.py      typed agent contract + run recorder (start, end, cost, result, error)
  services/           settings store, budgets, audit log
  api/                /health, /api/settings, /api/projects, /actions/{signed link}
tests/                127 tests
```

### Safety rules enforced in code (each has tests)

- **Gates are checked in the database**, keyed by the state being entered. A restart from FAILED goes
  through the same checks and can only land before Gate 3. Re-archiving is the one exception, and only
  after a real, approved upload.
- **Gate 2** is bound to the script content hash. Any edit makes a new version that needs a new approval.
- **Gate 3** is bound to:
  - the long and short video file hashes, re-hashed from disk
  - the metadata version
  - the thumbnail hash
  - the review round

  Any change cancels the approval. The review email must be recorded as **SENT** before the project waits.
- **Silence, an opened email or an expired link is never approval.**
  - Opening a link only shows a confirmation page.
  - The decision is recorded when you press the button.
  - Each link works once.
- **Conflicting decisions pause the project.** Neither decision counts.
- **No upload is possible without approval.**
  - The same approved bundle can never be uploaded twice; the database enforces this too.
  - An upload only counts with a real YouTube video ID, on the verified channel, as private or unlisted.
- **Public publishing** can only be turned on after a successful private or unlisted test upload.
- **`[SAMPLE]` data** can never be selected, approved or uploaded.
- **The kill switch and the daily, monthly and per-video budgets** stop every move and every agent run.
  Moving a project to FAILED is still allowed.
- **Gate 3 cannot be turned off, and notifications are email only.** No setting exists for either,
  and any attempt is rejected.
