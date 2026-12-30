"""
agent/windows_assistant/doc_search.py — Offline SQLite FTS5 workspace document search (Stage 5).

Stdlib-only (`sqlite3` FTS5 with BM25 ranking + unicode61 tokenizer).
Strictly locked to one explicit workspace directory (refuses drive roots,
user profile roots, and '..' path traversal). Document text is passive data only.
"""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import sqlite3
import stat
from typing import Dict, List, Optional, Tuple

from agent.windows_assistant.taint import Integrity, TaintedValue, untrusted_text

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCS_WORKSPACE = REPO_ROOT / "workspace_docs"
DEFAULT_DOCS_DB_PATH = REPO_ROOT / "data" / "doc_index.db"
ALLOWED_DOC_EXTENSIONS = (".txt", ".md")
MAX_QUERY_LEN = 256
MAX_DOC_FILE_BYTES = 5 * 1024 * 1024
FILE_ATTRIBUTE_REPARSE_POINT = 0x0400

_SYSTEM_FORBIDDEN_NAMES = {"windows", "users", "program files", "program files (x86)", "system32"}
_WINDOWS_RESERVED_STEMS = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
_QUERY_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


@dataclass(frozen=True)
class IndexSummary:
    workspace: str
    indexed: int
    updated: int
    unchanged: int
    removed: int
    total: int


@dataclass(frozen=True)
class SearchHit:
    rel_path: str
    full_path: str
    score: float
    snippet: str
    integrity: Integrity = Integrity.UNTRUSTED

    def as_tainted_snippet(self) -> TaintedValue:
        """Returns snippet tagged UNTRUSTED for CaMeL/FIDES data-flow checks."""
        return untrusted_text(self.snippet, source=f"doc_search:{self.rel_path}")


def _reject_ads_and_reserved(raw_path: str) -> None:
    """Rejects NTFS alternate data streams (':' after drive prefix) and Windows reserved device names."""
    if "\x00" in raw_path:
        raise ValueError("Refused path containing null byte.")
    tail = _DRIVE_PREFIX_RE.sub("", raw_path, count=1)
    if ":" in tail:
        raise ValueError(f"Refused path containing alternate data stream syntax: {raw_path}")
    for part in re.split(r"[\\/]+", tail):
        if not part:
            continue
        stem = part.rstrip(" .").split(".", 1)[0].upper()
        if stem in _WINDOWS_RESERVED_STEMS:
            raise ValueError(f"Refused Windows reserved device name '{part}' in path: {raw_path}")


def _is_link_or_reparse(path: Path) -> bool:
    """Checks symlinks, Windows junctions, and FILE_ATTRIBUTE_REPARSE_POINT via lstat."""
    is_junc = getattr(os.path, "isjunction", None)
    if callable(is_junc):
        try:
            if is_junc(path):
                return True
        except OSError:
            return True
    try:
        st = os.lstat(path)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def _assert_safe_segments(root: Path, target: Path) -> Path:
    """Verifies every segment from root to target is non-reparse, exists, and stays inside root."""
    rel = target.relative_to(root)
    cur = root
    for part in rel.parts:
        _reject_ads_and_reserved(part)
        cur = cur / part
        if _is_link_or_reparse(cur):
            raise ValueError(f"Refused symlink/junction/reparse segment: {cur}")
    try:
        resolved = target.resolve(strict=True)
    except FileNotFoundError as e:
        raise ValueError(f"Document path disappeared before access: {target}") from e
    if not resolved.is_relative_to(root):
        raise ValueError(f"Refused path escaping workspace root: {target}")
    return resolved


def validate_workspace_dir(workspace_dir: Path | str) -> Path:
    """Validates that the search root is a narrow workspace directory (never root/home/traversal/ADS/reserved)."""
    raw = str(workspace_dir or "").strip()
    if not raw:
        raise ValueError("Workspace directory path cannot be empty.")
    _reject_ads_and_reserved(raw)
    if ".." in Path(raw).parts or ".." in re.split(r"[\\/]+", raw):
        raise ValueError(f"Refused path containing '..' traversal: {raw}")

    p = Path(raw)
    if p.exists() and _is_link_or_reparse(p):
        raise ValueError(f"Refused symlink/junction/reparse workspace root: {raw}")

    resolved = p.resolve(strict=False)
    if resolved == resolved.parent:
        raise ValueError(f"Refused filesystem root as document workspace: {resolved}")
    if resolved == Path.home().resolve():
        raise ValueError(f"Refused entire user home folder as document workspace: {resolved}")
    if len(resolved.parts) <= 2 and resolved.name.lower() in _SYSTEM_FORBIDDEN_NAMES:
        raise ValueError(f"Refused system folder as document workspace: {resolved}")
    return resolved


def _safe_fts_query(raw_query: str) -> str:
    tokens = _QUERY_TOKEN_RE.findall((raw_query or "")[:MAX_QUERY_LEN])
    if not tokens:
        return ""
    return " ".join('"' + tok.replace('"', '""') + '"' for tok in tokens)


def _supports_weighted_bm25(conn: sqlite3.Connection) -> bool:
    """Confirms docs_fts has exact 2 indexed columns (rel_path, content) with neither UNINDEXED."""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='docs_fts'"
    ).fetchone()
    if not row or not row[0]:
        return False
    ddl = str(row[0]).lower()
    if "unindexed" in ddl:
        return False
    cols = conn.execute("PRAGMA table_info(docs_fts)").fetchall()
    return [str(c[1]).lower() for c in cols] == ["rel_path", "content"]


class DocSearchIndex:
    """Workspace-locked offline SQLite FTS5 search index for .txt and .md files."""

    def __init__(
        self,
        workspace_dir: Path | str = DEFAULT_DOCS_WORKSPACE,
        db_path: Path | str = DEFAULT_DOCS_DB_PATH,
    ):
        self.workspace_dir = validate_workspace_dir(workspace_dir)
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS docs_meta (
                    rel_path TEXT PRIMARY KEY,
                    mtime_ns INTEGER NOT NULL,
                    size INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts
                USING fts5(rel_path, content, tokenize='unicode61')
                """
            )

    def index_docs(self) -> IndexSummary:
        """Incrementally indexes .txt and .md files inside workspace_dir (no symlink/junction escapes)."""
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        if _is_link_or_reparse(self.workspace_dir):
            raise ValueError(f"Refused symlink/junction/reparse workspace root: {self.workspace_dir}")
        disk_files: Dict[str, Path] = {}
        for root_str, dirnames, filenames in os.walk(self.workspace_dir, followlinks=False):
            root_path = Path(root_str)
            # Prune symlink/junction/reparse/reserved subdirectories before descending.
            safe_dirs: List[str] = []
            for d in sorted(dirnames):
                try:
                    _reject_ads_and_reserved(d)
                except ValueError:
                    continue
                cand_dir = root_path / d
                if _is_link_or_reparse(cand_dir):
                    continue
                safe_dirs.append(d)
            dirnames[:] = safe_dirs

            for fname in sorted(filenames):
                p = root_path / fname
                if p.suffix.lower() not in ALLOWED_DOC_EXTENSIONS:
                    continue
                try:
                    resolved = _assert_safe_segments(self.workspace_dir, p)
                    if not resolved.is_file():
                        continue
                except ValueError:
                    continue
                rel = resolved.relative_to(self.workspace_dir).as_posix()
                disk_files[rel] = resolved

        indexed = updated = unchanged = removed = 0
        with self._connect() as conn:
            existing: Dict[str, Tuple[int, int]] = {
                str(r): (int(m), int(s))
                for r, m, s in conn.execute("SELECT rel_path, mtime_ns, size FROM docs_meta").fetchall()
            }

            for old_rel in set(existing) - set(disk_files):
                conn.execute("DELETE FROM docs_meta WHERE rel_path = ?", (old_rel,))
                conn.execute("DELETE FROM docs_fts WHERE rel_path = ?", (old_rel,))
                removed += 1

            for rel, resolved in disk_files.items():
                try:
                    st = resolved.stat()
                except OSError:
                    continue
                if int(st.st_size) > MAX_DOC_FILE_BYTES:
                    continue
                sig = (int(st.st_mtime_ns), int(st.st_size))
                if existing.get(rel) == sig:
                    unchanged += 1
                    continue

                try:
                    body = resolved.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if rel in existing:
                    conn.execute("DELETE FROM docs_fts WHERE rel_path = ?", (rel,))
                    updated += 1
                else:
                    indexed += 1

                conn.execute(
                    """
                    INSERT INTO docs_meta (rel_path, mtime_ns, size)
                    VALUES (?, ?, ?)
                    ON CONFLICT(rel_path) DO UPDATE SET
                        mtime_ns = excluded.mtime_ns,
                        size = excluded.size
                    """,
                    (rel, sig[0], sig[1]),
                )
                conn.execute("INSERT INTO docs_fts (rel_path, content) VALUES (?, ?)", (rel, body))

            total_row = conn.execute("SELECT COUNT(*) FROM docs_meta").fetchone()
            total = int(total_row[0]) if total_row else 0

        return IndexSummary(
            workspace=str(self.workspace_dir),
            indexed=indexed,
            updated=updated,
            unchanged=unchanged,
            removed=removed,
            total=total,
        )

    def count_indexed(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM docs_meta").fetchone()
        return int(row[0]) if row else 0

    def search(self, raw_query: str, limit: int = 5) -> List[SearchHit]:
        """Searches indexed docs using BM25 ranking and returns passive snippets."""
        fts_query = _safe_fts_query(raw_query)
        if not fts_query:
            return []
        max_n = max(1, min(50, int(limit)))
        with self._connect() as conn:
            bm25_expr = "bm25(docs_fts, 10.0, 1.0)" if _supports_weighted_bm25(conn) else "bm25(docs_fts)"
            rows = conn.execute(
                f"""
                SELECT rel_path,
                       {bm25_expr} AS rank,
                       snippet(docs_fts, 1, '[', ']', '...', 12) AS snip
                FROM docs_fts
                WHERE docs_fts MATCH ?
                ORDER BY rank ASC
                LIMIT ?
                """,
                (fts_query, max_n),
            ).fetchall()

        hits: List[SearchHit] = []
        for rel_path, rank, snip in rows:
            rel_str = str(rel_path)
            try:
                cand = self.workspace_dir / rel_str
                resolved = _assert_safe_segments(self.workspace_dir, cand)
            except ValueError:
                continue
            hits.append(
                SearchHit(
                    rel_path=rel_str,
                    full_path=str(resolved),
                    score=float(rank),
                    snippet=" ".join(str(snip or "").split()),
                    integrity=Integrity.UNTRUSTED,
                )
            )
        return hits
