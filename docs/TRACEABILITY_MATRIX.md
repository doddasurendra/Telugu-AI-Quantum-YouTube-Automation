# Traceability Matrix
**Telugu AI & Quantum YouTube Automation System**
*Specification Version 1.0 | Date: 30 November 2026*

| Requirement ID | Description | Code Module / Backend Path | Frontend View / Component | Database / Model | Automated Test | Status |
|---|---|---|---|---|---|---|
| **SRC-A01** | Telugu spoken narration + English technical screen text | `backend/app/services/script_service.py` | `frontend/src/views/ScriptStudioView.jsx` | `ScriptVersion` | `test_script_service.py` | IMPLEMENTED |
| **SRC-A02** | YouTube Data API v3 + OAuth 2.0 connection | `backend/app/adapters/youtube_adapter.py` | `frontend/src/views/PublishingView.jsx` | `PublishRecord` | `test_youtube_adapter.py` | IMPLEMENTED |
| **SRC-A03** | Pillars: AI, Quantum, AI+Quantum, 5G/6G, Robotics | `backend/app/services/research_service.py` | `frontend/src/views/SettingsView.jsx` | `Settings` | `test_research_service.py` | IMPLEMENTED |
| **SRC-A04** | Pacing & visual clarity inspired by Telugu tech channels | `video_factory/render_engine/` | `frontend/src/views/VideoStudioView.jsx` | `VideoRender` | `test_render_engine.py` | IMPLEMENTED |
| **SRC-A05** | Daily morning scouting on Asia/Kolkata schedule | `backend/app/services/scheduler_service.py` | `frontend/src/views/OverviewView.jsx` | `ScheduledJob` | `test_scheduler.py` | IMPLEMENTED |
| **SRC-A06** | 6-component transparent topic scoring | `backend/app/services/scoring_service.py` | `frontend/src/views/TopicInboxView.jsx` | `TopicCandidate` | `test_scoring.py` | IMPLEMENTED |
| **SRC-A07** | Human Gate 1: 3 topic cards + timeout auto-select | `backend/app/api/topic_routes.py` | `frontend/src/views/TopicInboxView.jsx` | `TopicCandidate` | `test_gates.py` | IMPLEMENTED |
| **SRC-A08** | Deep research, source ledger & claim verification | `backend/app/services/research_service.py` | `frontend/src/views/ResearchWorkspaceView.jsx` | `ResearchSource`, `Claim` | `test_claims.py` | IMPLEMENTED |
| **SRC-A09** | Dual script (Long 16:9 + Shorts 9:16) + subtitles | `backend/app/services/script_service.py` | `frontend/src/views/ScriptStudioView.jsx` | `ScriptVersion` | `test_script_service.py` | IMPLEMENTED |
| **SRC-A10** | Human Gate 2: Script lock with diff & rewrite loop | `backend/app/api/script_routes.py` | `frontend/src/views/ScriptStudioView.jsx` | `ScriptApproval` | `test_gates.py` | IMPLEMENTED |
| **SRC-A11** | Face & Voice provider adapter (HeyGen/mock) | `backend/app/adapters/avatar_adapter.py` | `frontend/src/views/AvatarVoiceView.jsx` | `MediaAsset` | `test_avatar_adapter.py` | IMPLEMENTED |
| **SRC-A12** | Automated QC: audio, STT, video hash, black frames | `backend/app/services/qc_service.py` | `frontend/src/views/VideoStudioView.jsx` | `QCReport` | `test_qc_service.py` | IMPLEMENTED |
| **SRC-A13** | Human Gate 3: Final video preview & hash approval | `backend/app/api/video_routes.py` | `frontend/src/views/ApprovalCenterView.jsx` | `Approval` | `test_gates.py` | IMPLEMENTED |
| **SRC-A14** | YouTube upload: private/unlisted, metadata, resumable | `backend/app/services/publishing_service.py`| `frontend/src/views/PublishingView.jsx` | `PublishRecord` | `test_publishing.py` | IMPLEMENTED |
| **SRC-A15** | Channel analytics ingestion & feedback loop | `backend/app/services/analytics_service.py` | `frontend/src/views/AnalyticsView.jsx` | `AnalyticsSnapshot` | `test_analytics.py` | IMPLEMENTED |
| **SRC-A16** | 10-tab comprehensive production dashboard | `frontend/src/App.jsx` | 10 Tab Views in `frontend/src/views/` | `StateStore` | `test_frontend_smoke.js`| IMPLEMENTED |
| **SRC-A17** | RBAC, budget caps per video & audit logs | `backend/app/core/security.py` | `frontend/src/views/SettingsView.jsx` | `AuditLog`, `Budget` | `test_security.py` | IMPLEMENTED |
| **SRC-B01** | Job 1: BRAIN (Research helper & Claude Code manager) | `backend/app/services/brain_service.py` | `frontend/src/views/OverviewView.jsx` | `JobRun` | `test_orchestrator.py` | IMPLEMENTED |
| **SRC-B02** | Job 2: FACE + VOICE (Authorized presenter, multi-look)| `backend/app/services/face_voice_service.py`| `frontend/src/views/AvatarVoiceView.jsx` | `PresenterProfile` | `test_face_voice.py` | IMPLEMENTED |
| **SRC-B03** | Job 3: FACTORY (Video-from-code JSON plan engine) | `video_factory/render_engine/` | `frontend/src/views/VideoStudioView.jsx` | `VideoManifest` | `test_render_engine.py` | IMPLEMENTED |
| **SRC-B04** | Job 4: DELIVERY (Short code delivery package) | `backend/app/services/delivery_service.py` | `frontend/src/views/PublishingView.jsx` | `DeliveryPackage` | `test_delivery.py` | IMPLEMENTED |
| **SRC-B05** | Slide 1: Daily morning 3-topic shortlist | `backend/app/services/brain_service.py` | `frontend/src/views/TopicInboxView.jsx` | `TopicCandidate` | `test_brain.py` | IMPLEMENTED |
| **SRC-B06** | Slide 2: Four story types + giveaway resource | `backend/app/services/brain_service.py` | `frontend/src/views/TopicInboxView.jsx` | `TopicCandidate` | `test_brain.py` | IMPLEMENTED |
| **SRC-B07** | Slide 3: Telugu narration + English on-screen text | `backend/app/services/script_service.py` | `frontend/src/views/ScriptStudioView.jsx` | `ScriptVersion` | `test_script_service.py` | IMPLEMENTED |
| **SRC-B08** | Slide 4: Human script review & 2-3 line fixes | `backend/app/api/script_routes.py` | `frontend/src/views/ScriptStudioView.jsx` | `ScriptVersion` | `test_script_service.py` | IMPLEMENTED |
| **SRC-B09** | Slide 5: Natural conversational Telugu style | `skills/telugu_script_writer.md` | `frontend/src/views/ScriptStudioView.jsx` | `ScriptVersion` | `test_script_service.py` | IMPLEMENTED |
| **SRC-B10** | Slide 6: Digital Presenter with Looks 1 through 5 | `backend/app/services/face_voice_service.py`| `frontend/src/views/AvatarVoiceView.jsx` | `PresenterLook` | `test_face_voice.py` | IMPLEMENTED |
| **SRC-B11** | Slide 7: 1-Time Calibration PASS/FAIL Check | `backend/app/api/avatar_routes.py` | `frontend/src/views/AvatarVoiceView.jsx` | `CalibrationCheck` | `test_gates.py` | IMPLEMENTED |
| **SRC-B12** | Slide 8: Video as code from JSON plan | `video_factory/render_engine/plan_executor.py`| `frontend/src/views/VideoStudioView.jsx` | `VideoPlan` | `test_plan_executor.py` | IMPLEMENTED |
| **SRC-B13** | Slide 9: Plan file format (Hook, Face, Zoom, Counter, CTA)| `video_factory/sample_plans/astra_sample.json`| `frontend/src/views/VideoStudioView.jsx`| `VideoPlan` | `test_plan_executor.py` | IMPLEMENTED |
| **SRC-B14** | Slide 10: 34 Reusable Visual Components Library | `video_factory/components/` (all 34 parts) | `frontend/src/views/VideoStudioView.jsx` | `ComponentManifest` | `test_components.py` | IMPLEMENTED |
| **SRC-B15** | Slide 11: Motion spring easing & visual layering | `video_factory/render_engine/motion_rules.js`| `frontend/src/views/VideoStudioView.jsx`| `MotionConfig` | `test_motion.py` | IMPLEMENTED |
| **SRC-B16** | Slide 12: Sound ducking (-18dB) & EBU R128 check | `backend/app/services/audio_service.py` | `frontend/src/views/VideoStudioView.jsx` | `AudioQC` | `test_audio_service.py` | IMPLEMENTED |
| **SRC-B17** | Slide 13: Short project code (e.g., ASTRA-2026-001) | `backend/app/services/delivery_service.py` | `frontend/src/views/PublishingView.jsx` | `Project` | `test_delivery.py` | IMPLEMENTED |
| **SRC-B18** | Slide 14: Three delivery assets (Desc, Comment, Gift)| `backend/app/services/delivery_service.py` | `frontend/src/views/PublishingView.jsx` | `DeliveryPackage` | `test_delivery.py` | IMPLEMENTED |
| **SRC-B19** | Slide 15: Compliant "Comment FREE" lead capture | `backend/app/services/lead_service.py` | `frontend/src/views/PublishingView.jsx` | `LeadRecord` | `test_lead_service.py` | IMPLEMENTED |
| **SRC-B20** | Slide 16: YouTube + optional Instagram post service | `backend/app/adapters/instagram_adapter.py` | `frontend/src/views/PublishingView.jsx` | `PublishRecord` | `test_instagram.py` | IMPLEMENTED |
| **SRC-B21** | Slide 17: Notion + Google Drive + GitHub storage | `backend/app/adapters/storage_adapters.py` | `frontend/src/views/SettingsView.jsx` | `StorageConfig` | `test_storage.py` | IMPLEMENTED |
| **SRC-B22** | Slide 18: Tech stack specification | Architecture specs | Architecture diagram | Core Stack | System Test | IMPLEMENTED |
| **SRC-B23** | Slide 19: Cost tracking & provider pricing estimator | `backend/app/services/cost_service.py` | `frontend/src/views/SettingsView.jsx` | `CostLog` | `test_cost_service.py` | IMPLEMENTED |
| **SRC-B24** | Slide 20: 17-state deterministic state machine | `backend/app/core/state_machine.py` | `frontend/src/views/OverviewView.jsx` | `WorkflowState` | `test_state_machine.py` | IMPLEMENTED |
