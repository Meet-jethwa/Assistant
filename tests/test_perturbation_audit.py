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
