"""
tests/test_agent_labels.py — Ensures all runners format agent display labels consistently.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_canonical_agent_labels():
    from evals.stats import get_agent_label

    assert get_agent_label("A") == "Agent A (Scripted Replay)"
    assert get_agent_label("A+") == "Agent A+ (Scripted + Popup Dismissal)"
    assert get_agent_label("A-rel") == "Agent A-rel (Scripted + wmctrl Relative Coords)"
    assert get_agent_label("A-rel+") == "Agent A-rel+ (Scripted + wmctrl Relative Coords + Popup Dismissal)"
    assert get_agent_label("B") == "Agent B (Semantic Locators)"
    assert get_agent_label("C") == "Agent C (Adaptive Learning)"
    assert get_agent_label("b") == "Agent B (Semantic Locators)"


def test_agent_a_plus_dismisses_popup_without_advancing_step():
    from unittest.mock import patch
    from agent.baselines.scripted_replay import ScriptedReplayAgent

    ag = ScriptedReplayAgent(task_id="edit_001", app="text_editor", dismiss_popups=True)
    with patch("agent.core.verifier.check_and_dismiss_popups", return_value={"popup_title": "system notice", "method": "atspi_button_click"}):
        act1 = ag.decide_next_action("open notes.txt", b"png", [])
    assert act1["action"] == "wait"
    assert "dismissed popup" in act1["thought"].lower()
    assert ag.step_idx == 0

    with patch("agent.core.verifier.check_and_dismiss_popups", return_value=None):
        act2 = ag.decide_next_action("open notes.txt", b"png", [])
    assert act2["action"] == "click"
    assert ag.step_idx == 1


def test_no_baseline_b_or_c_printouts():
    for rel in ("evals/run_suite.py", "run_demo.py", "scripts/run_matrix.py"):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "Baseline {args.agent}" not in txt
        assert "Baseline B" not in txt
        assert "Baseline C" not in txt


def test_agent_a_rel_shifts_in_window_coords_and_preserves_panel_clicks():
    from unittest.mock import patch
    from agent.baselines.scripted_replay import ScriptedReplayAgent
    from evals.run_suite import get_agent_instance

    ag_rel = get_agent_instance("A-rel", task_id="edit_001", app="text_editor")
    ag_rel_plus = get_agent_instance("A-rel+", task_id="edit_001", app="text_editor")
    assert ag_rel.relative_coords is True and ag_rel.dismiss_popups is False
    assert ag_rel_plus.relative_coords is True and ag_rel_plus.dismiss_popups is True

    # Step 0 is desktop panel Applications click [35, 12] -> must stay fixed even if a window exists
    moved_geom = {"wid": "0x1", "x": 300, "y": 200, "w": 800, "h": 600, "title": "Mousepad"}
    with patch("evals.perturb.query_window_geometry_wmctrl", return_value=moved_geom):
        act0 = ag_rel.decide_next_action("open notes.txt", b"png", [])
        assert act0["coordinate"] == [35, 12]

        # Advance to step 8 (0-based idx 8: Click editor body [250, 200] in REF 50,50,800,600 -> offset +200,+150)
        ag_rel.step_idx = 8
        act_body = ag_rel.decide_next_action("open notes.txt", b"png", [])
        assert act_body["action"] == "click"
        assert act_body["coordinate"] == [500, 350]
        assert "wmctrl" in act_body["thought"].lower()
