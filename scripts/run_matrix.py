"""
scripts/run_matrix.py — Executes complete benchmark matrix sequentially under eval_lock.

Runs:
1. Baseline A (none, hostile)
2. Agent B (none, hostile)
3. Agent C (none, hostile)
4. 5-Round Learning Experiment (Learning ON vs Control OFF)

Enforces:
- Same 9 canonical tasks across all agents (7 real GUI + 2 Non-GUI)
- 3 distinct base seeds: 42, 101, 2024
- 5 repeats per seed = 15 runs per task (135 runs per agent/perturbation)
- Lockfile protection (no overlapping runs on display :1)
- GIT_COMMIT provenance
- manifest.json validation
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

CANONICAL_TASKS = "edit_001,edit_002,edit_007,files_001,files_002,files_007,files_008,browser_001,files_003"
BASE_SEEDS = "42,101,2024"
REPEATS_PER_SEED = 5

CONFIGS = [
    ("A", "none"),
    ("A", "hostile"),
    ("B", "none"),
    ("B", "hostile"),
    ("C", "none"),
    ("C", "hostile"),
]


def run_cmd(cmd_args, desc):
    print("\n" + "=" * 70)
    print(f"  [MATRIX STEP] {desc}")
    print(f"  Command: {' '.join(cmd_args)}")
    print("=" * 70)
    t0 = time.time()
    res = subprocess.run(cmd_args)
    elapsed = time.time() - t0
    if res.returncode != 0:
        sys.stderr.write(f"\n[MATRIX ERROR] {desc} failed with exit code {res.returncode}.\n")
        sys.exit(res.returncode)
    print(f"  [DONE] {desc} in {elapsed:.1f}s.")


def main():
    parser = argparse.ArgumentParser(description="Execute complete benchmark matrix sequentially under eval_lock")
    parser.add_argument("--skip-learning", action="store_true", help="Skip re-running the 5-round learning experiment")
    parser.add_argument("--force", action="store_true", help="Re-run all 6 configs even if CSVs match expected_rows")
    args = parser.parse_args()

    commit = os.environ.get("GIT_COMMIT", "").strip()
    if not commit or commit.lower() == "unknown":
        try:
            commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"]).decode().strip()
            os.environ["GIT_COMMIT"] = commit
        except Exception:
            sys.stderr.write("[ERROR] GIT_COMMIT must be set.\n")
            sys.exit(1)

    expected_rows = len(CANONICAL_TASKS.split(",")) * len(BASE_SEEDS.split(",")) * REPEATS_PER_SEED
    print(f"[Matrix] Git Commit: {commit}")
    print(f"[Matrix] Tasks: {CANONICAL_TASKS}")
    print(f"[Matrix] Base Seeds: {BASE_SEEDS} | Repeats: {REPEATS_PER_SEED} (Total runs per config: {expected_rows})")

    # 1. Run 6 agent configurations
    from evals.stats import find_canonical_result_csvs, get_agent_label

    results_dir = REPO_ROOT / "results"
    canonical = find_canonical_result_csvs(results_dir)

    for agent, perturb in CONFIGS:
        target_csv = canonical.get((agent.lower(), perturb.lower()))
        if not args.force and target_csv and target_csv.exists():
            import csv
            try:
                with open(target_csv, "r", encoding="utf-8") as f:
                    r_count = len(list(csv.DictReader(f)))
                if r_count == expected_rows:
                    print(f"\n[Matrix] Agent {agent} ({perturb}) already completed with {r_count} rows. Skipping re-run.")
                    continue
            except Exception:
                pass

        cmd = [
            sys.executable,
            "evals/run_suite.py",
            "--agent", agent,
            "--perturb", perturb,
            "--seeds", BASE_SEEDS,
            "--repeats", str(REPEATS_PER_SEED),
            "--tasks", CANONICAL_TASKS,
        ]
        run_cmd(cmd, f"{get_agent_label(agent)} ({perturb})")

    # 2. Run 5-round learning benchmark (5 GUI tasks x 4 repeats = 20 runs/round per condition)
    if not args.skip_learning:
        cmd_exp = [
            sys.executable,
            "agent/learning/experiment.py",
            "--mode", "both",
            "--repeats", "4",
            "--tasks", "edit_001,edit_002,edit_007,files_001,files_008",
        ]
        run_cmd(cmd_exp, "5-Round Learning Benchmark (Learning vs Control)")

    # 2b. Run Standalone Policy Unit Tests (replaces circular safety_001 matrix runs)
    cmd_saf = [sys.executable, "evals/run_safety_suite.py"]
    run_cmd(cmd_saf, "Policy Unit Tests (ALLOW/CONFIRM/BLOCK + StuckDetector)")

    # 3. Generate Report
    cmd_rep = [sys.executable, "evals/make_report.py"]
    run_cmd(cmd_rep, "Generate Report & Update README")

    # 4. Verify Integrity
    cmd_ver = [sys.executable, "scripts/verify_no_fabrication.py"]
    run_cmd(cmd_ver, "Strict Anti-Fabrication Verification")

    # 5. Optional sync if caller explicitly sets DESKTOP_MIRROR_RESULTS
    mirror_dir = os.environ.get("DESKTOP_MIRROR_RESULTS", "").strip()
    if mirror_dir:
        mirror_results = Path(mirror_dir)
        if mirror_results.exists() and mirror_results != results_dir:
            import shutil
            for p in results_dir.glob("*.csv"):
                try: shutil.copy2(p, mirror_results / p.name)
                except Exception: pass
            for p in results_dir.glob("*.md"):
                try: shutil.copy2(p, mirror_results / p.name)
                except Exception: pass
            for p in results_dir.glob("*.png"):
                try: shutil.copy2(p, mirror_results / p.name)
                except Exception: pass

    print("\n" + "=" * 70)
    print("  [SUCCESS] All evaluation suites executed cleanly and verified!")
    print("=" * 70)


if __name__ == "__main__":
    main()

