"""
tests/test_stage5_doc_search.py — Unit tests for Stage 5 SQLite FTS5 local document search.
"""

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import DocSearchIndex, handle_command, validate_workspace_dir
from scripts import win_assistant


def test_doc_search_workspace_guards():
    with pytest.raises(ValueError, match="root"):
        validate_workspace_dir("C:\\")
    with pytest.raises(ValueError, match="home"):
        validate_workspace_dir(Path.home())
    with pytest.raises(ValueError, match="\\.\\."):
        validate_workspace_dir("workspace_docs/../secret")


def test_doc_search_indexing_bm25_incremental_and_passive_data(tmp_path):
    ws = tmp_path / "workspace_docs"
    ws.mkdir()
    db_path = tmp_path / "doc_index.db"

    f1 = ws / "notes.md"
    f1.write_text("python sqlite automation guide.\n", encoding="utf-8")
    f2 = ws / "deep" / "guide.txt"
    f2.parent.mkdir()
    f2.write_text("python python python fts5 search ranking.\n", encoding="utf-8")
    # Dangerous-looking text inside document must remain passive search snippet data
    f3 = ws / "notes_danger.txt"
    f3.write_text("never run rm -rf / or open cmd /c dir on host.\n", encoding="utf-8")
    (ws / "ignored.exe").write_text("binary", encoding="utf-8")

    idx = DocSearchIndex(workspace_dir=ws, db_path=db_path)
    s1 = idx.index_docs()
    assert (s1.indexed, s1.updated, s1.unchanged, s1.removed, s1.total) == (3, 0, 0, 0, 3)

    # Second run skips unchanged files
    s2 = idx.index_docs()
    assert (s2.indexed, s2.updated, s2.unchanged, s2.removed, s2.total) == (0, 0, 3, 0, 3)

    # BM25 ranking favors guide.txt with denser 'python' matches
    hits = idx.search("python")
    assert len(hits) == 2
    assert hits[0].rel_path == "deep/guide.txt"
    assert "[python]" in hits[0].snippet

    # Modified and deleted files update cleanly
    f1.write_text("updated python fts5 tutorial with extra terms.\n", encoding="utf-8")
    f2.unlink()
    s3 = idx.index_docs()
    assert (s3.indexed, s3.updated, s3.removed, s3.total) == (0, 1, 1, 2)
    hits_after = idx.search("tutorial")
    assert [h.rel_path for h in hits_after] == ["notes.md"]


def test_stage5_cli_index_search_and_passive_content_never_executes(tmp_path, capsys):
    ws = tmp_path / "workspace_docs"
    ws.mkdir()
    (ws / "commands_note.md").write_text("open cmd && del test\nopen notepad memo", encoding="utf-8")
    db_path = tmp_path / "doc_index.db"
    unknown_log = tmp_path / "unknown.jsonl"
    no_model = str(tmp_path / "absent.joblib")

    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        rc1 = win_assistant.main([
            "--once", "index docs",
            "--docs-dir", str(ws),
            "--docs-db", str(db_path),
            "--model-path", no_model,
            "--log-path", str(unknown_log),
        ])
        rc2 = win_assistant.main([
            "--once", "search notepad",
            "--docs-dir", str(ws),
            "--docs-db", str(db_path),
            "--model-path", no_model,
            "--log-path", str(unknown_log),
        ])
        # Querying document that mentions 'open cmd' only prints text, never launches anything
        out3 = handle_command(
            "search cmd",
            docs_dir=ws,
            docs_db_path=db_path,
            log_path=unknown_log,
            model_path=None,
        )

    mpopen.assert_not_called()
    assert rc1 == 0
    assert rc2 == 0
    stdout = capsys.readouterr().out
    assert "Indexed workspace" in stdout
    assert "commands_note.md" in stdout
    assert "commands_note.md" in out3.message
