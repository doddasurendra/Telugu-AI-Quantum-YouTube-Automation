# Repository Audit & Milestone 1 Report

*Audit date: 2 December 2026. Baseline commit: `3a4e11c`. Scope: Master Build Prompt Parts A–D.*

## 1. Summary

Before this milestone the repository **looked** complete: a 10-tab dashboard, a 17-state machine, 12 passing tests and a traceability matrix marking all 41 requirements IMPLEMENTED. In practice almost every stage was a **simulation that reported itself as real**. The spec explicitly forbids this: "Do not create fake success states… fabricated source links or buttons that do nothing."

Milestone 1 did not delete those features. It **quarantined** them:

- Fabricated data now carries `is_mock=true` and a `[SAMPLE]` label, and its URLs point to `example.invalid`.
- Simulated output can no longer pass a gate.
- Every gate bypass is disabled.
- A real foundation now exists: typed config, a relational schema with migrations, a persisted per-project D5 state machine with DB-checked gates, signed single-use action tokens, API auth, redacted structured logs and an honest `/health`.

## 2. Critical findings (pre-M1), all fixed in M1

| # | Severity | Finding | Where (pre-M1) | M1 fix |
|---|---|---|---|---|
| 1 | **Critical / security** | Approval tokens were `sha256(action:id:day:"secret_salt")[:16]`. The salt was committed to git, so **anyone could forge an "APPROVE & UPLOAD" link**. Tokens were not single-use. | `services/email_service.py:35-46` | HMAC-SHA256 with `APP_SECRET_KEY`. Tokens are expiring, bound to action + object + version, and single-use via the `used_nonces` table (`core/security.py`). A test proves the old forged token is rejected. |
| 2 | **Critical / security** | No API auth and `CORS *`. Any website open in the browser could POST to `localhost:8500` (select topic, approve, upload). | `main.py:34-40` | CORS is limited to configured origins. Every non-GET `/api` call needs `X-Studio-Token` (a custom header forces a preflight). The server binds `127.0.0.1` by default. |
| 3 | **Critical / gate bypass** | `POST /api/system/run-today-pipeline` auto-approved topic, script, avatar calibration (fabricated 97.2 % lip-sync) and final video as `dashboard:creator`, then uploaded. `run_full_automation.py` did the same from the CLI. | `api/settings_routes.py:27-77`, `run_full_automation.py` | Both disabled (410 / exit 2) with an explanation. |
| 4 | **Critical / gate bypass** | `GET /api/email-action/approve-video` approved and uploaded in one click. It never checked the video hash. | `api/email_action_routes.py:55-109` | Disabled (410) until the M5 hash-bound, authenticated approval flow exists. |
| 5 | **Critical / fake success** | `render_video` wrote **no file** but returned `is_mock=False`, a hardcoded **PASS** QC report (-14.1 LUFS, 97.2 lip-sync, "0 black frames", "99.2 % STT") and a "file hash" computed from a manifest string, not file bytes. | `services/factory_service.py:105-175` | Now returns `is_mock=True`, `file_hash=None` and QC `BLOCKED: NOT_RUN`. QC schema defaults changed from PASS to None/BLOCKED. |
| 6 | **Critical / fake success** | Upload moved to PUBLISHED and ARCHIVED **even when the upload failed**. It also uploaded `{project_code}.mp4`, which is not the render path. | `services/orchestrator.py:216-255` | Uploads refuse mock or missing renders. A failed upload now goes to FAILED with the reason. `YouTubeAdapter.upload_video` refuses unless a channel was verified during OAuth (single choke point). |
| 7 | **High / fabricated content** | Daily topics were hardcoded and presented as real, with invented URLs (`arxiv.org/abs/2403.01234`, `ieeexplore…/9876543`, invented GitHub repos), invented stats ("+1,800 stars", "NASSCOM report… 24,000 surveyed") and fixed scores. Research quoted an invented IBM "94.2 % approximation ratio" and marked claims VERIFIED. The script stated "+45 % demand (NASSCOM 2026)". | `brain_service.py`, `research_service.py`, `script_service.py` | Labelled `[SAMPLE]`/`is_mock=true`. URLs replaced with `example.invalid`, statistics removed, claims set to UNVERIFIED. |
| 8 | **High / fake success** | The LLM adapter returned fixed Telugu strings **even when an API key was set**. | `adapters/llm_adapter.py:30-34` | Now raises `LLMNotAvailable`. Status `NOT_IMPLEMENTED`. |
| 9 | **High / consent** | The presenter profile auto-created itself with `consent_confirmed=True`, calibration **PASS** and all looks approved. | `services/face_voice_service.py:71-81` | Consent False, calibration PENDING, looks unapproved. The calibrate API requires all human fields and nothing defaults to PASS. |
| 10 | **High / fake success** | The email "sandbox" returned `sent: True` for email it never sent. | `services/email_service.py:180-190` | Returns `sent: False, mode: NOT_CONFIGURED`. |
| 11 | **High / fake success** | The Drive "archive" returned a fabricated `drive.google.com/drive/folders/<name>/<code>` URL. It only wrote a local folder plus a text file named `.mp4`. | `services/drive_service.py:81-91` | Returns `destination: LOCAL_MIRROR_ONLY`, `drive_url: null`. No fake video file. |
| 12 | **High / OAuth** | The OAuth callback **never validated `state`** (CSRF). It reflected `error` unescaped (XSS) and requested the broad `youtube` scope. It used `login_hint` with a personal email and **saved the token for any channel**. | `api/publishing_routes.py` | `state` is validated and single-use, and output is HTML-escaped. Scopes reduced to `youtube.upload` + `youtube.readonly`. `channels.list(mine=true)` must match `EXPECTED_CHANNEL_HANDLE`, or the token is **not saved** (D1). |
| 13 | **High / honesty** | `docs/TRACEABILITY_MATRIX.md` marked 41/41 IMPLEMENTED. It cited files that do not exist (`qc_service.py`, `scoring_service.py`, `frontend/src/views/*.jsx`, `test_qc_service.py`, …). | docs | Re-graded honestly (see that file). |
| 14 | Medium | One global in-memory state machine shared by all projects, not persisted. | `services/orchestrator.py:33` | New persisted per-project D5 machine (`core/pipeline.py`). The legacy orchestrator remains for sample data only and is replaced in M2. |
| 15 | Medium / privacy | A personal email was hardcoded as a config default and in the README, the `/health` JSON, the dashboard and tests. | many | Removed from code and config defaults (`REVIEWER_EMAIL` is empty by default). **It remains in git history and on the deployed Firebase page. See §7.** |
| 16 | Medium | `SecretStr` was not used; placeholder text in `.env.example` (`your_api_key_here`) would count as "configured". | `config.py`, `.env.example` | All secrets use `SecretStr` (masked in repr/logs); placeholders are empty. |

## 3. What existed and was kept

- Pydantic domain schemas, the 34-component manifest list, the plan-executor scaffold, the motion-rules file, `skills/*.md` instruction files and the sample plan.
- The YouTube resumable-upload code path, which is real `googleapiclient` code. It has never been exercised against a live channel in this repo, and is now protected by the channel check and the public-publishing switch.
- The dashboard HTML, now with an M1 banner, the admin token header and personal data removed. Most panels are still static mock-ups; it is rebuilt in M2.

## 4. Milestone 1 deliverables (implemented and tested)

| Deliverable | Files | Tests |
|---|---|---|
| Typed, validated config (weights sum to 1, HH:MM, timezone, handle, final approval cannot be disabled, SecretStr) | `backend/app/core/config.py`, `.env.example` | `test_config.py` (9) |
| Relational schema for §5 + projects, state_transitions, audit_log, agent_runs, notifications, used_nonces, setting_overrides | `backend/app/db/models.py` | via `test_pipeline_gates.py` |
| Alembic migrations, auto-applied on startup | `alembic.ini`, `backend/migrations/` (revs `0001`, `0002`) | fixture runs `upgrade head` and checks revision == head |
| D5 + B11 state machine: persisted and audited, with DB-checked gates:<br>• clean claim ledger before a script<br>• script approval bound to content hash<br>• faceless default; avatar states only in avatar mode, with human PASS<br>• mock renders never pass QC; QC bound to file hash<br>• review delivered on all configured channels (email + WhatsApp)<br>• final approval bound to video hash + metadata version + thumbnail hash<br>• conflicting decisions pause<br>• invalidation; channel re-verified after approval<br>• publish/archive/complete require a real remote video id<br>• FAILED from anywhere with a reason; restart cannot skip gates; retry count<br>• idempotent project creation | `backend/app/core/pipeline.py`, migration `0002` | `test_pipeline_gates.py` (21) |
| Signed, expiring, version-bound, single-use action tokens | `backend/app/core/security.py`, `api/email_action_routes.py` | `test_security.py`, `test_api_honesty.py` |
| API auth for mutations + restricted CORS | `backend/app/main.py` | `test_api_honesty.py` |
| Structured JSON logging with secret and credential-pattern redaction | `backend/app/core/logging_config.py` | `test_security.py::test_log_redaction…` |
| Honest health (`/health`, `/health/live`): DB revision, every integration NOT_CONNECTED / CONFIGURED_UNVERIFIED / NOT_IMPLEMENTED, ffmpeg presence | `backend/app/core/health.py` | `test_api_honesty.py::test_health_is_honest` |
| Legacy fakes quarantined (see §2) | services/adapters listed above | `test_pipeline_e2e.py` (now asserts the pipeline **stops** at QC), `test_drive_service.py`, `test_email_service.py` |

Result: **57 tests pass** (`python -m pytest backend/tests`). Live server smoke test: `/health` → db OK rev 0002, youtube NOT_CONNECTED, llm NOT_IMPLEMENTED, ffmpeg MISSING; unauthenticated POST → 503/401.

## 5. Proposed architecture (recommendation)

Keep the existing stack: **Python FastAPI + SQLAlchemy/Alembic**. SQLite now; the schema is portable to PostgreSQL/Supabase by changing `DATABASE_URL`.

- **Orchestration:** an in-process durable job runner backed by the `agent_runs` table (APScheduler for the Asia/Kolkata daily trigger). It provides bounded retries, a dead-letter status and manual restart via `FAILED → stage`. n8n is optional later. I recommend not adding it now: it is one more service to host, and the gates must live in our DB anyway.
- **Agents (Part D3):** 13 role classes, each with typed input/output (Pydantic), an allowed-tool list, a prompt/config version and its own `agent_runs` rows. The Orchestrator is the only one that calls `ProjectStateService.transition`. Only the Publisher holds the YouTube upload client. The Notification agent can create `notifications` rows but cannot write `approvals`.
- **Providers behind adapters:** LLM (Claude recommended), search/news, TTS/voice, avatar (optional), renderer, YouTube, email, WhatsApp, Drive, Notion.
- **Rendering (M4):** Remotion (Node 24 is installed) for the component library plus FFmpeg for assembly, loudness (`loudnorm`), `blackdetect` and `freezedetect`, so QC measures real values.
- **Frontend:** replace the static dashboard with real views backed by the API (M2 onward). Keep it as a single-origin app served by FastAPI.

## 6. Milestone plan

| M | Scope | Blocked on |
|---|---|---|
| **M1** ✅ | Audit, config, schema + migrations, D5 state machine, security, logging, health, fake-path quarantine | – |
| M2 | Trend Scout agent (search/news connectors + LLM ranking), exactly 3 candidates with real URLs/dates and transparent 6-factor scores, 4 story types, topic history/dedup, scheduler, Gate 1 (manual + optional auto-select with deadline), in-app inbox, rebuilt dashboard views | LLM key, search API key |
| M3 | Research agent + source ledger, **independent** Fact-Checker agent, Telugu Editorial agent, Telugu narration + English screen text, Shorts + long versions, subtitles, pronunciation dictionary, script versioning/diff/approval | LLM key |
| M4 | Storyboard → plan file, Remotion component library (34 parts), motion rules, Telugu TTS / authorized voice, optional avatar adapter, thumbnails, test-mode short render, cost estimate gate | **FFmpeg install**, TTS provider decision, (avatar: HeyGen key + consent) |
| M5 | QC agent with measured checks (ffprobe, loudnorm, black/freeze detect, STT vs script, subtitle timing, licence check, claim drift), Notification agent (email + WhatsApp), authenticated hash-bound final approval | SMTP, WhatsApp Business setup, STT provider |
| M6 | Publisher agent: channel re-verification, private/unlisted test upload, metadata, captions, thumbnail, schedule, idempotency/no duplicates | YouTube OAuth client, owner consent |
| M7 | Analytics agent, Archive agent (Drive/Notion), delivery package (short code, caption, pinned comment, free resource), compliant FREE-keyword flow, cost dashboard, ops hardening | Drive/Notion auth |
| later | Optional Instagram Reels connector | Instagram professional account + Graph API publishing permission |

## 7. Decisions needed from you

1. **Channel handle.** The code previously targeted `@SurendraDodda-r9y`; Part D says `@SurendraTechVerse`. The default is now `@SurendraTechVerse`, and the upload path refuses any other channel. Is this the same channel renamed, or a different one?
2. **Firebase deployment (`agent--surendra`).** `firebase_public/index.html` is a public copy of the old dashboard. It shows a personal email and fake "connected/uploaded" states, and it points at `localhost:8500`. Should I remove it from hosting (`firebase hosting:disable`) or redeploy the M1 version? I have not touched the live site.
3. **Git history.** The personal email (and the old token salt) are in past commits. Rewriting public history is disruptive. Should I leave it, or do you want a history rewrite?
4. **Provider keys for M2:** LLM (recommend Anthropic Claude) and a news/search API. Choose one (e.g. Brave Search, NewsAPI, Tavily, or Google Programmable Search); each has different terms and quotas.
5. **Voice for faceless mode (M4):** your own voice clone (provider + consent) or a clearly labelled stock Telugu TTS voice to start.
6. **WhatsApp:** do you have (or want to create) a Meta WhatsApp Business account? It requires a business-verified number and approved message templates. Without one, D4 can only deliver by email plus the dashboard.
7. **FFmpeg:** please install it (`winget install Gyan.FFmpeg`). M4 and M5 cannot produce or measure real video without it.

## 8. Source-material gaps

The architecture screenshots and `YouTube_Automation_Complete_20_Slides.pptx` named in the prompt are **not in this repository or this session**. Only the text of the master prompt was supplied. The existing `docs/SOURCE_INVENTORY.md` claims a verbatim 20-slide inventory that cannot be verified against the original deck. The Part B10 slide checklist text from the prompt is used as the authoritative slide source until you supply the files (drop them into `docs/sources/`).
