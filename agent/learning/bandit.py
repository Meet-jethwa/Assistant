"""
bandit.py — Multi-Armed Bandit (UCB1) for choosing between equivalent action strategies.

Why this file exists:
Multiple valid strategies often exist for achieving the same GUI goal:
e.g. keyboard shortcut ('ctrl+s') vs menu navigation ('File > Save').
The UCB1 bandit tracks the success counts and execution steps per strategy arm,
balancing exploration of alternative strategies with exploitation of the most reliable arm.
"""

import math
import random
from typing import Dict, List, Optional, Tuple


class StrategyBandit:
    """UCB1 Multi-Armed Bandit for strategy selection."""

    def __init__(self, seed: int = 42):
        self.rng = random.Random(seed)
        self.arms: Dict[str, Dict[str, float]] = {}

    def ensure_arm(self, arm_name: str) -> None:
        if arm_name not in self.arms:
            self.arms[arm_name] = {"trials": 0, "successes": 0.0, "total_steps": 0.0}

    def select_arm(self, candidate_arms: List[str]) -> str:
        """Selects an arm using Upper Confidence Bound (UCB1)."""
        for a in candidate_arms:
            self.ensure_arm(a)
            # If an arm has never been played, explore it first
            if self.arms[a]["trials"] == 0:
                return a

        total_trials = sum(self.arms[a]["trials"] for a in candidate_arms)
        best_score = -float("inf")
        best_arm = candidate_arms[0]

        for a in candidate_arms:
            stats = self.arms[a]
            n = stats["trials"]
            mean_reward = stats["successes"] / n
            exploration = math.sqrt((2.0 * math.log(total_trials)) / n)
            ucb_score = mean_reward + exploration

            if ucb_score > best_score:
                best_score = ucb_score
                best_arm = a

        return best_arm

    def update(self, arm_name: str, success: bool, steps: int = 1) -> None:
        """Updates bandit reward statistics for the chosen arm."""
        self.ensure_arm(arm_name)
        self.arms[arm_name]["trials"] += 1
        if success:
            self.arms[arm_name]["successes"] += 1.0
        self.arms[arm_name]["total_steps"] += float(steps)

    def get_arm_stats(self) -> Dict[str, Dict[str, float]]:
        """Returns empirical performance summary per arm."""
        summary = {}
        for a, st in self.arms.items():
            n = st["trials"]
            rate = (st["successes"] / n * 100.0) if n > 0 else 0.0
            avg_steps = (st["total_steps"] / n) if n > 0 else 0.0
            summary[a] = {
                "trials": n,
                "success_rate": round(rate, 2),
                "avg_steps": round(avg_steps, 2),
            }
        return summary

