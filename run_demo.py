"""
run_demo.py — Side-by-side empirical demonstration of Agent A vs Agent C.

Why this file exists:
Runs one single task under identical hostile perturbation (same random seed)
comparing Baseline A (blind coordinate replay) and Agent C (semantic skill + learning).
Reports real, unadulterated outcomes:
If both pass, or both fail, or one passes, it prints exactly what happened.
"""

import argparse
import sys
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evals.run_suite import load_task_module, run_single_eval_run


def main():
    parser = argparse.ArgumentParser(description="Side-by-side comparison: Agent A vs Agent C")
    parser.add_argument("--task", default="edit_001", help="Task ID to execute")
    parser.add_argument("--seed", type=int, default=101, help="Random perturbation seed")
    parser.add_argument("--perturb", default="hostile", help="Perturbation level")
    args = parser.parse_args()

    task_file = PROJECT_ROOT / "evals" / "tasks" / f"{args.task}.py"
    if not task_file.exists():
        print(f"[Error] Task file {task_file} not found.")
        sys.exit(1)

    task_mod = load_task_module(task_file)

    print("=" * 70)
    print("  SIDE-BY-SIDE EVALUATION: Baseline A vs Agent C")
    print(f"  Task:         {args.task} ({getattr(task_mod, 'app', 'unknown')})")
    print(f"  Perturbation: {args.perturb} (seed={args.seed})")
    print("=" * 70)

    # 1. Run Baseline A
    print("\n>>> [1/2] Running Baseline A (Blind Coordinate Replay)...")
    res_a = run_single_eval_run(
        task_mod,
        agent_name="A",
        perturb_level=args.perturb,
        seed=args.seed,
        repeat_idx=1,
    )
    status_a = "PASS" if res_a["success"] else "FAIL"
    print(f"Baseline A outcome: [{status_a}] in {res_a['steps']} steps, {res_a['seconds']}s ({res_a['stop_reason']})")

    # 2. Run Agent C
    print("\n>>> [2/2] Running Agent C (Semantic Perception + Adaptive Skills)...")
    res_c = run_single_eval_run(
        task_mod,
        agent_name="C",
        perturb_level=args.perturb,
        seed=args.seed,
        repeat_idx=1,
    )
    status_c = "PASS" if res_c["success"] else "FAIL"
    print(f"Agent C outcome:    [{status_c}] in {res_c['steps']} steps, {res_c['seconds']}s ({res_c['stop_reason']})")

    # Honest Summary
    print("\n" + "=" * 70)
    print("  DEMO COMPARISON SUMMARY")
    print("=" * 70)
    print(f"{'Metric':<25} {'Baseline A':<20} {'Agent C':<20}")
    print("-" * 70)
    print(f"{'Status':<25} {status_a:<20} {status_c:<20}")
    print(f"{'Steps Executed':<25} {str(res_a['steps']):<20} {str(res_c['steps']):<20}")
    sec_a = f"{float(res_a['seconds']):.2f}s"
    sec_c = f"{float(res_c['seconds']):.2f}s"
    print(f"{'Execution Time (s)':<25} {sec_a:<20} {sec_c:<20}")
    print(f"{'Stop Reason':<25} {res_a['stop_reason'][:18]:<20} {res_c['stop_reason'][:18]:<20}")
    print(f"{'Trace Folder':<25} {res_a['trace_dir']:<20} {res_c['trace_dir']:<20}")
    print("=" * 70)

    if res_c["success"] and not res_a["success"]:
        print("\nConclusion: Agent C successfully adapted to environment perturbation where Baseline A failed.")
    elif res_a["success"] and not res_c["success"]:
        print("\nConclusion: Baseline A passed while Agent C encountered an issue.")
    elif res_a["success"] and res_c["success"]:
        print("\nConclusion: Both configurations passed this run.")
    else:
        print("\nConclusion: Both configurations failed this run under the given perturbation conditions.")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
