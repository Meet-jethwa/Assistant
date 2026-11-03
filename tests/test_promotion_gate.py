"""
test_promotion_gate.py — Unit tests for the promotion and regression gate.
"""

from agent.learning.promote import PromotionGate
from agent.learning.store import KnowledgeItem


def test_promotion_gate_insufficient_runs():
    gate = PromotionGate()
    item = KnowledgeItem(id="test_1", type="locator", app="mousepad", key="save", value="atspi")
    runs = [{"success": True, "seed": 42}, {"success": True, "seed": 43}]
    qualifies, reason = gate.can_promote(item, runs, baseline_rate=70.0, candidate_ci_low=69.0)
    assert qualifies is False
    assert "Insufficient" in reason


def test_promotion_gate_non_distinct_seeds():
    gate = PromotionGate()
    item = KnowledgeItem(id="test_2", type="locator", app="mousepad", key="save", value="atspi")
    # 3 successful runs, but same seed
    runs = [
        {"success": True, "seed": 42},
        {"success": True, "seed": 42},
        {"success": True, "seed": 42},
    ]
    qualifies, reason = gate.can_promote(item, runs, baseline_rate=70.0, candidate_ci_low=69.0)
    assert qualifies is False
    assert "distinct seeds" in reason


def test_promotion_gate_regression():
    gate = PromotionGate(regression_tolerance=2.0)
    item = KnowledgeItem(id="test_3", type="locator", app="mousepad", key="save", value="atspi")
    runs = [
        {"success": True, "seed": 10},
        {"success": True, "seed": 20},
        {"success": True, "seed": 30},
    ]
    # Baseline rate is 80.0%, candidate lower CI is 70.0% (regression > 2.0%)
    qualifies, reason = gate.can_promote(item, runs, baseline_rate=80.0, candidate_ci_low=70.0)
    assert qualifies is False
    assert "Regression detected" in reason


def test_promotion_gate_success():
    gate = PromotionGate(regression_tolerance=2.0)
    item = KnowledgeItem(id="test_4", type="locator", app="mousepad", key="save", value="atspi")
    runs = [
        {"success": True, "seed": 10},
        {"success": True, "seed": 20},
        {"success": True, "seed": 30},
    ]
    qualifies, reason = gate.can_promote(item, runs, baseline_rate=75.0, candidate_ci_low=76.0)
    assert qualifies is True
    assert "Passed all promotion criteria" in reason

