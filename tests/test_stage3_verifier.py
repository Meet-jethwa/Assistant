"""
tests/test_stage3_verifier.py — Unit tests for Stage 3 closed-loop launch verification.
"""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import (
    FAILED,
    LAUNCHED_UNVERIFIED,
    LAUNCHED_VERIFIED,
    handle_command,
    verify_launch,
)


def _fake_clock(step_s: float = 0.25):
    now = [0.0]

    def clock():
        return now[0]

    def sleep(_):
        now[0] += step_s

    return clock, sleep


def test_verify_launch_success_pid_alive():
    clock, sleep = _fake_clock(0.25)
    proc = MagicMock()
    proc.poll.return_value = None

    res = verify_launch(
        "notepad.exe",
        {"ok": True, "pid": 4242},
        process=proc,
        pre_pids={100},
        probe_fn=lambda: {100: "svchost.exe", 4242: "notepad.exe"},
        clock_fn=clock,
        sleep_fn=sleep,
    )
    assert res.status == LAUNCHED_VERIFIED
    assert res.pid == 4242
    assert res.matched_image == "notepad.exe"


def test_verify_launch_win11_calc_child_handoff_and_explorer_handoff():
    clock, sleep = _fake_clock(0.25)

    # 1. calc.exe stub exits 0 while CalculatorApp.exe spawns under a new PID
    stub_calc = MagicMock()
    stub_calc.poll.return_value = 0
    calc_res = verify_launch(
        "calc.exe",
        {"ok": True, "pid": 5555},
        process=stub_calc,
        pre_pids={100},
        probe_fn=lambda: {100: "svchost.exe", 7777: "calculatorapp.exe"},
        clock_fn=clock,
        sleep_fn=sleep,
    )
    assert calc_res.status == LAUNCHED_VERIFIED
    assert calc_res.pid == 7777
    assert calc_res.matched_image == "calculatorapp.exe"

    # 2. explorer.exe hands off to already-running shell PID (Windows 11 returns rc=0 or rc=1)
    clock2, sleep2 = _fake_clock(0.25)
    stub_exp = MagicMock()
    stub_exp.poll.return_value = 1
    exp_res = verify_launch(
        "explorer.exe",
        {"ok": True, "pid": 8888},
        process=stub_exp,
        pre_pids={1000},
        probe_fn=lambda: {1000: "explorer.exe"},
        clock_fn=clock2,
        sleep_fn=sleep2,
    )
    assert exp_res.status == LAUNCHED_VERIFIED
    assert exp_res.pid == 1000

    # 3. explorer.exe rc=1 with no running explorer.exe still reports FAILED
    clock3, sleep3 = _fake_clock(0.5)
    exp_fail = verify_launch(
        "explorer.exe",
        {"ok": True, "pid": 8889},
        process=stub_exp,
        pre_pids=set(),
        timeout_s=1.0,
        probe_fn=lambda: {},
        clock_fn=clock3,
        sleep_fn=sleep3,
    )
    assert exp_fail.status == FAILED


def test_verify_launch_immediate_crash_returns_failed():
    clock, sleep = _fake_clock(0.25)
    proc = MagicMock()
    # Alive at t=0, then crashes with exit code 1 before settling
    proc.poll.side_effect = [None, 1]

    res = verify_launch(
        "cmd.exe",
        {"ok": True, "pid": 9001},
        process=proc,
        pre_pids=set(),
        probe_fn=lambda: {9001: "cmd.exe"},
        clock_fn=clock,
        sleep_fn=sleep,
    )
    assert res.status == FAILED
    assert "code 1" in res.reason


def test_verify_launch_timeout_returns_unverified():
    clock, sleep = _fake_clock(0.5)
    proc = MagicMock()
    proc.poll.return_value = 0

    res = verify_launch(
        "notepad.exe",
        {"ok": True, "pid": 3333},
        process=proc,
        pre_pids=set(),
        timeout_s=1.5,
        probe_fn=lambda: {100: "svchost.exe"},
        clock_fn=clock,
        sleep_fn=sleep,
    )
    assert res.status == LAUNCHED_UNVERIFIED
    assert "timed out" in res.reason.lower()


def test_verify_launch_permission_error_cases():
    # 1. Popen fails directly with PermissionError
    clock, sleep = _fake_clock(0.25)
    with patch("agent.platform.windows_uia.subprocess.Popen", side_effect=PermissionError("Access denied")):
        res = verify_launch("notepad.exe", {"ok": False, "error": "[WinError 5] Access is denied"}, clock_fn=clock, sleep_fn=sleep)
    assert res.status == FAILED
    assert "denied" in res.reason.lower()

    # 2. Process probe raises PermissionError
    proc = MagicMock()
    proc.poll.return_value = None

    def denied_probe():
        raise PermissionError("Tasklist denied")

    res2 = verify_launch(
        "notepad.exe",
        {"ok": True, "pid": 1234},
        process=proc,
        probe_fn=denied_probe,
        clock_fn=clock,
        sleep_fn=sleep,
    )
    assert res2.status == FAILED
    assert "permission denied" in res2.reason.lower()


def test_handle_command_closed_loop_verification_and_outcome_log(tmp_path):
    outcome_log = tmp_path / "action_outcomes.jsonl"
    unknown_log = tmp_path / "unknown.jsonl"

    # 1. Verified launch writes clean outcome row
    proc = MagicMock()
    proc.pid = 4321
    proc.poll.return_value = None

    with (
        patch("agent.platform.windows_uia.subprocess.Popen", return_value=proc),
        patch("agent.windows_assistant.verifier.time.sleep"),
    ):
        ok_out = handle_command(
            "open notepad",
            log_path=unknown_log,
            outcome_log_path=outcome_log,
            probe_fn=lambda: {4321: "notepad.exe"},
        )
    assert ok_out.ok is True
    assert ok_out.verification_status == LAUNCHED_VERIFIED
    assert ok_out.pid == 4321
    assert "[LAUNCHED_VERIFIED]" in ok_out.message

    # 2. PermissionError inside Popen reports FAILED cleanly and logs row
    with patch("agent.platform.windows_uia.subprocess.Popen", side_effect=PermissionError("Access is denied")):
        fail_out = handle_command(
            "open explorer",
            log_path=unknown_log,
            outcome_log_path=outcome_log,
            probe_fn=lambda: {},
        )
    assert fail_out.ok is False
    assert fail_out.status == "error"
    assert fail_out.verification_status == FAILED
    assert "[FAILED]" in fail_out.message

    rows = [json.loads(line) for line in outcome_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 2
    assert rows[0]["status"] == LAUNCHED_VERIFIED
    assert rows[0]["pid"] == 4321
    assert rows[1]["status"] == FAILED
    assert "Access is denied" in rows[1]["reason"]
