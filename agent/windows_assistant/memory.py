"""
agent/windows_assistant/memory.py — Local persistent SQLite memory & rolling history (Stage 4).

Stdlib-only (`sqlite3`). Rejects secret-like keys/values (passwords, tokens, API keys)
before writing anything to disk.
"""

from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MEMORY_DB_PATH = REPO_ROOT / "data" / "assistant_memory.db"

_SECRET_KEY_RE = re.compile(
    r"(password|passwd|pwd|secret|token|api[_\s-]?key|credential|private[_\s-]?key|auth[_\s-]?key|ssn|credit[_\s-]?card|(?:^|[_\s-])pin(?:$|[_\s-]))",
    re.IGNORECASE,
)
_SECRET_VALUE_RE = re.compile(
    r"^(?:sk-[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,}|-----BEGIN )",
    re.IGNORECASE,
)


def validate_memory_entry(key: str, value: str) -> Optional[str]:
    """Returns refusal reason if key/value looks like a password, token, or secret."""
    clean_key = (key or "").strip()
    clean_val = (value or "").strip()
    if not clean_key:
        return "Memory key cannot be empty."
    if not clean_val:
        return "Memory value cannot be empty."
    if _SECRET_KEY_RE.search(clean_key):
        return f"Refused to store potential secret under key '{clean_key}'."
    if _SECRET_VALUE_RE.search(clean_val):
        return "Refused to store value that matches a secret/token pattern."
    return None


class MemoryStore:
    """Private SQLite store for user facts and rolling command history."""

    def __init__(self, db_path: Path = DEFAULT_MEMORY_DB_PATH, max_history: int = 100):
        self.db_path = Path(db_path)
        self.max_history = max(1, int(max_history))
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS facts (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    intent TEXT,
                    status TEXT NOT NULL,
                    verification_status TEXT
                )
                """
            )

    def remember(self, key: str, value: str) -> Tuple[bool, str]:
        err = validate_memory_entry(key, value)
        if err:
            return False, err
        clean_key = key.strip()
        clean_val = value.strip()
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO facts (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (clean_key, clean_val, now),
            )
        return True, f"Remembered '{clean_key}' = '{clean_val}'."

    def recall(self, key: str) -> Optional[str]:
        clean_key = (key or "").strip()
        if not clean_key:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM facts WHERE LOWER(key) = LOWER(?)",
                (clean_key,),
            ).fetchone()
        return str(row[0]) if row else None

    def list_facts(self) -> List[Tuple[str, str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT key, value, updated_at FROM facts ORDER BY LOWER(key) ASC"
            ).fetchall()
        return [(str(k), str(v), str(ts)) for k, v, ts in rows]

    def forget(self, key: str) -> bool:
        clean_key = (key or "").strip()
        if not clean_key:
            return False
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM facts WHERE LOWER(key) = LOWER(?)",
                (clean_key,),
            )
            return cur.rowcount > 0

    def clear_all(self) -> Tuple[int, int]:
        with self._connect() as conn:
            facts_n = conn.execute("DELETE FROM facts").rowcount
            hist_n = conn.execute("DELETE FROM history").rowcount
        return int(facts_n), int(hist_n)

    def record_history(
        self,
        raw_text: str,
        intent: Optional[str],
        status: str,
        verification_status: Optional[str] = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO history (timestamp, raw_text, intent, status, verification_status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (now, raw_text.strip(), intent, status, verification_status),
            )
            conn.execute(
                """
                DELETE FROM history
                WHERE id NOT IN (
                    SELECT id FROM history ORDER BY id DESC LIMIT ?
                )
                """,
                (self.max_history,),
            )

    def recent_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        n = max(1, int(limit))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT timestamp, raw_text, intent, status, verification_status
                FROM history
                ORDER BY id DESC
                LIMIT ?
                """,
                (n,),
            ).fetchall()
        return [
            {
                "timestamp": str(ts),
                "raw_text": str(txt),
                "intent": intent,
                "status": str(st),
                "verification_status": ver,
            }
            for ts, txt, intent, st, ver in rows
        ]
