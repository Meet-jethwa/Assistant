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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.core.loop import run_agent_loop
from evals.perturb import (
    apply_pre_run_environment,
    generate_perturbation,
    maybe_spawn_popup,
)
from evals.stats import print_summary_card, summarize_results_csv


import json
from evals.lock import eval_lock


def get_git_commit_hash() -> str:
    """Retrieves current short git commit hash for evaluation provenance.

    Fails loudly if unset or unknown to satisfy provenance requirement.
    """
    env_commit = os.environ.get("GIT_COMMIT", "").strip()
    if env_commit and env_commit.lower() != "unknown":
        return env_commit

    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        c = out.decode("utf-8").strip()
        if c:
            return c
    except Exception:
        pass

    raise RuntimeError(
        "PROVENANCE ERROR: GIT_COMMIT environment variable is unset or unknown. "
        "Every evaluation run requires provenance tracking. "
        "Pass GIT_COMMIT (e.g. -e GIT_COMMIT=$(git rev-parse --short HEAD))."
    )


def reset_fake_computer_state():
    """Resets desktop windows, caches, and GUI focus safely."""
    from evals.tasks.common import clean_mousepad_cache, clean_process

    for proc in ["mousepad", "gedit", "thunar", "firefox", "zenity", "xfce4-appfinder"]:
        clean_process(proc)

    clean_mousepad_cache()
    sessions_dir = Path.home() / ".cache" / "sessions"
    if sessions_dir.exists():
        shutil.rmtree(sessions_dir, ignore_errors=True)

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
        return ScriptedReplayAgent(task_id=task_id, app=app, dismiss_popups=False)

    elif agent_name in ("A+", "A_PLUS"):
        from agent.baselines.scripted_replay import ScriptedReplayAgent
        return ScriptedReplayAgent(task_id=task_id, app=app, dismiss_popups=True)

    elif agent_name == "B":
        from agent.core.planner import SemanticSkillAgent
        return SemanticSkillAgent(task_id=task_id, app=app, use_learning=False)

    elif agent_name == "C":
        from agent.core.planner import SemanticSkillAgent
        return SemanticSkillAgent(task_id=task_id, app=app, use_learning=True)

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

    actual_seed = seed + repeat_idx * 17
    ctx = generate_perturbation(level=perturb_level, seed=actual_seed)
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
        "gui": getattr(task_mod, "gui", False),
        "agent": agent_name.upper(),
        "perturb_level": perturb_level.lower(),
        "seed": actual_seed,
        "repeat": repeat_idx,
        "success": bool(passed),
        "steps": loop_result.steps,
        "seconds": loop_result.seconds,
        "stop_reason": loop_result.stopped_reason or "completed",
        "trace_dir": f"traces/{loop_result.run_id}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "commit_hash": get_git_commit_hash(),
    }


def main():
    parser = argparse.ArgumentParser(description="Evaluate Computer Agent")
    parser.add_argument("--agent", choices=["A", "A+", "B", "C"], default="A", help="Agent variant to test")
    parser.add_argument(
        "--perturb",
        choices=["none", "mild", "hostile", "severe"],
        default="none",
        help="Perturbation environment level",
    )
    parser.add_argument("--repeats", type=int, default=5, help="Number of repetitions per task per base seed")
    parser.add_argument("--seed", type=int, default=42, help="Single base random seed")
    parser.add_argument("--seeds", type=str, default="", help="Comma-separated base seeds (e.g. '42,101,2024')")
    parser.add_argument(
        "--tasks",
        type=str,
        default="all",
        help="Comma-separated task IDs, or 'all', or 'smoke' (first 3 tasks)",
    )
    parser.add_argument("--output", type=str, default="", help="Custom output CSV path")
    parser.add_argument("--run-id", type=str, default="", help="Custom unique run ID directory")
    args = parser.parse_args()

    # Step 1: Single-instance display lock (refuses to start if concurrent run active)
    with eval_lock():
        start_dt = datetime.now(timezone.utc)
        commit_hash = get_git_commit_hash()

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

        # Ensure local test server is running when browser/safety web tasks are selected
        needs_server = any(tf.stem.startswith(("browser_", "safety_002")) for tf in selected_files)
        from evals import test_server
        try:
            test_server.ensure_server_running()
        except Exception as e:
            if needs_server:
                raise RuntimeError(f"Offline fixture HTTP server failed to start for web tasks: {e}") from e
            print(f"[Warn] Local test server skipped (no browser tasks selected): {e}")

        # Base seeds parsing (Requirement 9: support distinct base seeds)
        if args.seeds.strip():
            base_seeds = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
        else:
            base_seeds = [args.seed]

        expected_rows = len(selected_files) * len(base_seeds) * args.repeats

        from evals.stats import get_agent_label

        print("=" * 70)
        print("  EVALUATION SUITE LAUNCH")
        print(f"  Agent:         {get_agent_label(args.agent)}")
        print(f"  Perturbation:  {args.perturb}")
        print(f"  Tasks:         {len(selected_files)}")
        print(f"  Base Seeds:    {base_seeds}")
        print(f"  Repeats/Seed:  {args.repeats}")
        print(f"  Expected Rows: {expected_rows}")
        print(f"  Git Commit:    {commit_hash}")
        print("=" * 70)

        # Determine output directory and file (Requirement 2: No overwrites, write to results/<run_id>/)
        results_dir = Path(__file__).resolve().parent.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        if args.run_id:
            run_id = args.run_id
        else:
            run_id = f"run_{start_dt.strftime('%Y%m%d_%H%M%S')}_{args.agent.lower()}_{args.perturb.lower()}"

        if args.output:
            out_csv = Path(args.output)
            out_csv.parent.mkdir(parents=True, exist_ok=True)
            run_dir = out_csv.parent
        else:
            run_dir = results_dir / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            out_csv = run_dir / f"raw_{args.agent.lower()}_{args.perturb.lower()}.csv"

        fieldnames = [
            "task_id",
            "app",
            "gui",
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
            "commit_hash",
        ]

        csv_file = open(out_csv, "w", newline="", encoding="utf-8")
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        csv_file.flush()

        all_rows: List[Dict] = []
        for tf in selected_files:
            mod = load_task_module(tf)
            for b_seed in base_seeds:
                for r_idx in range(1, args.repeats + 1):
                    actual_seed = b_seed + r_idx * 17
                    print(
                        f"[{mod.id}] BaseSeed {b_seed} | Repeat {r_idx}/{args.repeats} "
                        f"(actual_seed={actual_seed}) under perturb={args.perturb}..."
                    )
                    try:
                        row = run_single_eval_run(
                            mod,
                            agent_name=args.agent,
                            perturb_level=args.perturb,
                            seed=b_seed,
                            repeat_idx=r_idx,
                        )
                    except Exception as e:
                        print(f"[Run Exception] {e}")
                        row = {
                            "task_id": mod.id,
                            "app": getattr(mod, "app", "unknown"),
                            "gui": getattr(mod, "gui", False),
                            "agent": args.agent,
                            "perturb_level": args.perturb,
                            "seed": actual_seed,
                            "repeat": r_idx,
                            "success": False,
                            "steps": 0,
                            "seconds": 0.0,
                            "stop_reason": f"error: {e}",
                            "trace_dir": "none",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "commit_hash": commit_hash,
                        }

                    all_rows.append(row)
                    writer.writerow(row)
                    csv_file.flush()
                    status_tag = "PASS" if row["success"] else "FAIL"
                    print(f"   -> Result: [{status_tag}] in {row['steps']} steps, {row['seconds']}s ({row['stop_reason']})")

        csv_file.close()

        # Write manifest.json for complete provenance and row verification
        end_dt = datetime.now(timezone.utc)
        manifest = {
            "run_id": run_id,
            "agent": args.agent.upper(),
            "perturb": args.perturb.lower(),
            "tasks": [tf.stem for tf in selected_files],
            "base_seeds": base_seeds,
            "repeats_per_seed": args.repeats,
            "expected_rows": expected_rows,
            "actual_rows": len(all_rows),
            "commit": commit_hash,
            "start_time": start_dt.isoformat(),
            "end_time": end_dt.isoformat(),
            "csv_file": out_csv.name,
        }
        manifest_path = run_dir / "manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, indent=2)

        # Mirror to top-level raw_<agent>_<perturb>.csv only for standard runs (not custom --output diagnostics)
        if not args.output:
            top_dest = results_dir / f"raw_{args.agent.lower()}_{args.perturb.lower()}.csv"
            try:
                shutil.copy2(out_csv, top_dest)
            except Exception:
                pass

        print(f"\n[Run Suite] Results saved to: {out_csv}")
        print(f"[Run Suite] Manifest saved to: {manifest_path}")

        if len(all_rows) != expected_rows:
            sys.stderr.write(
                f"[WARNING] Row count mismatch! Expected {expected_rows}, got {len(all_rows)}.\n"
            )

        # Generate and print summary
        summary = summarize_results_csv(out_csv)
        print_summary_card(summary)


if __name__ == "__main__":
    main()
