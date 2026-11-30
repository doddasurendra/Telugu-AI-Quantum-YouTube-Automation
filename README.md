# ⚛️ Telugu AI & Quantum YouTube Automation Studio
**Production-Grade Daily Automated Content Engine for @SurendraDodda-r9y**

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com)
[![YouTube Channel](https://img.shields.io/badge/YouTube-@SurendraDodda--r9y-red.svg)](https://www.youtube.com/@SurendraDodda-r9y)
[![Cadence](https://img.shields.io/badge/Cadence-1%20Video%20%2F%20Day-green.svg)]()
[![Email Approval](https://img.shields.io/badge/Approvals-sdodda073%40gmail.com-blue.svg)]()

---

## 🎯 Target Channel & Core Workflow
Specifically configured for YouTube channel **[@SurendraDodda-r9y](https://www.youtube.com/@SurendraDodda-r9y)** with direct email review loops to **`sdodda073@gmail.com`**:

1. **Every 1 Day (07:00 AM IST):** The system scouts trending AI & Quantum topics and emails **3 candidate topics** to `sdodda073@gmail.com`.
2. **1-Click Topic Selection:** You pick any topic directly from your inbox via secure 1-click links (or the studio dashboard).
3. **Automated Production:**
   - Researches facts against primary papers (arXiv, IEEE, IBM Quantum) and logs atomic claims.
   - Drafts spoken Telugu narration with English on-screen visual text.
   - Generates the presenter scenes using your authorized avatar looks (Look 1 to 5) and cloned voice.
   - Video Factory renders Remotion/FFmpeg scene pipeline with 34 visual parts and spring easing motion.
   - Automated QC checks (-14.1 LUFS loudness, 0 black frames, STT transcript match).
4. **Final Email Review & 1-Click Upload:**
   - The final video preview, duration, SHA-256 hash, and QC report are emailed to `sdodda073@gmail.com`.
   - Clicking **"APPROVE & UPLOAD TO YOUTUBE NOW"** immediately uploads the video to **`@SurendraDodda-r9y`** (in safe `private`/`unlisted` mode).
5. **Google Drive Archiving:**
   - Each approved package is automatically saved into your dedicated Google Drive folder:  
     `YouTube_Telugu_Automation_SurendraDodda/{Project_Code}/`  
     Contains: 1080p MP4 video, Telugu SRT, English SRT, thumbnail, metadata JSON, and QC report.

---

## 🏗️ Architecture & Approval Gates

```mermaid
stateDiagram-v2
    [*] --> PENDING_RESEARCH
    PENDING_RESEARCH --> TOPICS_READY: Stage 0 Morning Scout
    TOPICS_READY --> TOPIC_SELECTED: Email Pick (sdodda073@gmail.com)
    TOPIC_SELECTED --> SCRIPT_DRAFT: Stage 1 Deep Research
    SCRIPT_DRAFT --> SCRIPT_REVIEW: Stage 2 Draft Script
    SCRIPT_REVIEW --> SCRIPT_APPROVED: Gate 2 Script Lock & Version
    SCRIPT_APPROVED --> AVATAR_RENDERING: Job 2 Presenter Setup
    AVATAR_RENDERING --> AVATAR_REVIEW: Calibration Sample Check
    AVATAR_REVIEW --> VIDEO_RENDERING: Slide 7 Calibration PASS
    VIDEO_RENDERING --> QC_PASSED: Automated QC Check
    VIDEO_RENDERING --> QC_BLOCKED: QC Failure Detected
    QC_BLOCKED --> VIDEO_RENDERING: Re-render Fix
    QC_PASSED --> FINAL_REVIEW: Review Email Sent to sdodda073@gmail.com
    FINAL_REVIEW --> APPROVED_TO_PUBLISH: 1-Click Email Approval
    APPROVED_TO_PUBLISH --> UPLOADING: Resumable Upload (@SurendraDodda-r9y)
    UPLOADING --> PUBLISHED: YouTube Upload Complete
    PUBLISHED --> ARCHIVED: Saved to Google Drive Folder
    ARCHIVED --> [*]
```

---

## 📂 Repository Structure

```
Telugu-AI-Quantum-YouTube-Automation/
├── backend/
│   ├── app/
│   │   ├── adapters/        # YouTube API v3 (@SurendraDodda-r9y), Avatar, LLM, Storage
│   │   ├── api/             # Topic, Script, Video, Email Actions, Publishing routes
│   │   ├── core/            # Config, 17-State Machine, SQLite/DB repository
│   │   ├── models/          # Schemas (Topic, Claim, Script, QCReport, LeadRecord)
│   │   └── services/        # Brain, Research, Script, FaceVoice, Factory, Delivery, Email, Drive, Scheduler
│   ├── tests/               # Pytest suite (12 tests, 100% passing)
│   └── requirements.txt
├── frontend/
│   ├── dashboard.html       # Zero-dependency complete 10-tab interactive studio
│   ├── package.json         # React / Vite project configuration
│   └── src/                 # React UI source
├── scripts/
│   └── authenticate_youtube.py # Guided OAuth2 script for @SurendraDodda-r9y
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
All 12 unit and integration tests execute and pass:
- ✅ `test_action_token_generation_and_verification`: Secure 1-click email action tokens.
- ✅ `test_send_daily_topics_email_dispatch`: Delivery to `sdodda073@gmail.com`.
- ✅ `test_send_final_video_approval_email`: Review link and YouTube upload trigger.
- ✅ `test_drive_archive_package`: Folder creation and multi-asset archiving.
- ✅ `test_full_automation_e2e_pipeline`: Full end-to-end cycle targeting `@SurendraDodda-r9y`.
- ✅ `test_sample_plan_execution`: Remotion plan parsing, pacing, and 64-char SHA-256 hash.
- ✅ `test_topic_scoring_formula`: Verified 6-factor mathematical scoring weights.

### 2. Connect Your YouTube Channel (@SurendraDodda-r9y)
Run the guided OAuth2 helper:
```bash
python scripts/authenticate_youtube.py
```
Add the generated `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN` to your `.env` file.

### 3. Start the Backend API
```bash
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive API docs at: `http://localhost:8000/docs`

### 4. Open the Studio Dashboard
Simply double-click or open `frontend/dashboard.html` in your web browser!
