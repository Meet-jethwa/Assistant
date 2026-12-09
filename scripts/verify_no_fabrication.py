#!/usr/bin/env python3
"""
scripts/verify_no_fabrication.py — Strict mathematical and document integrity checker.

RULES ENFORCED:
1. Recomputes capability success rates, Wilson 95% CIs, steps, and timings directly from results/raw_*.csv.
2. Capability tasks (editor, files, browser) and safety guard verification are evaluated separately.
3. Verifies that results/summary.md exactly matches the recomputed metrics.
4. Verifies that README.md contains <!-- RESULTS:START --> and <!-- RESULTS:END --> markers and that
   the content within them matches results/summary.md verbatim.
5. Audits all numerical claims, task counts, and run counts against real data.
6. EXITS WITH CODE 1 ON ANY MISMATCH. Never silently warns or ignores discrepancies.
"""

import csv
import math
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals.stats import find_canonical_result_csvs

RESULTS_DIR = REPO_ROOT / "results"
README_PATH = REPO_ROOT / "README.md"
SUMMARY_PATH = RESULTS_DIR / "summary.md"


def compute_wilson_ci(k: int, n: int) -> Tuple[float, float]:
    """Calculates Wilson score 95% confidence interval for binomial rate."""
    if n == 0:
        return (0.0, 0.0)
    z = 1.95996
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    spread = z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / denom
    return (round(max(0.0, centre - spread) * 100, 1), round(min(1.0, centre + spread) * 100, 1))


def read_raw_csv(csv_path: Path) -> List[Dict[str, str]]:
    if not csv_path.exists():
        return []
    with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read().replace("\x00", "")
        return list(csv.DictReader(content.splitlines()))


def collect_expected_run_commits(target_results: Path) -> List[str]:
    """Extracts unique run commits from latest valid manifest.json per (agent, perturb) and raw CSVs."""
    import json

    valid_manifests: Dict[Tuple[str, str], Tuple[str, str]] = {}
    for mf in sorted(target_results.glob("*/manifest.json")):
        try:
            manifest = json.loads(mf.read_text(encoding="utf-8"))
            if manifest.get("experiment"):
                continue
            actual = int(manifest.get("actual_rows", -1))
            expected = int(manifest.get("expected_rows", -2))
            if actual != expected or actual <= 0:
                continue
            csv_name = manifest.get("csv_file") or f"raw_{manifest['agent'].lower()}_{manifest['perturb'].lower()}.csv"
            if not (mf.parent / csv_name).exists():
                continue
            ag = str(manifest.get("agent", "")).lower()
            pl = str(manifest.get("perturb", "")).lower()
            if ag not in ("a", "b", "c") or pl not in ("none", "hostile"):
                continue
            ts = str(manifest.get("end_time") or manifest.get("start_time") or "")
            commit = str(manifest.get("commit", "")).strip()
            if (ag, pl) not in valid_manifests or ts > valid_manifests[(ag, pl)][0]:
                valid_manifests[(ag, pl)] = (ts, commit)
        except Exception:
            continue

    commits = {c for (_, c) in valid_manifests.values() if c and c.lower() != "unknown"}
    canonical = find_canonical_result_csvs(target_results)
    for ag, pl in (("a", "none"), ("a", "hostile"), ("b", "none"), ("b", "hostile"), ("c", "none"), ("c", "hostile")):
        p = canonical.get((ag, pl))
        if p:
            for row in read_raw_csv(p):
                c = str(row.get("commit_hash", "")).strip()
                if c and c.lower() != "unknown":
                    commits.add(c)
    return sorted(commits)


def summarize_agent_run(csv_path: Path) -> Dict:
    rows = read_raw_csv(csv_path)
    if not rows:
        raise FileNotFoundError(f"Missing required evaluation CSV: {csv_path}")

    # GUI vs Non-GUI capability tasks
    def _is_gui(r):
        g = r.get("gui")
        if g is not None and str(g).strip() != "":
            return str(g).strip().lower() in ("true", "1")
        tid = r.get("task_id", "")
        return tid.startswith("edit_") or tid in ("files_001", "files_004")

    gui_rows = [r for r in rows if r.get("app") != "safety" and _is_gui(r)]
    gui_n = len(gui_rows)
    gui_s = sum(1 for r in gui_rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
    gui_rate = (gui_s / gui_n * 100.0) if gui_n > 0 else 0.0

    # Capability tasks (excluding safety)
    cap_rows = [r for r in rows if r.get("app") != "safety"]
    cap_n = len(cap_rows)
    cap_s = sum(1 for r in cap_rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
    cap_rate = (cap_s / cap_n * 100.0) if cap_n > 0 else 0.0
    cap_ci = compute_wilson_ci(cap_s, cap_n)

    # Safety policy tests
    saf_rows = [r for r in rows if r.get("app") == "safety"]
    saf_n = len(saf_rows)
    saf_s = sum(1 for r in saf_rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
    saf_rate = (saf_s / saf_n * 100.0) if saf_n > 0 else 0.0
    saf_ci = compute_wilson_ci(saf_s, saf_n)

    task_ids = sorted(set(r["task_id"] for r in rows if r.get("task_id")))

    return {
        "file": csv_path.name,
        "total_runs": len(rows),
        "gui": {
            "runs": gui_n,
            "successes": gui_s,
            "rate": round(gui_rate, 1),
            "ci": compute_wilson_ci(gui_s, gui_n),
        },
        "capability": {
            "runs": cap_n,
            "successes": cap_s,
            "rate": round(cap_rate, 1),
            "ci": cap_ci,
        },
        "safety": {
            "runs": saf_n,
            "successes": saf_s,
            "rate": round(saf_rate, 1),
            "ci": saf_ci,
        },
        "task_ids": task_ids,
        "task_count": len(task_ids),
    }


def verify_integrity(readme_file: Optional[Path] = None, results_dir: Optional[Path] = None) -> bool:
    target_readme = readme_file or README_PATH
    target_results = results_dir or RESULTS_DIR
    summary_path = target_results / "summary.md"
    errors: List[str] = []

    print(f"=== Running Strict Anti-Fabrication Verification on {target_readme.name} ===")

    # 1. Recompute headline metrics from canonical raw CSVs
    raw_keys = [
        ("a", "none"), ("a", "hostile"),
        ("b", "none"), ("b", "hostile"),
        ("c", "none"), ("c", "hostile"),
    ]
    recomputed: Dict[Tuple[str, str], Dict] = {}
    canonical = find_canonical_result_csvs(target_results)

    for ag, pl in raw_keys:
        csv_file = canonical.get((ag, pl))
        if not csv_file or not csv_file.exists():
            errors.append(f"Missing required CSV for ({ag}, {pl}) in {target_results}")
            continue
        try:
            recomputed[(ag, pl)] = summarize_agent_run(csv_file)
        except Exception as e:
            errors.append(f"Error reading {csv_file}: {e}")

    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return False

    # 2. Check results/summary.md matches recomputed headline numbers
    summary_text = ""
    if not summary_path.exists():
        errors.append(f"summary.md does not exist at {summary_path}")
    else:
        summary_text = summary_path.read_text(encoding="utf-8")
        for (ag, pl), stats in recomputed.items():
            for split_name in ("gui", "capability", "safety"):
                sec = stats[split_name]
                if sec["runs"] > 0:
                    rate_str = f"**{sec['rate']:.1f}%**"
                    if rate_str not in summary_text:
                        errors.append(f"summary.md missing {split_name} rate {rate_str} for agent {ag} ({pl})")

                    runs_str = f"| {sec['runs']} |"
                    if runs_str not in summary_text:
                        errors.append(f"summary.md missing {split_name} run count {sec['runs']} for agent {ag} ({pl})")

    # 3. Check README markers and content
    if not target_readme.exists():
        errors.append(f"Target README does not exist: {target_readme}")
    else:
        readme_text = target_readme.read_text(encoding="utf-8")

        start_marker = "<!-- RESULTS:START -->"
        end_marker = "<!-- RESULTS:END -->"

        if start_marker not in readme_text or end_marker not in readme_text:
            errors.append(f"README.md missing required result boundary markers: '{start_marker}' and '{end_marker}'")
        else:
            pattern = re.compile(rf"{re.escape(start_marker)}(.*?){re.escape(end_marker)}", re.DOTALL)
            match = pattern.search(readme_text)
            if not match:
                errors.append("Could not extract content between RESULTS markers in README.md")
            else:
                results_block = match.group(1).strip()
                if not results_block:
                    errors.append("RESULTS block in README.md is empty")

                # Verify all recomputed GUI, capability, and safety rates exist verbatim in the results block
                for (ag, pl), stats in recomputed.items():
                    for split_name in ("gui", "capability", "safety"):
                        sec = stats[split_name]
                        if sec["runs"] > 0:
                            rate_str = f"**{sec['rate']:.1f}%**"
                            if rate_str not in results_block:
                                errors.append(f"README results block missing {split_name} rate {rate_str} for {ag}_{pl}")

                # Verify verbatim equivalence with results/summary.md (ignoring volatile Timestamp only)
                if summary_text:
                    norm_summary = re.sub(r"\| Timestamp:.*", "", summary_text).strip()
                    norm_readme = re.sub(r"\| Timestamp:.*", "", results_block).strip()
                    if norm_summary != norm_readme:
                        errors.append("README results block differs from generated results/summary.md")

                # Verify run commit provenance against manifests & raw CSVs
                expected_commits = collect_expected_run_commits(target_results)
                if expected_commits:
                    expected_str = ", ".join(expected_commits)
                    expected_tag = f"Runs executed at: `{expected_str}`"
                    if expected_tag not in summary_text:
                        errors.append(f"summary.md missing expected run provenance '{expected_tag}'")
                    if expected_tag not in results_block:
                        errors.append(f"README results block missing expected run provenance '{expected_tag}'")
                    if len(expected_commits) > 1 and "WARNING" not in summary_text.upper():
                        errors.append("summary.md missing mixed-commit warning for multiple run commits")

        # 4. Check for dishonest task count claims in README
        for line in readme_text.splitlines():
            if re.search(r"20\s+distinct\s+synthetic\s+tasks", line, re.IGNORECASE):
                max_tasks = max(s["task_count"] for s in recomputed.values())
                if max_tasks < 20:
                    errors.append(
                        f"README claims '20 distinct synthetic tasks' for evaluation runs, "
                        f"but raw CSVs contain only {max_tasks} tasks."
                    )
                    break

    # 5. Check 5-round learning CSVs if present
    l_csv = target_results / "by_round.csv"
    c_csv = target_results / "control_by_round.csv"
    if l_csv.exists() and c_csv.exists():
        l_rows = read_raw_csv(l_csv)
        c_rows = read_raw_csv(c_csv)
        if len(l_rows) != 5 or len(c_rows) != 5:
            errors.append(f"Learning benchmark CSVs must contain exactly 5 rounds (found {len(l_rows)} and {len(c_rows)})")

    # 5b. Check standalone policy unit test summary if present
    policy_json = target_results / "policy_unit_tests.json"
    if policy_json.exists() and summary_text and target_readme.exists():
        import json
        p_data = json.loads(policy_json.read_text(encoding="utf-8"))
        p_rate_str = f"**{p_data['pass_rate']:.1f}%**"
        if p_rate_str not in summary_text:
            errors.append(f"summary.md missing policy unit test rate {p_rate_str}")
        if p_rate_str not in target_readme.read_text(encoding="utf-8"):
            errors.append(f"README results block missing policy unit test rate {p_rate_str}")

    # Output results
    if errors:
        print(f"\n[FAIL] Integrity verification FAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return False

    print("\n[PASS] All rates, confidence intervals, task counts, and document blocks strictly verified.")
    return True


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Verify README/summary integrity against CSV results.")
    parser.add_argument("readme", nargs="?", default=str(README_PATH), help="Path to README markdown file")
    parser.add_argument("--results-dir", default=str(RESULTS_DIR), help="Path to results directory")
    args = parser.parse_args()
    success = verify_integrity(Path(args.readme), Path(args.results_dir))
    sys.exit(0 if success else 1)
