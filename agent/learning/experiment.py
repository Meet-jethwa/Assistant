"""
experiment.py — 5-Round Learning Benchmark runner (Learning ON vs Control).

Why this file exists:
Measures empirical adaptation across 5 consecutive rounds under hostile perturbation
using identical deterministic seeds across both Learning ON (Agent C) and Control (Learning OFF).
Each round executes >= 20 runs (e.g. 5 GUI tasks x 4 repeats = 20 runs/round; 100 per condition):
1. Generates deterministic seeds per round/repeat (shared across both conditions).
2. Runs the suite with Agent C (Learning ON) or Control (Learning OFF / Agent B).
3. Evaluates candidate learned items through PromotionGate.
4. Logs per-round metrics to results/by_round.csv and results/control_by_round.csv
   and full per-run rows to results/experiment_learning_runs.csv / experiment_control_runs.csv.
"""

import argparse
import csv
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.learning.promote import PromotionGate
from agent.learning.store import KnowledgeStore
from evals.lock import eval_lock
from evals.run_suite import load_task_module, run_single_eval_run
from evals.stats import compute_mean_and_std, compute_wilson_score_interval


DEFAULT_LEARNING_TASKS = "edit_001,edit_002,edit_007,files_001,files_008"


def run_5_round_experiment(
    learning_enabled: bool,
    output_csv: Path,
    tasks_list: List[str],
    repeats_per_task: int = 4,
) -> List[Dict]:
    """Executes 5 rounds of evaluation and updates knowledge store if learning_enabled."""
    exp_store_path = PROJECT_ROOT / "results" / "experiment_knowledge.json"
    if learning_enabled:
        exp_store_path.parent.mkdir(parents=True, exist_ok=True)
        if exp_store_path.exists():
            exp_store_path.unlink()
        os.environ["KNOWLEDGE_STORE_PATH"] = str(exp_store_path)

    store = KnowledgeStore()
    gate = PromotionGate()

    tasks_dir = PROJECT_ROOT / "evals" / "tasks"
    task_files = [tasks_dir / f"{t}.py" for t in tasks_list]
    task_mods = [load_task_module(tf) for tf in task_files if tf.exists()]

    round_records = []
    cumulative_runs: List[Dict] = []
    fieldnames = [
        "round",
        "learning_enabled",
        "total_runs",
        "successes",
        "success_rate",
        "ci_low",
        "ci_high",
        "mean_steps",
        "mean_seconds",
        "active_items",
        "retired_items",
        "timestamp",
    ]

    print("=" * 70)
    mode_name = "AGENT C (LEARNING ON)" if learning_enabled else "CONTROL (LEARNING OFF)"
    print(f"  STARTING 5-ROUND BENCHMARK: {mode_name}")
    print(f"  Tasks:   {len(task_mods)} ({', '.join(tasks_list)})")
    print("  Rounds:  5")
    print(f"  Repeats: {repeats_per_task} per task/round ({len(task_mods) * repeats_per_task} runs/round)")
    print("=" * 70)

    for r in range(1, 6):
        base_seed = 1000 * r + 42
        round_runs = []
        print(f"\n>>> [Round {r}/5] Base seed={base_seed} (Learning={learning_enabled})...")

        for mod in task_mods:
            for rep in range(1, repeats_per_task + 1):
                agent_name = "C" if learning_enabled else "B"
                res = run_single_eval_run(
                    mod,
                    agent_name=agent_name,
                    perturb_level="hostile",
                    seed=base_seed,
                    repeat_idx=rep,
                )
                res["round"] = r
                round_runs.append(res)

        total_runs = len(round_runs)
        successes = sum(1 for x in round_runs if x["success"])
        rate = (successes / total_runs * 100.0) if total_runs else 0.0
        ci_low, ci_high = compute_wilson_score_interval(successes, total_runs)

        steps = [float(x["steps"]) for x in round_runs]
        secs = [float(x["seconds"]) for x in round_runs]
        m_step, _ = compute_mean_and_std(steps)
        m_sec, _ = compute_mean_and_std(secs)

        cumulative_runs.extend(round_runs)
        if learning_enabled:
            store = KnowledgeStore()
            for item in store.list_items("candidate"):
                item_runs = [x for x in cumulative_runs if x["app"] == item.app]
                if not item_runs:
                    continue
                it_succ = sum(1 for x in item_runs if x["success"])
                it_ci_low, _ = compute_wilson_score_interval(it_succ, len(item_runs))
                gate.evaluate_and_update(store, item.id, item_runs, baseline_rate=55.0, candidate_ci_low=it_ci_low)
            store = KnowledgeStore()

        active_count = len(store.list_items("active")) if learning_enabled else 0
        retired_count = len(store.list_items("retired")) if learning_enabled else 0

        rec = {
            "round": r,
            "learning_enabled": learning_enabled,
            "total_runs": total_runs,
            "successes": successes,
            "success_rate": round(rate, 2),
            "ci_low": ci_low,
            "ci_high": ci_high,
            "mean_steps": m_step,
            "mean_seconds": m_sec,
            "active_items": active_count,
            "retired_items": retired_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        round_records.append(rec)
        print(
            f"   Round {r} Summary: {successes}/{total_runs} passed ({rate:.1f}%), "
            f"Steps={m_step}, Time={m_sec}s | Active items={active_count}"
        )

        # Flush incrementally after every completed round
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        with open(output_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(round_records)

        raw_name = "experiment_learning_runs.csv" if learning_enabled else "experiment_control_runs.csv"
        raw_csv = output_csv.parent / raw_name
        if cumulative_runs:
            raw_fields = list(cumulative_runs[0].keys())
            with open(raw_csv, "w", newline="", encoding="utf-8") as rf:
                rw = csv.DictWriter(rf, fieldnames=raw_fields)
                rw.writeheader()
                rw.writerows(cumulative_runs)

    print(f"\n[Experiment] Completed 5 rounds. Data saved to: {output_csv}\n")
    return round_records


def main():
    parser = argparse.ArgumentParser(description="5-Round Learning Benchmark")
    parser.add_argument("--mode", choices=["learning", "control", "both"], default="both")
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--tasks", default=DEFAULT_LEARNING_TASKS)
    args = parser.parse_args()

    with eval_lock():
        results_dir = PROJECT_ROOT / "results"
        task_list = [t.strip() for t in args.tasks.split(",") if t.strip()]

        if any(t.startswith(("browser_", "safety_002")) for t in task_list):
            from evals import test_server
            test_server.ensure_server_running()

        if args.mode in ("learning", "both"):
            learn_csv = results_dir / "by_round.csv"
            run_5_round_experiment(
                learning_enabled=True,
                output_csv=learn_csv,
                tasks_list=task_list,
                repeats_per_task=args.repeats,
            )

        if args.mode in ("control", "both"):
            ctrl_csv = results_dir / "control_by_round.csv"
            run_5_round_experiment(
                learning_enabled=False,
                output_csv=ctrl_csv,
                tasks_list=task_list,
                repeats_per_task=args.repeats,
            )


if __name__ == "__main__":
    main()
