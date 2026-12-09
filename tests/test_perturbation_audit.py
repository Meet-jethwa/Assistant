"""
tests/test_perturbation_audit.py — Unit tests for Task 3 perturbation logging and X11 audit helpers.
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals.perturb import (
    PerturbationContext,
    apply_pre_run_environment,
    query_window_geometry_wmctrl,
    query_window_geometry_xdotool,
)
from scripts.audit_perturbation import audit_historical_traces


def test_query_window_geometry_wmctrl_and_xdotool():
    wm_out = "0x01a00003  0 220  188  710  510  host */tmp/t.txt - Mousepad\n"
    xdo_out = "Window 27262977\n  Position: 220,188 (screen: 0)\n  Geometry: 710x510\n"

    with patch("evals.perturb.subprocess.run") as mrun:
        mrun.return_value = MagicMock(returncode=0, stdout=wm_out)
        geom = query_window_geometry_wmctrl("mousepad")
        assert geom == {"wid": "0x01a00003", "x": 220, "y": 188, "w": 710, "h": 510, "title": "*/tmp/t.txt - Mousepad"}

        mrun.return_value = MagicMock(returncode=0, stdout=xdo_out)
        xgeom = query_window_geometry_xdotool("mousepad", wid="0x01a00003")
        assert xgeom == {"wid": "0x01a00003", "x": 220, "y": 188, "w": 710, "h": 510}


def test_apply_pre_run_environment_resets_none_theme_and_font():
    ctx_none = PerturbationContext(level="none", seed=42, theme="Greybird", font_size=10)
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return MagicMock(returncode=0)

    with patch("evals.perturb.os.system"), patch("evals.perturb.subprocess.run", side_effect=fake_run):
        apply_pre_run_environment(ctx_none)

    flat = [" ".join(c) for c in calls]
    assert any("/Net/ThemeName" in s and "Greybird" in s for s in flat)
    assert any("/Gtk/FontName" in s and "Sans 10" in s for s in flat)


def test_trace_audit_counts_popups_and_perturbation_logs(tmp_path):
    res_dir = tmp_path / "results"
    res_dir.mkdir()
    tdir = tmp_path / "traces" / "run_1"
    tdir.mkdir(parents=True)

    (tdir / "step_1.json").write_text(
        json.dumps({"step": 1, "thought": "Interruption handled: dismissed popup 'system notice' via atspi_button_click."}),
        encoding="utf-8",
    )
    (tdir / "perturbation_audit.json").write_text(
        json.dumps({"window_moved": True, "startup_delay_applied": 1.5}),
        encoding="utf-8",
    )

    csv_text = (
        "task_id,app,gui,agent,perturb_level,seed,repeat,success,steps,seconds,stop_reason,trace_dir,timestamp,commit_hash\n"
        "edit_001,text_editor,True,B,hostile,59,1,True,8,15.0,completed,traces/run_1,2026-12-01,1698880\n"
    )
    (res_dir / "raw_b_hostile.csv").write_text(csv_text, encoding="utf-8")

    out = audit_historical_traces(results_dir=res_dir, root_dir=tmp_path)
    b = out["agents"]["B"]
    assert b["total_rows"] == 1
    assert b["popup_dismissed_runs"] == 1
    assert b["window_moved_log_present"] == 1
    assert b["window_moved_logged_true"] == 1
    assert b["startup_delay_logged_true"] == 1


def test_severe_perturbation_spec_and_dual_popups():
    from evals.perturb import generate_perturbation, maybe_spawn_popup

    ctx = generate_perturbation("severe", 123)
    assert ctx.level == "severe"
    assert ctx.popup_enabled is True
    assert ctx.popup_count == 2
    assert 3.0 <= ctx.startup_delay <= 5.0
    assert 300 <= ctx.window_x <= 480
    assert 500 <= ctx.window_w <= 600
    assert 360 <= ctx.window_h <= 440

    spawned = []
    with patch("evals.perturb.os.system", side_effect=spawned.append):
        maybe_spawn_popup(ctx)
    assert len(spawned) == 2


def test_per_run_perturbation_logging_and_batch_audit(tmp_path):
    """Task 1: every run logs full perturbation telemetry and audit_logged_batch summarizes rates."""
    from evals.perturb import generate_perturbation
    from evals.run_suite import RUN_CSV_FIELDNAMES, run_single_eval_run
    from scripts.audit_perturbation import audit_logged_batch
    import types

    expected_cols = {
        "seeded_startup_delay",
        "measured_launch_wait",
        "target_window_geom",
        "actual_window_geom",
        "window_moved",
        "popup_seeded",
        "popup_spawned",
        "popup_dismissed_count",
        "theme",
        "font",
        "file_suffix",
    }
    assert expected_cols.issubset(set(RUN_CSV_FIELDNAMES))

    fake_task = types.SimpleNamespace(
        id="edit_001",
        app="text_editor",
        gui=True,
        prompt="Open editor",
        setup=lambda ctx=None: None,
        check=lambda ctx=None: True,
    )
    fake_loop = types.SimpleNamespace(
        steps=4,
        seconds=3.2,
        stopped_reason=None,
        run_id="run_test_1",
        perturbation_audit={
            "seeded_startup_delay": 1.4,
            "measured_launch_wait": 1.41,
            "target_window_geom": "200,100,700,500",
            "actual_window_geom": "200,100,700,500",
            "window_moved": True,
            "popup_seeded": True,
            "popup_spawned": True,
            "popup_dismissed_count": 2,
            "theme": "Adwaita",
            "font": "Sans 11",
            "file_suffix": "_059",
        },
    )
    ctx = generate_perturbation("hostile", 59)

    with (
        patch("evals.run_suite.reset_fake_computer_state"),
        patch("evals.run_suite.generate_perturbation", return_value=ctx),
        patch("evals.run_suite.apply_pre_run_environment"),
        patch("evals.run_suite.maybe_spawn_popup"),
        patch("evals.run_suite.get_agent_instance", return_value=object()),
        patch("evals.run_suite.run_agent_loop", return_value=fake_loop),
        patch("evals.run_suite.get_git_commit_hash", return_value="fff3f8b"),
    ):
        row = run_single_eval_run(fake_task, agent_name="B", perturb_level="hostile", seed=42, repeat_idx=1)

    for col in expected_cols:
        assert col in row
    assert row["window_moved"] is True
    assert row["popup_spawned"] is True
    assert row["measured_launch_wait"] == 1.41

    batch_dir = tmp_path / "verify_hostile_logged"
    sub = batch_dir / "b_hostile"
    sub.mkdir(parents=True)
    csv_path = sub / "raw_b_hostile.csv"
    import csv as _csv
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = _csv.DictWriter(f, fieldnames=RUN_CSV_FIELDNAMES)
        w.writeheader()
        w.writerow(row)

    audit = audit_logged_batch(batch_dir=batch_dir, root_dir=tmp_path)
    assert "B" in audit["agents"]
    b_stats = audit["agents"]["B"]
    assert b_stats["total_runs"] == 1
    assert b_stats["window_moved_pct"] == 100.0
    assert b_stats["delay_applied_pct"] == 100.0
    assert b_stats["popup_spawned_pct"] == 100.0
    assert b_stats["popup_dismissed_pct"] == 100.0
