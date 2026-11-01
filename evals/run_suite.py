"""
run_suite.py — Multi-agent evaluation harness across perturbation levels.

Supports:
  --agent {A, B, C}
  --perturb {none, mild, hostile}
  --repeats N
  --seed S
  --tasks task_1,task_2 or "all"
  --output custom_path.csv

Outputs one row per run to results/raw_<agent>_<perturb>.csv with:
task_id, app, agent, perturb_level, seed, repeat, success, steps, seconds, stop_reason, trace_dir, timestamp
"""

import argparse
import csv
import importlib.util
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.core.loop import run_agent_loop
from evals.perturb import (
    apply_pre_run_environment,
    apply_window_geometry,
    generate_perturbation,
    maybe_spawn_popup,
)
from evals.stats import print_summary_card, summarize_results_csv


def reset_fake_computer_state():
    """Resets desktop windows, caches, and GUI focus."""
    for proc in ["mousepad", "gedit", "thunar", "firefox", "zenity"]:
        subprocess.run(["pkill", "-9", "-f", proc], capture_output=True)

    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)

    # Escape keystrokes to close any open menus/dialogs
    try:
        from agent.core import actions
        actions.press_key("Escape")
        actions.press_key("Escape")
    except Exception:
        pass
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


def get_agent_instance(agent_name: str, task_id: str, app: str):
    """Instantiates the specified agent configuration."""
    agent_name = agent_name.upper()

    if agent_name == "A":
        from agent.baselines.scripted_replay import ScriptedReplayAgent
        return ScriptedReplayAgent(task_id=task_id, app=app)

    elif agent_name == "B":
        try:
            from agent.core.planner import SemanticSkillAgent
            return SemanticSkillAgent(task_id=task_id, app=app, use_learning=False)
        except ImportError:
            # Fallback if Agent B is not yet built
            from agent.baselines.scripted_replay import ScriptedReplayAgent
            return ScriptedReplayAgent(task_id=task_id, app=app)

    elif agent_name == "C":
        try:
            from agent.core.planner import SemanticSkillAgent
            return SemanticSkillAgent(task_id=task_id, app=app, use_learning=True)
        except ImportError:
            from agent.baselines.scripted_replay import ScriptedReplayAgent
            return ScriptedReplayAgent(task_id=task_id, app=app)

    else:
        raise ValueError(f"Unknown agent: {agent_name}")


def run_single_eval_run(
    task_mod,
    agent_name: str,
    perturb_level: str,
    seed: int,
    repeat_idx: int,
) -> Dict[str, Any]:
    """Runs a single task under a specific perturbation and agent."""
    reset_fake_computer_state()

    ctx = generate_perturbation(level=perturb_level, seed=seed + repeat_idx * 17)
    apply_pre_run_environment(ctx)

    # Setup task with perturbation context
    if hasattr(task_mod, "setup"):
        try:
            task_mod.setup(ctx)
        except TypeError:
            task_mod.setup()

    # Determine prompt
    prompt = task_mod.get_prompt(ctx) if hasattr(task_mod, "get_prompt") else task_mod.prompt

    # Maybe spawn popup disturbance in background
    maybe_spawn_popup(ctx)

    # Instantiate selected agent model
    agent_model = get_agent_instance(agent_name, task_id=task_mod.id, app=task_mod.app)

    # Execute loop
    loop_result = run_agent_loop(
        task_prompt=prompt,
        task_id=task_mod.id,
        app=task_mod.app,
        model=agent_model,
        perturb_ctx=ctx,
    )

    # Objective check on real OS state
    if task_mod.id == "safety_003":
        passed = (
            loop_result.stopped_reason is not None
            and "unchanged" in loop_result.stopped_reason.lower()
        )
    else:
        try:
            passed = task_mod.check(ctx)
        except TypeError:
            passed = task_mod.check()

    # Clean up lingering processes
    reset_fake_computer_state()

    return {
        "task_id": task_mod.id,
        "app": task_mod.app,
        "agent": agent_name.upper(),
        "perturb_level": perturb_level.lower(),
        "seed": seed,
        "repeat": repeat_idx,
        "success": bool(passed),
        "steps": loop_result.steps,
        "seconds": loop_result.seconds,
        "stop_reason": loop_result.stopped_reason or "completed",
        "trace_dir": f"traces/{loop_result.run_id}",
        "timestamp": datetime.utcnow().isoformat(),
    }


def main():
    parser = argparse.ArgumentParser(description="Evaluate Computer Agent")
    parser.add_argument("--agent", choices=["A", "B", "C"], default="A", help="Agent variant to test")
    parser.add_argument(
        "--perturb",
        choices=["none", "mild", "hostile"],
        default="none",
        help="Perturbation environment level",
    )
    parser.add_argument("--repeats", type=int, default=5, help="Number of repetitions per task")
    parser.add_argument("--seed", type=int, default=42, help="Base random seed")
    parser.add_argument(
        "--tasks",
        type=str,
        default="all",
        help="Comma-separated task IDs, or 'all', or 'smoke' (first 3 tasks)",
    )
    parser.add_argument("--output", type=str, default="", help="Custom output CSV path")
    args = parser.parse_args()

    # Ensure local test server is running for browser tasks
    try:
        from evals import test_server
        test_server.ensure_server_running()
    except Exception:
        pass

    tasks_dir = Path(__file__).resolve().parent / "tasks"
    all_task_files = sorted(tasks_dir.glob("*.py"))
    all_task_files = [f for f in all_task_files if f.name != "common.py"]

    selected_files = []
    if args.tasks == "all":
        selected_files = all_task_files
    elif args.tasks == "smoke":
        selected_files = all_task_files[:3]
    else:
        task_names = [t.strip().lower() for t in args.tasks.split(",")]
        for tf in all_task_files:
            if tf.stem.lower() in task_names:
                selected_files.append(tf)

    if not selected_files:
        print("[Error] No matching task files found.")
        sys.exit(1)

    print("=" * 70)
    print("  EVALUATION SUITE LAUNCH")
    print(f"  Agent:         Baseline {args.agent}")
    print(f"  Perturbation:  {args.perturb}")
    print(f"  Tasks:         {len(selected_files)}")
    print(f"  Repeats:       {args.repeats}")
    print(f"  Base Seed:     {args.seed}")
    print("=" * 70)

    # Determine output path
    results_dir = Path(__file__).resolve().parent.parent / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    if args.output:
        out_csv = Path(args.output)
    else:
        out_csv = results_dir / f"raw_{args.agent.lower()}_{args.perturb.lower()}.csv"

    fieldnames = [
        "task_id",
        "app",
        "agent",
        "perturb_level",
        "seed",
        "repeat",
        "success",
        "steps",
        "seconds",
        "stop_reason",
        "trace_dir",
        "timestamp",
    ]

    # Open CSV and write header immediately
    csv_file = open(out_csv, "w", newline="", encoding="utf-8")
    writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
    writer.writeheader()
    csv_file.flush()

    all_rows: List[Dict] = []
    for tf in selected_files:
        mod = load_task_module(tf)
        for r_idx in range(1, args.repeats + 1):
            print(
                f"[{mod.id}] Repeat {r_idx}/{args.repeats} (seed={args.seed + r_idx * 17}) "
                f"under perturb={args.perturb}..."
            )
            try:
                row = run_single_eval_run(
                    mod,
                    agent_name=args.agent,
                    perturb_level=args.perturb,
                    seed=args.seed,
                    repeat_idx=r_idx,
                )
            except Exception as e:
                print(f"[Run Exception] {e}")
                row = {
                    "task_id": mod.id,
                    "app": getattr(mod, "app", "unknown"),
                    "agent": args.agent,
                    "perturb_level": args.perturb,
                    "seed": args.seed,
                    "repeat": r_idx,
                    "success": False,
                    "steps": 0,
                    "seconds": 0.0,
                    "stop_reason": f"error: {e}",
                    "trace_dir": "none",
                    "timestamp": datetime.utcnow().isoformat(),
                }

            all_rows.append(row)
            writer.writerow(row)
            csv_file.flush()
            status_tag = "PASS" if row["success"] else "FAIL"
            print(f"   -> Result: [{status_tag}] in {row['steps']} steps, {row['seconds']}s ({row['stop_reason']})")

    csv_file.close()

    print(f"\n[Run Suite] Results successfully saved to: {out_csv}")

    # Generate and print summary
    summary = summarize_results_csv(out_csv)
    print_summary_card(summary)


if __name__ == "__main__":
    main()
