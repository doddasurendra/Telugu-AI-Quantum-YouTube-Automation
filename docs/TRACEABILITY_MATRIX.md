# Traceability Matrix (re-graded at Milestone 1, 2 Dec 2026)

The previous version marked all 41 rows **IMPLEMENTED**, citing files and tests that do not exist (e.g. `qc_service.py`, `scoring_service.py`, `frontend/src/views/*.jsx`, `test_qc_service.py`). This version grades against **working, tested behaviour** only.

Status legend:
- **IMPLEMENTED**: working end-to-end, with a test.
- **PARTIAL**: real foundation exists, but the feature is incomplete.
- **SAMPLE-ONLY**: UI/data scaffold exists, but it produces labelled mock data.
- **BLOCKED**: needs credentials, consent or tools.
- **NOT IMPLEMENTED**.

A sentence-level inventory of every source line (Part C completeness requirement) will extend this file milestone by milestone. See `docs/AUDIT.md` §8 for missing source files.

| ID | Requirement | Status | Evidence / next step | Milestone |
|---|---|---|---|---|
| SRC-A01 | Telugu narration + English screen text | SAMPLE-ONLY | `script_service.py` returns a fixed sample script; `ScriptVersion.audio_language/screen_text_language` in schema | M3 |
| SRC-A02 | YouTube OAuth + Data API | PARTIAL | OAuth with state validation, least-privilege scopes and channel-handle verification (`publishing_routes.py`). Resumable upload code exists. Never run live. | M6, BLOCKED on OAuth client |
| SRC-A03 | Content pillars | PARTIAL | Enum in `schemas.py`; not yet editable in Settings | M2 |
| SRC-A04 | Original channel identity, high-level study of reference channels only | NOT IMPLEMENTED | – | M4 |
| SRC-A05 | Daily scouting, Asia/Kolkata, editable schedule | PARTIAL | Validated `TIMEZONE`, `DAILY_RESEARCH_TIME` (`test_config.py`); no scheduler runs | M2 |
| SRC-A06 | Transparent 6-factor scoring, configurable weights | PARTIAL | `BrainService.compute_score`; weights validated to sum to 1 (`test_config.py`); scores are fixed sample inputs | M2 |
| SRC-A07 | Gate 1: 3 cards, manual select, optional auto-select with deadline | SAMPLE-ONLY | Selection on sample topics; email select link is signed and single-use (`test_api_honesty.py`) | M2 |
| SRC-A08 | Research, source ledger, claim verification | PARTIAL | `research_sources`, `claims` tables (status, number unit/geography/methodology); service returns SAMPLE data | M3, BLOCKED on LLM/search keys |
| SRC-A09 | Shorts + long scripts, subtitles, pronunciation dictionary | SAMPLE-ONLY | Fixed sample | M3 |
| SRC-A10 | Gate 2: script approval bound to version, diff, regenerate | PARTIAL | Guard `SCRIPT_APPROVED` requires APPROVE bound to content SHA-256; a new version blocks old approval (`test_script_approval_required_and_bound_to_hash`). No diff/regenerate UI yet. | M3 |
| SRC-A11 | Avatar/voice adapter (optional mode) | PARTIAL | Avatar states only in AVATAR mode, human PASS required (`test_avatar_mode_requires_human_pass`); no provider integration | M4, BLOCKED on provider + consent |
| SRC-A12 | Automated QC | PARTIAL | Gate requires non-mock render + PASS/WARNING QC bound to file hash (`test_simulated_render_never_passes_qc_gate`, `test_blocked_qc_or_qc_for_other_file_rejected`); no measurements yet | M5, BLOCKED on FFmpeg |
| SRC-A13 | Gate 3: final approval bound to file hash | PARTIAL | `HUMAN_APPROVED` guard checks hash; invalidation blocks upload (`test_reject_after_approve…`); email one-click approve disabled | M5 |
| SRC-A14 | Private/unlisted upload, metadata, resumable, no duplicates | PARTIAL | Public uploads blocked unless `PUBLIC_PUBLISHING_ENABLED`; `publish_records.idempotency_key` unique; `YOUTUBE_PUBLISHED` requires a real remote id (`test_published_requires_real_remote_video_id`) | M6 |
| SRC-A15 | Analytics | NOT IMPLEMENTED | `analytics_snapshots` table with `source` provenance column | M7 |
| SRC-A16 | Dashboard (10 sections) | SAMPLE-ONLY | `frontend/dashboard.html` is mostly static mock-ups (banner says so) | M2+ |
| SRC-A17 | RBAC, budgets, audit log | PARTIAL | Admin token on all mutations; `audit_log` written on every transition; budget fields validated; no per-role users yet | M7 |
| SRC-A18 | Secrets management, log redaction | IMPLEMENTED | `SecretStr`, `.env` git-ignored, `logging_config.py` redaction (`test_log_redaction…`, `test_secrets_are_masked_in_repr`) | M1 |
| SRC-A19 | Health checks | IMPLEMENTED | `/health`, `/health/live` (`test_health_is_honest`) | M1 |
| SRC-A20 | DB migrations | IMPLEMENTED | Alembic rev 0001, applied on startup; tests migrate a fresh DB | M1 |
| SRC-B01–B04 | Four jobs: BRAIN, FACE+VOICE, FACTORY, DELIVERY | SAMPLE-ONLY | Legacy services; to be restructured as D3 agents | M2–M7 |
| SRC-B05 | Slide 1: morning 3-topic shortlist | SAMPLE-ONLY | – | M2 |
| SRC-B06 | Slide 2: four story types + hook + free resource | SAMPLE-ONLY | `StoryType` enum | M2 |
| SRC-B07 | Slide 3: two language layers | SAMPLE-ONLY | – | M3 |
| SRC-B08 | Slide 4: mark fixes → rewrite → lock | NOT IMPLEMENTED | Versioning schema ready | M3 |
| SRC-B09 | Slide 5: natural spoken Telugu rules | PARTIAL | `skills/telugu_script_writer.md` (instructions only) | M3 |
| SRC-B10 | Slide 6: authorized voice + Looks 1–5 | SAMPLE-ONLY | Looks are sample, unapproved, no consent | M4 |
| SRC-B11 | Slide 7: one-time PASS/FAIL sample | PARTIAL | Human fields required, no PASS default; `AVATAR_SAMPLE` approval guard | M4 |
| SRC-B12 | Slide 8: video as code | PARTIAL | `plan_executor.py` parses/validates plan; no renderer | M4 |
| SRC-B13 | Slide 9: plan file sample timings | PARTIAL | `video_factory/sample_plans/astra_sample.json` | M4 |
| SRC-B14 | Slide 10: ~34 reusable parts | SAMPLE-ONLY | Names listed in `factory_service.py`, `components/index.js`; no rendered components | M4 |
| SRC-B15 | Slide 11: motion rules | PARTIAL | `motion_rules.js` constants; not applied/checked | M4 |
| SRC-B16 | Slide 12: sound + final checker | NOT IMPLEMENTED | – | M4/M5, BLOCKED on FFmpeg |
| SRC-B17 | Slide 13: short project code (configurable prefix) | PARTIAL | `PROJECT_CODE_PREFIX` validated; `projects.project_code` unique | M7 |
| SRC-B18 | Slide 14: caption, pinned comment, free gift | SAMPLE-ONLY | `delivery_service.py` | M7 |
| SRC-B19 | Slide 15: compliant FREE keyword flow | SAMPLE-ONLY | Manual lead record endpoint only | M7 |
| SRC-B20 | Slide 16: YouTube + optional Instagram | PARTIAL / NOT IMPLEMENTED | YouTube as A14; Instagram not started | M6 / later |
| SRC-B21 | Slide 17: Notion, Drive, GitHub | PARTIAL | GitHub in use; Drive = local mirror only (honest, no fake URL); Notion not connected | M7 |
| SRC-B22 | Slide 18: tech stack | PARTIAL | See AUDIT §5 | – |
| SRC-B23 | Slide 19: cost estimate | NOT IMPLEMENTED | `docs/COST_ESTIMATES.md` needs re-verification against current pricing | M4 |
| SRC-B24 | Slide 20: end state | NOT IMPLEMENTED | – | M7 |
| SRC-B11s | Unified state machine with gates, owner, timestamps, versions, retry count, audit | PARTIAL | Engine done: `core/pipeline.py`, `test_pipeline_gates.py` (21 tests). Not yet driven by agents. The "limited, configurable revision cycle" count is not enforced. | M1 → M2 |
| SRC-D1 | Connect and verify @SurendraTechVerse | PARTIAL | Callback refuses mismatched channel and does not save token; untested live | M6, BLOCKED on OAuth client |
| SRC-D2 | Faceless default | PARTIAL | `PRODUCTION_MODE=FACELESS` default; state guard skips avatar (`test_faceless_default…`) | M4 |
| SRC-D3 | 13 role-based agents | NOT IMPLEMENTED | `agent_runs` table ready | M2–M7 |
| SRC-D4 | Email + WhatsApp review, authenticated, replay-protected | PARTIAL | Signed, version-bound, single-use tokens (`test_security.py`, replay test). WhatsApp official Cloud API sender + HMAC-signed delivery webhook (`adapters/whatsapp_cloud.py`, `test_whatsapp_cloud.py`): records SENT/DELIVERED/FAILED/NOT_CONFIGURED honestly, receipts never approve. Not yet run live; review template not yet approved. Email NOT_CONFIGURED reported honestly | M5, BLOCKED on SMTP password / Meta token |
| SRC-D5 | Mandatory approval-to-upload state machine | PARTIAL | Guards enforced in `core/pipeline.py` and tested:<br>• fact-check ledger must be clean (`test_fact_check_must_pass_before_script`)<br>• review delivered on all configured channels (`test_review_must_be_delivered_on_all_channels`)<br>• approval bound to video hash + metadata version + thumbnail hash (`test_changed_thumbnail_invalidates_bound_approval`)<br>• conflicting decisions pause (`test_conflicting_decisions_pause`)<br>• silence stays waiting<br>• mock never approved<br>• channel re-verified after approval (`test_upload_requires_channel_reverification`)<br>• FAILED restart cannot skip gates (`test_failed_restart_cannot_skip_gates`)<br>**Gaps:** the agents that produce these records (fact-checker, notifier, publisher) don't exist yet; reviewer authentication for approvals is M5; expired-token handling is covered by tokens, not yet by the approval flow. | M1 → M5/M6 |
| SRC-D6 | Least privilege, kill switch, rate limits, budgets | PARTIAL | Scopes reduced; admin token; public publishing off; no kill switch/rate limits yet | M7 |
| SRC-D7 | Acceptance tests | PARTIAL | Gate tests above; others per milestone | – |
