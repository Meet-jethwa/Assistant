"""
agent/windows_assistant/memory.py — Local persistent SQLite memory & rolling history (Stage 4).

Stdlib-only (`sqlite3`). Rejects secret-like keys/values (passwords, tokens, API keys)
before writing anything to disk.
"""

from datetime import datetime, timezone
import math
from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from agent.windows_assistant.taint import require_trusted

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MEMORY_DB_PATH = REPO_ROOT / "data" / "assistant_memory.db"
MAX_MEMORY_KEY_LEN = 128
MAX_MEMORY_VALUE_LEN = 1024

_SECRET_KEY_RE = re.compile(
    r"(password|passwd|pwd|secret|token|api[_\s-]?key|credential|private[_\s-]?key|auth[_\s-]?key|"
    r"ssn|credit[_\s-]?card|otp|cvv|aadhaar|rrn|mynumber|(?:^|[_\s-])pin(?:$|[_\s-]))",
    re.IGNORECASE,
)
_EXEMPT_NUMERIC_KEY_RE = re.compile(
    r"(phone|mobile|tel|timestamp|epoch|time[_\s-]?ms|date|created[_\s-]?at|updated[_\s-]?at)",
    re.IGNORECASE,
)
_SECRET_VALUE_RE = re.compile(
    r"(?:sk-[A-Za-z0-9]{12,}|gh[opusr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{20,}|-----BEGIN )",
    re.IGNORECASE,
)
_ID_DIGITS_RE = re.compile(r"\b\d{12,}\b")
_EPOCH_MS_RE = re.compile(r"^1[5-9]\d{11}$")
_PHONE_LIKE_RE = re.compile(r"^\+?\d{10,13}$")
_TOKEN_CANDIDATE_RE = re.compile(r"\b[A-Za-z0-9+/=_-]{24,}\b")


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    counts: Dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    n = float(len(s))
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def _is_high_entropy_secret(token: str) -> bool:
    if len(token) < 24 or "/" in token or "\\" in token:
        return False
    has_lower = any("a" <= c <= "z" for c in token)
    has_upper = any("A" <= c <= "Z" for c in token)
    has_digit = any("0" <= c <= "9" for c in token)
    if sum((has_lower, has_upper, has_digit)) < 3:
        return False
    return _shannon_entropy(token) >= 3.8


def _looks_like_sensitive_id(text: str, key: str = "") -> bool:
    if key and _EXEMPT_NUMERIC_KEY_RE.search(key):
        return False
    stripped = text.strip()
    if _EPOCH_MS_RE.match(stripped):
        return False
    if key and _PHONE_LIKE_RE.match(stripped) and len(stripped.lstrip("+")) == 10:
        return False
    for m in _ID_DIGITS_RE.finditer(stripped):
        digits = m.group(0)
        if _EPOCH_MS_RE.match(digits):
            continue
        return True
    return False


def redact_secrets(text: str) -> str:
    """Masks known secret prefixes, high-entropy tokens, and 12+ digit ID strings for logs."""
    raw = str(text or "")
    if not raw:
        return ""
    masked = _SECRET_VALUE_RE.sub("[REDACTED_SECRET]", raw)

    def _mask_token(match: re.Match) -> str:
        tok = match.group(0)
        return "[REDACTED_TOKEN]" if _is_high_entropy_secret(tok) else tok

    masked = _TOKEN_CANDIDATE_RE.sub(_mask_token, masked)

    def _mask_id(match: re.Match) -> str:
        digits = match.group(0)
        if _EPOCH_MS_RE.match(digits):
            return digits
        return "[REDACTED_ID]"

    return _ID_DIGITS_RE.sub(_mask_id, masked)


def validate_memory_entry(key: str, value: str) -> Optional[str]:
    """Returns refusal reason if key/value looks like a password, token, ID, or secret."""
    clean_key = (key or "").strip()
    clean_val = (value or "").strip()
    if not clean_key:
        return "Memory key cannot be empty."
    if not clean_val:
        return "Memory value cannot be empty."
    if len(clean_key) > MAX_MEMORY_KEY_LEN:
        return f"Memory key exceeds {MAX_MEMORY_KEY_LEN} characters."
    if len(clean_val) > MAX_MEMORY_VALUE_LEN:
        return f"Memory value exceeds {MAX_MEMORY_VALUE_LEN} characters."
    if _SECRET_KEY_RE.search(clean_key):
        return f"Refused to store potential secret under key '{clean_key}'."
    if _SECRET_VALUE_RE.search(clean_val):
        return "Refused to store value that matches a secret/token pattern."
    if any(_is_high_entropy_secret(tok) for tok in _TOKEN_CANDIDATE_RE.findall(clean_val)):
        return "Refused to store value containing a high-entropy secret-like token."
    if _looks_like_sensitive_id(clean_val, key=clean_key):
        return "Refused to store value matching a sensitive 12+ digit ID pattern."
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

    def remember(self, key: Any, value: Any) -> Tuple[bool, str]:
        try:
            raw_key = str(require_trusted(key, "memory.remember:key"))
            raw_val = str(require_trusted(value, "memory.remember:value"))
        except ValueError as e:
            return False, str(e)
        err = validate_memory_entry(raw_key, raw_val)
        if err:
            return False, err
        clean_key = raw_key.strip()
        clean_val = raw_val.strip()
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
                (now, redact_secrets(raw_text.strip()), intent, status, verification_status),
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
