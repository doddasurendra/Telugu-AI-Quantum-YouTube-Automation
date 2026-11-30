# ⚛️ Telugu AI & Quantum YouTube Automation Studio
**Production-Grade Daily Automated Content Engine for AI, Quantum & Emerging Technologies**

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 🎯 System Overview
A reliable daily content-production system that discovers current AI and quantum-technology developments, researches and verifies facts, drafts natural Telugu spoken scripts with English technical on-screen text, generates presenter scenes with authorized voice and photo looks, runs automated Quality Control (QC), obtains creator approvals at 3 mandatory checkpoints, and publishes approved videos to YouTube via the official YouTube Data API v3.

Built around **4 Connected Jobs** and a **17-State Deterministic State Machine**:
1. **🧠 Job 1: BRAIN** — Morning trend scout (07:00 AM IST), 4 story lenses, fact checking & claim ledger, natural spoken Telugu script generation.
2. **👤 Job 2: FACE + VOICE** — Authorized presenter profile with Look 1 through 5 presets, Telugu cloned voice, and 1-time Calibration sample check.
3. **🏭 Job 3: FACTORY** — Video-from-code JSON plan engine, 34 reusable visual components, spring easing motion rules, -18dB audio ducking, EBU R128 loudness check.
4. **📦 Job 4: DELIVERY** — Project short code (`ASTRA-2026-001`), 3 delivery assets (Description, Pinned Comment, Free Notion Guide), compliant "Comment FREE" lead capture, YouTube Data API v3 upload.

---

## 🏗️ Architecture & Approval Gates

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

---

## 📂 Repository Structure

```
Telugu-AI-Quantum-YouTube-Automation/
├── backend/
│   ├── app/
│   │   ├── adapters/        # YouTube API v3, HeyGen/Voice, LLM, Storage adapters
│   │   ├── api/             # Topic, Script, Avatar, Video, Publishing, System routes
│   │   ├── core/            # Config, State Machine (17 states), Database
│   │   ├── models/          # Schemas (Pydantic domain models)
│   │   └── services/        # Brain, Research, Script, FaceVoice, Factory, Delivery
│   ├── tests/               # Pytest suite (State Machine, Brain, Plan, E2E)
│   └── requirements.txt
├── frontend/
│   ├── dashboard.html       # Zero-dependency complete 10-tab interactive studio
│   ├── package.json         # React / Vite project configuration
│   └── src/                 # React UI source
├── video_factory/
│   ├── components/          # 34 Reusable visual components manifest
│   ├── render_engine/       # Plan executor & motion rules
│   └── sample_plans/        # ASTRA sample 15-second plan file
├── skills/                  # Claude Code skill instruction files
│   ├── research_helper.md
│   ├── telugu_script_writer.md
│   ├── qc_checker.md
│   └── publishing_packager.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SOURCE_INVENTORY.md   # Complete verbatim prompt & 20-slide inventory
│   ├── TRACEABILITY_MATRIX.md# Full requirement-to-code traceability
│   ├── OPERATIONS_GUIDE.md
│   └── COST_ESTIMATES.md
├── .env.example
├── .gitignore
└── README.md
```

---

## ⚡ Quick Start & Verification

### 1. Run Automated Test Suite
```bash
cd Telugu-AI-Quantum-YouTube-Automation
$env:PYTHONPATH = "."
python -m pytest backend/tests -v
```
All 8 unit and end-to-end integration tests execute and pass:
- `test_topic_scoring_formula`: Verified 6-component scoring formula.
- `test_generate_shortlist_has_three_topics`: Verified 3 distinct topic generation.
- `test_full_automation_e2e_pipeline`: Verified complete pipeline across all 4 jobs.
- `test_sample_plan_execution`: Verified JSON plan parsing and rendering.
- `test_script_generation_and_lock`: Verified Telugu script generation and locking.
- `test_state_machine`: Verified 17-state deterministic state machine.

### 2. Start the Backend API
```bash
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive Swagger docs available at: `http://localhost:8000/docs`

### 3. Open the Production Studio Dashboard
Simply double-click or open `frontend/dashboard.html` in your web browser!

---

## 🔒 Security & Policy Compliance
- **Safety Default:** YouTube uploads default to `private` or `unlisted` test modes.
- **Human Gates:** Cannot advance from Topic to Production, or from Script to Video Render, or from Render to YouTube Upload without explicit approval.
- **Lead Capture:** The "Comment FREE" giveaway workflow operates strictly via public comment pinned links, complying with YouTube anti-spam and privacy policies.
- **Secrets Management:** No API keys, credentials, or private media are committed.
