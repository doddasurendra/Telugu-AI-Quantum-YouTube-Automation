# System Architecture & State Machine
**Telugu AI & Quantum YouTube Automation Studio**

```mermaid
stateDiagram-v2
    [*] --> PENDING_RESEARCH
    PENDING_RESEARCH --> TOPICS_READY: Stage 0 Morning Scout
    TOPICS_READY --> TOPIC_SELECTED: Gate 1 Topic Selection (Human / Auto)
    TOPIC_SELECTED --> SCRIPT_DRAFT: Stage 1 Deep Research
    SCRIPT_DRAFT --> SCRIPT_REVIEW: Stage 2 Draft Script
    SCRIPT_REVIEW --> SCRIPT_APPROVED: Gate 2 Script Lock & Version
    SCRIPT_APPROVED --> AVATAR_RENDERING: Job 2 Presenter Setup
    AVATAR_RENDERING --> AVATAR_REVIEW: Calibration Sample
    AVATAR_REVIEW --> VIDEO_RENDERING: Slide 7 Calibration PASS
    VIDEO_RENDERING --> QC_PASSED: Automated QC Check
    VIDEO_RENDERING --> QC_BLOCKED: QC Failure Detected
    QC_BLOCKED --> VIDEO_RENDERING: Re-render Fix
    QC_PASSED --> FINAL_REVIEW: Gate 3 Preview & Hash Lock
    FINAL_REVIEW --> APPROVED_TO_PUBLISH: Gate 3 Human Approval
    APPROVED_TO_PUBLISH --> UPLOADING: Resumable YouTube Upload
    UPLOADING --> PUBLISHED: Private / Unlisted Test Upload
    PUBLISHED --> ARCHIVED: Google Drive Archive
    ARCHIVED --> [*]
```

## The 4 Connected Jobs
1. **Job 1: BRAIN** — Daily trend scout (Asia/Kolkata), 4 story lenses, fact checking & claim ledger, natural spoken Telugu script generation.
2. **Job 2: FACE + VOICE** — Authorized creator presenter profile, Looks 1–5 presets, Telugu cloned voice, 1-time calibration check.
3. **Job 3: FACTORY** — Video-as-code JSON plan engine, 34 reusable visual components, spring easing motion rules, -18dB audio ducking, EBU R128 loudness check.
4. **Job 4: DELIVERY** — Project short code (`ASTRA-2026-001`), 3 delivery assets (Description, Pinned Comment, Free Notion Guide), compliant "Comment FREE" lead capture, YouTube Data API v3 upload.
