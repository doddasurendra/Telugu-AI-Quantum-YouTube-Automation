"""Test environment: isolated secrets and a throwaway database.

Must run before `backend.app.core.config` is imported (pytest loads conftest
first), so Settings picks these values up.
"""

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="studio-tests-")
os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-0123456789abcdef-XYZ")
os.environ.setdefault("STUDIO_ADMIN_TOKEN", "test-admin-token")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TMP, 'test.db').replace(os.sep, '/')}"
os.environ.setdefault("LOG_JSON", "true")
