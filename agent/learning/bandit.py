"""
bandit.py — Multi-Armed Bandit (UCB1) for choosing between equivalent action strategies.

Why this file exists:
Multiple valid strategies often exist for achieving the same GUI goal:
e.g. keyboard shortcut ('ctrl+s') vs menu navigation ('File > Save').
The UCB1 bandit tracks the success counts and execution steps per strategy arm,
balancing exploration of alternative strategies with exploitation of the most reliable arm.
"""

import copy
import math
import random
from typing import Any, Dict, List, Optional


class StrategyBandit:
    """UCB1 Multi-Armed Bandit for strategy selection with optional KnowledgeStore persistence."""

    def __init__(
        self,
        seed: int = 42,
        store: Optional[Any] = None,
        app: str = "desktop",
        context_key: str = "strategy_arms",
    ):
        self.rng = random.Random(seed)
        self.store = store
        self.app = app or "desktop"
        self.context_key = context_key
        self.arms: Dict[str, Dict[str, float]] = {}
        if self.store is not None:
            self._load_context(self.context_key)

    def _find_store_item(self, context_key: str) -> Optional[Any]:
        if self.store is None:
            return None
        for it in self.store.items.values():
            if it.type == "bandit_arm" and it.app == self.app and it.key == context_key:
                return it
        return None

    def _load_context(self, context_key: str) -> None:
        item = self._find_store_item(context_key)
        if item and isinstance(item.value, dict):
            saved_arms = item.value.get("arms", {})
            if isinstance(saved_arms, dict):
                for arm_name, st in saved_arms.items():
                    if arm_name not in self.arms and isinstance(st, dict):
                        self.arms[arm_name] = {
                            "trials": float(st.get("trials", 0)),
                            "successes": float(st.get("successes", 0.0)),
                            "total_steps": float(st.get("total_steps", 0.0)),
                        }

    def ensure_arm(self, arm_name: str) -> None:
        if arm_name not in self.arms:
            self.arms[arm_name] = {"trials": 0, "successes": 0.0, "total_steps": 0.0}

    def select_arm(self, candidate_arms: List[str], context_key: Optional[str] = None) -> str:
        """Selects an arm using Upper Confidence Bound (UCB1) with step-efficiency tie-breaking."""
        if context_key and self.store is not None:
            self._load_context(context_key)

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
            avg_steps = stats["total_steps"] / n
            exploration = math.sqrt((2.0 * math.log(total_trials)) / n)
            ucb_score = mean_reward + exploration - 0.01 * avg_steps

            if ucb_score > best_score:
                best_score = ucb_score
                best_arm = a

        return best_arm

    def update(
        self,
        arm_name: str,
        success: bool,
        steps: int = 1,
        context_key: Optional[str] = None,
    ) -> None:
        """Updates bandit reward statistics for the chosen arm and persists to KnowledgeStore."""
        target_key = context_key or self.context_key
        if context_key and self.store is not None:
            self._load_context(target_key)

        self.ensure_arm(arm_name)
        self.arms[arm_name]["trials"] += 1
        if success:
            self.arms[arm_name]["successes"] += 1.0
        self.arms[arm_name]["total_steps"] += float(steps)

        if self.store is not None:
            payload = {"arms": copy.deepcopy(self.arms)}
            item = self.store.upsert_candidate(
                item_type="bandit_arm",
                app=self.app,
                key=target_key,
                value=payload,
            )
            total_trials = sum(st.get("trials", 0) for st in self.arms.values())
            if item.status == "candidate" and total_trials >= 3:
                item.status = "active"
            self.store.save()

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

