"""
tests/test_stage6_ui_actions.py — Unit tests for Stage 6 guarded Windows UI actions.
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.platform.windows_uia import WindowsUIABackend
from agent.windows_assistant import (
    draft_note_in_notepad,
    focus_allowed_window,
    handle_command,
    list_open_windows,
    probe_windows_backends,
)
from scripts import win_assistant


def test_list_windows_win32_and_pywinauto_fallback():
    res = list_open_windows(win_enum_fn=lambda: [(101, "Untitled - Notepad"), (202, "Calculator")])
    assert res.ok is True
    assert res.windows == ("Untitled - Notepad", "Calculator")
    assert "Untitled - Notepad" in res.message

    empty_res = list_open_windows(win_enum_fn=lambda: [])
    assert empty_res.ok is True
    assert "No visible desktop windows" in empty_res.message


def test_focus_allowed_window_enforces_allowlist_and_verifies():
    # Blocked arbitrary app
    blocked = focus_allowed_window("powershell")
    assert blocked.ok is False
    assert blocked.status == "BLOCKED"

    # Missing open window
    missing = focus_allowed_window("notepad", win_enum_fn=lambda: [(1, "Calculator")])
    assert missing.ok is False
    assert missing.status == "FAILED"

    # Successful verified focus
    focused_hwnds = []
    ok = focus_allowed_window(
        "notepad",
        win_enum_fn=lambda: [(555, "Untitled - Notepad")],
        focus_fn=lambda hwnd: focused_hwnds.append(hwnd) or True,
        fg_title_fn=lambda: "Untitled - Notepad",
    )
    assert ok.ok is True
    assert ok.status == "VERIFIED"
    assert focused_hwnds == [555]


def test_draft_note_respects_policy_confirm_deps_and_guards():
    # 1. Dangerous payload blocked by policy before typing
    blocked = draft_note_in_notepad("rm -rf /important", interactive=False)
    assert blocked.ok is False
    assert blocked.status == "BLOCKED"

    # 2. Honest message if pyautogui missing and no mock backend
    with patch("agent.platform.windows_uia.HAS_PYAUTOGUI", False):
        missing = draft_note_in_notepad("hello world", interactive=True)
    assert missing.ok is False
    assert missing.status == "MISSING_DEPS"
    assert "PyAutoGUI" in missing.message

    # 3. Denied [y/N] confirmation must NOT type anything
    fake_backend = MagicMock(spec=WindowsUIABackend)
    denied = draft_note_in_notepad("hello world", confirm_fn=lambda _: False, backend=fake_backend)
    assert denied.ok is False
    assert denied.status == "CANCELLED"
    fake_backend.type_text.assert_not_called()

    # 4. Approved flow clicks UIA text control, types text, never calls save/launch
    fake_backend.take_screenshot.return_value = (b"png1", "b64")
    fake_backend.get_ui_tree.return_value = [{"role": "text", "bbox": [10, 20, 400, 300]}]
    fake_backend.type_text.return_value = {"ok": True}
    ok = draft_note_in_notepad(
        "meeting notes at 3pm",
        confirm_fn=lambda _: True,
        backend=fake_backend,
        win_enum_fn=lambda: [(77, "Untitled - Notepad")],
        focus_fn=lambda _: True,
        fg_title_fn=lambda: "Untitled - Notepad",
    )
    assert ok.ok is True
    assert ok.status == "VERIFIED"
    fake_backend.click.assert_called_once_with(210, 170)
    fake_backend.type_text.assert_called_once_with("meeting notes at 3pm")
    fake_backend.launch_process.assert_not_called()

    # 5. StepCap triggers cleanly if max_steps <= 0
    capped = draft_note_in_notepad("hi", confirm_fn=lambda _: True, backend=fake_backend, max_steps=0)
    assert capped.ok is False
    assert "StepCap" in capped.message


def test_stage6_cli_and_probe_windows_backends(tmp_path, capsys):
    probe = probe_windows_backends()
    assert "compat_note" in probe
    assert "has_pywinauto" in probe

    no_model = str(tmp_path / "absent.joblib")
    unknown_log = tmp_path / "unknown.jsonl"
    mem_db = tmp_path / "mem.db"
    out_dry = handle_command("list windows", dry_run=True, model_path=None, log_path=unknown_log)
    assert out_dry.status == "dry_run"

    with (
        patch("agent.platform.windows_uia.HAS_PYWINAUTO", False),
        patch("agent.windows_assistant.ui_actions.list_visible_windows_win32", return_value=[(1, "Demo App")]),
    ):
        rc = win_assistant.main([
            "--once", "list windows",
            "--model-path", no_model,
            "--log-path", str(unknown_log),
            "--memory-path", str(mem_db),
        ])
    assert rc == 0
    assert "Demo App" in capsys.readouterr().out
