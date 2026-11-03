"""
test_bandit.py — Unit tests for UCB1 strategy bandit selection and convergence.
"""

from agent.learning.bandit import StrategyBandit


def test_bandit_initial_exploration():
    bandit = StrategyBandit(seed=42)
    arms = ["keyboard_shortcut", "menu_navigation", "ocr_click"]
    # In round 1, all unplayed arms must be tried once
    played = []
    for _ in range(3):
        a = bandit.select_arm(arms)
        played.append(a)
        bandit.update(a, success=True, steps=2)
    assert set(played) == set(arms)


def test_bandit_convergence_on_better_arm():
    bandit = StrategyBandit(seed=123)
    arms = ["fast_reliable", "slow_flaky"]

    for _ in range(30):
        chosen = bandit.select_arm(arms)
        if chosen == "fast_reliable":
            bandit.update(chosen, success=True, steps=1)
        else:
            bandit.update(chosen, success=False, steps=5)

    stats = bandit.get_arm_stats()
    assert stats["fast_reliable"]["trials"] > stats["slow_flaky"]["trials"]
    assert stats["fast_reliable"]["success_rate"] == 100.0

