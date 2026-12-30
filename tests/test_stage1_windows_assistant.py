"""
tests/test_stage1_windows_assistant.py — Unit tests for Stage 1 allowlisted Windows launcher.
"""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.platform.windows_uia import WindowsUIABackend
from agent.safety.policy import PolicyDecision, check_action
from agent.windows_assistant import handle_command, match_command
from scripts import win_assistant


@pytest.mark.parametrize(
    "phrase,expected_exe,expected_app",
    [
        ("open notepad", "notepad.exe", "notepad"),
        ("Please launch notepad!", "notepad.exe", "notepad"),
        ("open calculator", "calc.exe", "calculator"),
        ("start calc", "calc.exe", "calculator"),
        ("open explorer", "explorer.exe", "explorer"),
        ("open file explorer", "explorer.exe", "explorer"),
    ],
)
def test_stage1_safe_apps_launch_via_allowlist(phrase, expected_exe, expected_app, tmp_path):
    log_path = tmp_path / "unknown.jsonl"
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        outcome = handle_command(phrase, log_path=log_path)

    assert outcome.ok is True
    assert outcome.status == "launched"
    assert outcome.executable == expected_exe
    assert outcome.decision == "ALLOW"
    assert outcome.logged_unknown is False
    assert not log_path.exists()
    mpopen.assert_called_once_with([expected_exe], shell=False)

    # Confirm policy ALLOW directly
    dec, _ = check_action({"action": "launch", "command": expected_exe}, context={"app": expected_app})
    assert dec == PolicyDecision.ALLOW


def test_stage1_open_cmd_requires_confirm_and_uses_new_console(tmp_path):
    log_path = tmp_path / "unknown.jsonl"
    expected_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)

    # 1. Denied confirmation must NOT launch cmd.exe
    with (
        patch("agent.platform.windows_uia.subprocess.Popen") as mpopen,
        patch("builtins.input", return_value="n"),
    ):
        denied = handle_command("open cmd", interactive=True, log_path=log_path)

    assert denied.ok is False
    assert denied.status == "cancelled"
    assert denied.executable == "cmd.exe"
    assert denied.decision == "CONFIRM"
    mpopen.assert_not_called()

    # 2. Non-interactive mode must also refuse cmd.exe without prompting
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        headless = handle_command("open cmd", interactive=False, log_path=log_path)
    assert headless.ok is False
    assert headless.status == "cancelled"
    mpopen.assert_not_called()

    # 3. Approved confirmation opens cmd.exe in its own console via CREATE_NEW_CONSOLE
    with (
        patch("agent.platform.windows_uia.subprocess.Popen") as mpopen,
        patch("builtins.input", return_value="y"),
    ):
        approved = handle_command("open cmd", interactive=True, log_path=log_path)

    assert approved.ok is True
    assert approved.status == "launched"
    assert approved.executable == "cmd.exe"
    assert approved.decision == "CONFIRM"
    mpopen.assert_called_once_with(["cmd.exe"], shell=False, creationflags=expected_flags)
    assert not log_path.exists()


def test_windows_uia_rejects_cmd_and_calc_arguments():
    backend = WindowsUIABackend()
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        res_cmd = backend.launch_process("cmd.exe /c whoami")
        res_calc = backend.launch_process("calc.exe --bad")
    assert res_cmd["ok"] is False
    assert "arguments are not permitted" in res_cmd["error"].lower()
    assert res_calc["ok"] is False
    assert "arguments are not permitted" in res_calc["error"].lower()
    mpopen.assert_not_called()


@pytest.mark.parametrize(
    "bad_input",
    [
        "open cmd & del C:\\important.txt",
        "open cmd /c dir",
        "open notepad && calc",
        "open explorer | whoami",
        "format C:",
        "powershell -Command Get-Process",
        "rmdir /s /q C:\\temp",
        "reg delete HKCU\\Software\\Test",
    ],
)
def test_stage1_blocks_dangerous_inputs_before_launch(bad_input, tmp_path):
    log_path = tmp_path / "unknown.jsonl"
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        outcome = handle_command(bad_input, log_path=log_path)

    assert outcome.ok is False
    assert outcome.status == "blocked"
    assert outcome.decision == "BLOCK"
    assert outcome.logged_unknown is False
    mpopen.assert_not_called()
    assert not log_path.exists()


def test_stage1_unknown_commands_log_clean_jsonl_and_never_launch(tmp_path):
    log_path = tmp_path / "data" / "unknown_commands.jsonl"
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        out1 = handle_command("play music on spotify", log_path=log_path, model_path=None)
        out2 = handle_command("open browser and search weather", log_path=log_path, model_path=None)

    mpopen.assert_not_called()
    assert out1.ok is False
    assert out1.status == "unknown"
    assert out1.logged_unknown is True
    assert out2.status == "unknown"

    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 2
    assert set(rows[0].keys()) == {"timestamp", "text", "label"}
    assert rows[0]["text"] == "play music on spotify"
    assert rows[0]["label"] == ""
    assert rows[1]["text"] == "open browser and search weather"
    assert rows[1]["label"] == ""


def test_stage1_dry_run_cli_and_gitignore(tmp_path, capsys):
    log_path = tmp_path / "unknown.jsonl"
    no_model = str(tmp_path / "absent.joblib")
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        rc1 = win_assistant.main(["--once", "open notepad", "--dry-run", "--model-path", no_model, "--log-path", str(log_path)])
        rc2 = win_assistant.main(["--once", "open cmd", "--dry-run", "--non-interactive", "--model-path", no_model, "--log-path", str(log_path)])
        rc3 = win_assistant.main(["--once", "check disk space", "--dry-run", "--model-path", no_model, "--log-path", str(log_path)])

    mpopen.assert_not_called()
    assert rc1 == 0
    assert rc2 == 0
    assert rc3 == 0

    stdout = capsys.readouterr().out
    assert "[DRY-RUN] Would launch notepad.exe" in stdout
    assert "[CANCELLED]" in stdout
    assert "[UNKNOWN]" in stdout
    assert match_command("open calculator").executable == "calc.exe"

    gitignore_txt = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/unknown_commands.jsonl" in gitignore_txt
