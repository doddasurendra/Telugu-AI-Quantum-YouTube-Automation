"""DISABLED pre-M1 "full automation" runner.

The previous version of this script auto-approved every human gate (topic,
script, avatar calibration with a fabricated 97.2% lip-sync score, final
video) and then attempted an upload. That violates the mandatory approval
gates in the specification (Parts A, B11, D5), so it no longer runs.

Use instead:
    python -m uvicorn backend.app.main:app --port 8500     # start the API
    curl http://localhost:8500/health                       # honest status

The end-to-end flow with real human approvals is delivered milestone by
milestone; see docs/AUDIT.md for the plan.
"""

import sys

if __name__ == "__main__":
    print(__doc__)
    sys.exit(2)
