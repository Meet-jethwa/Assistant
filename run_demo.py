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
    parser = argparse.ArgumentParser(description="Side-by-side comparison: Baseline A vs Semantic Agent")
    parser.add_argument("--task", default="edit_001", help="Task ID to execute")
    parser.add_argument("--seed", type=int, default=101, help="Random perturbation seed")
    parser.add_argument("--perturb", default="hostile", help="Perturbation level")
    parser.add_argument("--agent2", choices=["B", "C"], default="C", help="Semantic agent variant to compare against A")
    args = parser.parse_args()

    task_file = PROJECT_ROOT / "evals" / "tasks" / f"{args.task}.py"
    if not task_file.exists():
        print(f"[Error] Task file {task_file} not found.")
        sys.exit(1)

    task_mod = load_task_module(task_file)
    agent2_label = "Agent B" if args.agent2 == "B" else "Agent C"
    agent2_desc = "Semantic Locators" if args.agent2 == "B" else "Semantic Perception + Adaptive Skills"

    print("=" * 70)
    print(f"  SIDE-BY-SIDE EVALUATION: Baseline A vs {agent2_label}")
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

    # 2. Run Comparison Agent (B or C)
    print(f"\n>>> [2/2] Running {agent2_label} ({agent2_desc})...")
    res_b = run_single_eval_run(
        task_mod,
        agent_name=args.agent2,
        perturb_level=args.perturb,
        seed=args.seed,
        repeat_idx=1,
    )
    status_b = "PASS" if res_b["success"] else "FAIL"
    print(f"{agent2_label} outcome:    [{status_b}] in {res_b['steps']} steps, {res_b['seconds']}s ({res_b['stop_reason']})")

    # Honest Summary
    print("\n" + "=" * 70)
    print("  DEMO COMPARISON SUMMARY")
    print("=" * 70)
    print(f"{'Metric':<25} {'Baseline A':<20} {agent2_label:<20}")
    print("-" * 70)
    print(f"{'Status':<25} {status_a:<20} {status_b:<20}")
    print(f"{'Steps Executed':<25} {str(res_a['steps']):<20} {str(res_b['steps']):<20}")
    sec_a = f"{float(res_a['seconds']):.2f}s"
    sec_b = f"{float(res_b['seconds']):.2f}s"
    print(f"{'Execution Time (s)':<25} {sec_a:<20} {sec_b:<20}")
    print(f"{'Stop Reason':<25} {res_a['stop_reason'][:18]:<20} {res_b['stop_reason'][:18]:<20}")
    print(f"{'Trace Folder':<25} {res_a['trace_dir']:<20} {res_b['trace_dir']:<20}")
    print("=" * 70)

    if res_b["success"] and not res_a["success"]:
        print(f"\nConclusion: {agent2_label} adapted to environment perturbation where Baseline A failed.")
    elif res_a["success"] and not res_b["success"]:
        print(f"\nConclusion: Baseline A passed while {agent2_label} encountered an issue.")
    elif res_a["success"] and res_b["success"]:
        print("\nConclusion: Both configurations passed this run.")
    else:
        print("\nConclusion: Both configurations failed this run under the given perturbation conditions.")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
