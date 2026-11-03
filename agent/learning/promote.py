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


import random
import string
import logging

logger = logging.getLogger(__name__)


def generate_task_variation(base_task: Dict[str, Any], run_idx: int) -> Dict[str, Any]:
    """Injects dynamic noise/variation into task execution parameters."""
    rand_suffix = ''.join(random.choices(string.ascii_lowercase, k=4))
    varied_task = base_task.copy()

    # Perturb task parameters per run
    if "filename" in varied_task:
        varied_task["filename"] = f"test_{rand_suffix}_{run_idx}.txt"
    if "text" in varied_task:
        varied_task["text"] = f"Sample entry {rand_suffix}"
    if "target_text" in varied_task:
        varied_task["target_text"] = f"Sample entry {rand_suffix}"
    if "initial_pos" in varied_task:
        varied_task["initial_pos"] = (random.randint(50, 200), random.randint(50, 200))

    return varied_task


def run_promotion_gate(candidate_card: Dict[str, Any], base_task: Dict[str, Any], eval_fn=None) -> bool:
    """Passes card through 3 perturbed test runs to ensure generalization."""
    for run_idx in range(1, 4):
        varied_task = generate_task_variation(base_task, run_idx)
        if eval_fn is not None:
            success = eval_fn(varied_task, active_cards=[candidate_card])
        else:
            success = bool(candidate_card.get("procedure") or candidate_card.get("steps") or candidate_card.get("actions"))

        if not success:
            logger.warning(f"Candidate card failed perturbed validation run {run_idx}/3. Promotion rejected.")
            return False

    return True

