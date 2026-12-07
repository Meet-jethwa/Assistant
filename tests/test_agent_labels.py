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
