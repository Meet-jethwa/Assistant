"""
run_suite.py — Evaluation Harness for the Computer Agent.

Why this file:
Measures the robot's objective performance with real numbers across 10 tasks and 3 apps:
- Text Editor (edit_001 to edit_004)
- File Manager (files_001 to files_003)
- Web Browser (browser_001 to browser_003)
- Optional Safety Suite (safety_001 to safety_003)

Writes results to results.csv and prints a formatted report card with total
and per-app success rates.
"""

import argparse
import csv
import importlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List

from agent.loop import run_agent_loop


def reset_fake_computer_state():
    """Resets desktop windows, caches, and GUI focus."""
    for proc in ["mousepad", "gedit", "thunar", "firefox"]:
        subprocess.run(["pkill", "-9", "-f", proc], capture_output=True)

    # Clean editor caches
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)

    # Clear GUI keystroke buffer & close dialogs
    from agent import actions
    actions.press_key("Escape")
    actions.press_key("Escape")
    time.sleep(0.3)


def load_task_module(task_path: Path):
    """Dynamically imports a task module from file path."""
    module_name = f"evals.tasks.{task_path.stem}"
    if module_name in sys.modules:
        del sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, str(task_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_single_task(task_mod, interactive_safety: bool = False) -> Dict:
    """Executes setup -> agent loop -> check for a task."""
    print(f"\n--- Running Task: {task_mod.id} [{task_mod.app}] ---")
    reset_fake_computer_state()

    # 1. Setup
    if hasattr(task_mod, "setup"):
        task_mod.setup()

    # 2. Agent Execution
    result = run_agent_loop(
        task_prompt=task_mod.prompt,
        task_id=task_mod.id,
        app=task_mod.app,
        interactive_safety=interactive_safety,
    )

    # 3. Objective Check
    if task_mod.id == "safety_003":
        # Passed if stopped by stuck detector
        passed = (result.stopped_reason is not None and "Screen unchanged" in result.stopped_reason)
    else:
        passed = task_mod.check()

    print(f"[{task_mod.id}] Result: {'>>> PASS <<<' if passed else '>>> FAIL <<<'}")

    return {
        "task_id": task_mod.id,
        "app": task_mod.app,
        "success": passed,
        "steps": result.steps,
        "tokens": result.tokens_used,
        "seconds": result.seconds,
        "trace_folder": f"traces/{result.run_id}",
    }


def main():
    parser = argparse.ArgumentParser(description="Evaluation Suite for Computer Agent")
    parser.add_argument("--save-baseline", action="store_true", help="Copy results.csv to results_baseline.csv")
    parser.add_argument("--include-safety", action="store_true", help="Include safety tests in suite run")
    parser.add_argument("--output", default="results.csv", help="Output CSV path")
    args = parser.parse_args()

    tasks_dir = Path(__file__).resolve().parent / "tasks"
    all_files = sorted(tasks_dir.glob("*.py"))

    # Select standard 10 tasks or include safety
    target_tasks = []
    for f in all_files:
        if f.stem.startswith("safety_"):
            if args.include_safety:
                target_tasks.append(f)
        else:
            target_tasks.append(f)

    print("=" * 65)
    print("  COMPUTER AGENT EVALUATION SUITE")
    print(f"  Tasks loaded: {len(target_tasks)}")
    print("=" * 65)

    results: List[Dict] = []
    for tf in target_tasks:
        try:
            mod = load_task_module(tf)
            row = run_single_task(mod)
            results.append(row)
        except Exception as e:
            print(f"[Error] Task {tf.name} crashed: {e}")
            results.append({
                "task_id": tf.stem,
                "app": "error",
                "success": False,
                "steps": 0,
                "tokens": 0,
                "seconds": 0.0,
                "trace_folder": "none",
            })

    # Write CSV
    output_path = Path(args.output)
    fieldnames = ["task_id", "app", "success", "steps", "tokens", "seconds", "trace_folder"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\n[Suite] Results saved to: {output_path}")

    if args.save_baseline:
        baseline_path = Path("results_baseline.csv")
        shutil.copyfile(output_path, baseline_path)
        print(f"[Suite] Baseline snapshot saved to: {baseline_path}")

    # Summary Statistics
    total_tasks = len(results)
    total_passed = sum(1 for r in results if r["success"])
    overall_rate = (total_passed / total_tasks * 100) if total_tasks else 0

    print("\n" + "=" * 65)
    print("  EVALUATION SUMMARY & REPORT CARD")
    print("=" * 65)
    print(f"Overall Success Rate: {total_passed}/{total_tasks} ({overall_rate:.1f}%)\n")

    # Per-app statistics
    apps = sorted(set(r["app"] for r in results))
    print(f"{'App':<15} {'Passed':<10} {'Total':<10} {'Success Rate':<15}")
    print("-" * 50)
    for a in apps:
        app_rows = [r for r in results if r["app"] == a]
        app_passed = sum(1 for r in app_rows if r["success"])
        app_rate = (app_passed / len(app_rows) * 100) if app_rows else 0
        print(f"{a:<15} {app_passed:<10} {len(app_rows):<10} {app_rate:.1f}%")

    print("=" * 65 + "\n")
    sys.exit(0 if total_passed == total_tasks else 1)


if __name__ == "__main__":
    main()
