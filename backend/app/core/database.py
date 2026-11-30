"""Database and In-Memory / SQLite Repository

Provides persistent and testable storage for all automation entities:
Topics, Sources, Claims, Scripts, Presenter Profiles, Renders,
Approvals, QC Reports, Publishing Records, and Audit Logs.
"""

from typing import Dict, List, Optional, Any
import json
import os
import aiosqlite
from datetime import datetime
from backend.app.core.config import settings

DB_FILE = "automation_studio.db"


class StorageRepository:
    """Async repository providing unified CRUD storage."""

    def __init__(self, db_path: str = DB_FILE):
        self.db_path = db_path
        self._memory_store: Dict[str, Dict[str, Any]] = {
            "topics": {},
            "sources": {},
            "claims": {},
            "scripts": {},
            "presenter_profile": {},
            "video_plans": {},
            "renders": {},
            "qc_reports": {},
            "approvals": {},
            "publish_records": {},
            "analytics": {},
            "leads": {},
            "audit_logs": [],
            "settings": {}
        }

    async def init_db(self):
        """Initializes database schema."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS kv_store (
                    collection TEXT,
                    key TEXT,
                    value TEXT,
                    updated_at TEXT,
                    PRIMARY KEY (collection, key)
                )
            """)
            await db.commit()

    async def put(self, collection: str, key: str, data: Dict[str, Any]):
        self._memory_store.setdefault(collection, {})[key] = data
        try:
            val = json.dumps(data)
            now = datetime.utcnow().isoformat()
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    "INSERT OR REPLACE INTO kv_store (collection, key, value, updated_at) VALUES (?, ?, ?, ?)",
                    (collection, key, val, now)
                )
                await db.commit()
        except Exception:
            pass  # Memory store will preserve it

    async def get(self, collection: str, key: str) -> Optional[Dict[str, Any]]:
        if collection in self._memory_store and key in self._memory_store[collection]:
            return self._memory_store[collection][key]
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute("SELECT value FROM kv_store WHERE collection = ? AND key = ?", (collection, key)) as cur:
                    row = await cur.fetchone()
                    if row:
                        val = json.loads(row[0])
                        self._memory_store.setdefault(collection, {})[key] = val
                        return val
        except Exception:
            pass
        return None

    async def list_all(self, collection: str) -> List[Dict[str, Any]]:
        # Load from disk if available
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute("SELECT key, value FROM kv_store WHERE collection = ?", (collection,)) as cur:
                    rows = await cur.fetchall()
                    for k, v in rows:
                        self._memory_store.setdefault(collection, {})[k] = json.loads(v)
        except Exception:
            pass
        return list(self._memory_store.get(collection, {}).values())

    async def log_audit(self, actor: str, action: str, details: Dict[str, Any]):
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "actor": actor,
            "action": action,
            "details": details
        }
        self._memory_store["audit_logs"].append(entry)
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    "INSERT INTO kv_store (collection, key, value, updated_at) VALUES (?, ?, ?, ?)",
                    ("audit_logs", str(len(self._memory_store["audit_logs"])), json.dumps(entry), entry["timestamp"])
                )
                await db.commit()
        except Exception:
            pass


repo = StorageRepository()
