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
    assert get_agent_label("B") == "Agent B (Semantic Locators)"
    assert get_agent_label("C") == "Agent C (Adaptive Learning)"
    assert get_agent_label("b") == "Agent B (Semantic Locators)"


def test_no_baseline_b_or_c_printouts():
    for rel in ("evals/run_suite.py", "run_demo.py", "scripts/run_matrix.py"):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "Baseline {args.agent}" not in txt
        assert "Baseline B" not in txt
        assert "Baseline C" not in txt
