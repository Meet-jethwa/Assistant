"""
agent/windows_assistant/doc_search.py — Offline SQLite FTS5 workspace document search (Stage 5).

Stdlib-only (`sqlite3` FTS5 with BM25 ranking + unicode61 tokenizer).
Strictly locked to one explicit workspace directory (refuses drive roots,
user profile roots, and '..' path traversal). Document text is passive data only.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOCS_WORKSPACE = REPO_ROOT / "workspace_docs"
DEFAULT_DOCS_DB_PATH = REPO_ROOT / "data" / "doc_index.db"
ALLOWED_DOC_EXTENSIONS = (".txt", ".md")

_SYSTEM_FORBIDDEN_NAMES = {"windows", "users", "program files", "program files (x86)", "system32"}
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


def validate_workspace_dir(workspace_dir: Path | str) -> Path:
    """Validates that the search root is a narrow workspace directory (never root/home/traversal)."""
    raw = str(workspace_dir or "").strip()
    if not raw:
        raise ValueError("Workspace directory path cannot be empty.")
    if ".." in Path(raw).parts:
        raise ValueError(f"Refused path containing '..' traversal: {raw}")

    resolved = Path(raw).resolve()
    if resolved == resolved.parent:
        raise ValueError(f"Refused filesystem root as document workspace: {resolved}")
    if resolved == Path.home().resolve():
        raise ValueError(f"Refused entire user home folder as document workspace: {resolved}")
    if len(resolved.parts) <= 2 and resolved.name.lower() in _SYSTEM_FORBIDDEN_NAMES:
        raise ValueError(f"Refused system folder as document workspace: {resolved}")
    return resolved


def _safe_fts_query(raw_query: str) -> str:
    tokens = _QUERY_TOKEN_RE.findall(raw_query or "")
    if not tokens:
        return ""
    return " ".join(f'"{tok}"' for tok in tokens)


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
        """Incrementally indexes .txt and .md files inside workspace_dir."""
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        disk_files: Dict[str, Path] = {}
        for p in sorted(self.workspace_dir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in ALLOWED_DOC_EXTENSIONS:
                continue
            resolved = p.resolve()
            if not resolved.is_relative_to(self.workspace_dir):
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
                st = resolved.stat()
                sig = (int(st.st_mtime_ns), int(st.st_size))
                if existing.get(rel) == sig:
                    unchanged += 1
                    continue

                body = resolved.read_text(encoding="utf-8", errors="replace")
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
            rows = conn.execute(
                """
                SELECT rel_path,
                       bm25(docs_fts) AS rank,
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
            hits.append(
                SearchHit(
                    rel_path=rel_str,
                    full_path=str((self.workspace_dir / rel_str).resolve()),
                    score=float(rank),
                    snippet=" ".join(str(snip or "").split()),
                )
            )
        return hits
