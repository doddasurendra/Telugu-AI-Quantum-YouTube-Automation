# Operations & Maintenance Guide

## 1. Quick Start Local Setup
1. Clone the repository:
   ```bash
   git clone https://github.com/doddasurendra/Telugu-AI-Quantum-YouTube-Automation.git
   cd Telugu-AI-Quantum-YouTube-Automation
   ```
2. Set up Python environment:
   ```bash
   pip install -r backend/requirements.txt
   ```
3. Run the automated tests:
   ```bash
   $env:PYTHONPATH = "."
   python -m pytest backend/tests -v
   ```
4. Start the Backend API:
   ```bash
   python -m uvicorn backend.app.main:app --port 8000 --reload
   ```
5. Launch the Dashboard:
   - Simply open `frontend/dashboard.html` in any browser!

## 2. Managing Pipeline Runs & Human Gates
- **To pause the daily run:** Open `Settings` tab or set `DAILY_RUN_ENABLED=false` in `.env`.
- **To retry a failed stage:** Navigate to the failed entity in `Approval Center` and click `Retry Stage`.
- **To rotate API keys:** Update `.env` and restart the backend service.
- **To delete authorized avatar/voice data:** Click `Revoke Consent & Wipe Media` in `Avatar & Voice Settings` tab.
