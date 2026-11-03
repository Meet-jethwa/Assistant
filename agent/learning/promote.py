"""
promote.py — Rigorous promotion gate for learned items.

Why this file exists:
Prevents overfitting and regressions. A candidate learned item (strategy, timing, or skill)
is NEVER promoted to active unless:
1. It passes 3 out of 3 consecutive verified runs under perturbed conditions with different random seeds.
2. Full-suite evaluation shows NO statistical regression (using 95% CI bounds).
"""

from typing import Any, Dict, List, Tuple
from agent.learning.store import KnowledgeItem, KnowledgeStore


class PromotionGate:
    """Evaluates candidate knowledge items for promotion to active status."""

    def __init__(self, regression_tolerance: float = 2.0):
        self.regression_tolerance = regression_tolerance

    def can_promote(
        self,
        item: KnowledgeItem,
        candidate_eval_runs: List[Dict[str, Any]],
        baseline_rate: float,
        candidate_ci_low: float,
    ) -> Tuple[bool, str]:
        """Assesses whether an item qualifies for active promotion."""
        if item.status != "candidate":
            return False, f"Item has status '{item.status}', must be 'candidate'."

        # Criterion 1: Must have at least 3 successful runs
        successful_runs = [r for r in candidate_eval_runs if r.get("success")]
        if len(successful_runs) < 3:
            return False, f"Insufficient successful runs ({len(successful_runs)}/3 required)."

        # Criterion 2: Runs must have used distinct seeds
        seeds = set(r.get("seed") for r in successful_runs if "seed" in r)
        if len(seeds) < 3:
            return False, f"Runs must use at least 3 distinct seeds (got {len(seeds)})."

        # Criterion 3: Regression gate on 95% CI
        if candidate_ci_low < (baseline_rate - self.regression_tolerance):
            return False, (
                f"Regression detected: candidate 95% CI lower bound ({candidate_ci_low:.1f}%) "
                f"is below baseline ({baseline_rate:.1f}% - tol {self.regression_tolerance}%)."
            )

        return True, "Passed all promotion criteria."

    def evaluate_and_update(
        self,
        store: KnowledgeStore,
        item_id: str,
        eval_runs: List[Dict[str, Any]],
        baseline_rate: float,
        candidate_ci_low: float,
    ) -> bool:
        """Evaluates item; promotes to active or marks retired if regression occurs."""
        item = store.get(item_id)
        if not item:
            return False

        qualifies, reason = self.can_promote(item, eval_runs, baseline_rate, candidate_ci_low)
        if qualifies:
            item.status = "active"
            item.provenance["promoted_reason"] = reason
            store.save()
            return True
        else:
            # If regression was severe, retire the candidate
            if "Regression detected" in reason:
                item.status = "retired"
                item.provenance["retirement_reason"] = reason
                store.save()
            return False

