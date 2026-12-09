"""
tests/test_fisher_and_severe.py — Unit tests for two-sided Fisher's exact test in evals/stats.py.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_fisher_exact_two_sided():
    from evals.stats import compute_fisher_exact_p

    # Severe N=15 exploratory: B=13/15 vs C=15/15 -> (105 + 105) / 435
    p_n15 = compute_fisher_exact_p(13, 15, 15, 15)
    assert abs(p_n15 - (210.0 / 435.0)) < 1e-9

    # Equal proportions -> 1.0
    assert abs(compute_fisher_exact_p(15, 15, 15, 15) - 1.0) < 1e-9
    assert abs(compute_fisher_exact_p(5, 10, 5, 10) - 1.0) < 1e-9

    # Extreme separation -> highly significant
    assert compute_fisher_exact_p(0, 45, 45, 45) < 1e-10


def test_severe_n45_stats_and_old_severe_untouched():
    from evals.stats import compute_fisher_exact_p, summarize_results_csv

    # Old N=15 directories must remain intact
    for ag in ("a", "b", "c"):
        s15 = summarize_results_csv(REPO_ROOT / "results" / f"severe_{ag}" / f"raw_{ag}_severe.csv")
        assert s15["total_runs"] == 15

    # Scaled N=45 directory must have 45 rows/agent and p > 0.05 (not significant)
    b45 = summarize_results_csv(REPO_ROOT / "results" / "severe_n45" / "b_severe" / "raw_b_severe.csv")
    c45 = summarize_results_csv(REPO_ROOT / "results" / "severe_n45" / "c_severe" / "raw_c_severe.csv")
    assert b45["total_runs"] == 45
    assert c45["total_runs"] == 45
    p45 = compute_fisher_exact_p(b45["successes"], b45["total_runs"], c45["successes"], c45["total_runs"])
    assert p45 > 0.05
    assert round(p45, 4) == 0.4944
