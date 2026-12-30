"""
tests/test_stage4_memory.py — Unit tests for Stage 4 SQLite memory & privacy guards.
"""

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import DEFAULT_MEMORY_DB_PATH, MemoryStore, handle_command
from scripts import win_assistant


def test_memory_crud_and_secret_refusal(tmp_path):
    store = MemoryStore(tmp_path / "assistant_memory.db")

    ok, msg = store.remember("default_workspace", "C:\\Users\\demo\\notes")
    assert ok is True
    assert "Remembered" in msg
    assert store.recall("default_workspace") == "C:\\Users\\demo\\notes"

    # Overwrite & case-insensitive recall
    ok2, _ = store.remember("default_workspace", "D:\\docs")
    assert ok2 is True
    assert store.recall("DEFAULT_WORKSPACE") == "D:\\docs"

    # Sensitive keys and secret-shaped values must be refused
    for bad_key in ("gmail_password", "github_token", "openai_api_key", "bank_pin"):
        saved, warn = store.remember(bad_key, "12345")
        assert saved is False
        assert "secret" in warn.lower()
        assert store.recall(bad_key) is None

    saved_val, _ = store.remember("notes", "sk-1234567890abcdef1234")
    assert saved_val is False
    assert store.recall("notes") is None

    assert len(store.list_facts()) == 1
    assert store.forget("default_workspace") is True
    assert store.forget("missing_key") is False
    assert store.list_facts() == []


def test_memory_rolling_history_and_clear_all(tmp_path):
    store = MemoryStore(tmp_path / "mem.db", max_history=3)
    for i in range(5):
        store.record_history(f"cmd_{i}", "open_notepad", "launched", "LAUNCHED_VERIFIED")

    recent = store.recent_history(limit=10)
    assert len(recent) == 3
    assert [r["raw_text"] for r in recent] == ["cmd_4", "cmd_3", "cmd_2"]

    facts_n, hist_n = store.clear_all()
    assert (facts_n, hist_n) == (0, 3)
    assert store.recent_history() == []


def test_stage4_cli_memory_commands_and_gitignore(tmp_path, capsys):
    db_path = tmp_path / "assistant_memory.db"
    unknown_log = tmp_path / "unknown.jsonl"
    no_model = str(tmp_path / "absent.joblib")

    out_rem = handle_command("remember folder = work_notes", memory_path=db_path, log_path=unknown_log, model_path=None)
    assert out_rem.ok is True
    assert out_rem.status == "memory"

    out_rec = handle_command("recall folder", memory_path=db_path, log_path=unknown_log, model_path=None)
    assert "work_notes" in out_rec.message

    out_list = handle_command("memory list", memory_path=db_path, log_path=unknown_log, model_path=None)
    assert "folder = work_notes" in out_list.message

    # Unknown command gets recorded in history cleanly when memory_path is given
    handle_command("open calendar app", memory_path=db_path, log_path=unknown_log, model_path=None)
    out_hist = handle_command("history", memory_path=db_path, log_path=unknown_log, model_path=None)
    assert "open calendar app" in out_hist.message

    rc = win_assistant.main(["--once", "forget folder", "--memory-path", str(db_path), "--model-path", no_model, "--log-path", str(unknown_log)])
    assert rc == 0
    assert "Forgot 'folder'" in capsys.readouterr().out

    out_clear = handle_command("memory clear", memory_path=db_path, log_path=unknown_log, model_path=None)
    assert "Cleared" in out_clear.message

    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "*.db" in gi
    assert DEFAULT_MEMORY_DB_PATH.name == "assistant_memory.db"
