"""
stats.py — Statistical aggregation and 95% confidence interval calculations.

Why this file exists:
Provides rigorous empirical metrics across runs. Never relies on single-run anecdotes.
Computes:
- Success rate (% mean)
- 95% Wilson score confidence interval or normal CI for success rates
- Mean steps and standard deviation
- Mean execution time and standard deviation
"""

import csv
import math
from pathlib import Path
from typing import Dict, List, Tuple

AGENT_LABELS: Dict[str, str] = {
    "A": "Agent A (Scripted Replay)",
    "A+": "Agent A+ (Scripted + Popup Dismissal)",
    "A-REL": "Agent A-rel (Scripted + wmctrl Relative Coords)",
    "A-REL+": "Agent A-rel+ (Scripted + wmctrl Relative Coords + Popup Dismissal)",
    "B": "Agent B (Semantic Locators)",
    "C": "Agent C (Adaptive Learning)",
}


def get_agent_label(agent_name: str) -> str:
    """Returns canonical human-readable display label for agent variant A/B/C."""
    key = (agent_name or "").strip().upper()
    return AGENT_LABELS.get(key, f"Agent {key}")


def find_canonical_result_csvs(results_dir: Path) -> Dict[Tuple[str, str], Path]:
    """Resolves the latest valid canonical raw CSV per (agent, perturb) from run_*/manifest.json.

    Falls back to flat `results_dir/raw_<agent>_<perturb>.csv` only if no valid manifest exists.
    """
    import json

    valid_runs: Dict[Tuple[str, str], Tuple[str, Path]] = {}
    for mf in sorted(results_dir.glob("*/manifest.json")):
        try:
            manifest = json.loads(mf.read_text(encoding="utf-8"))
            if manifest.get("experiment"):
                continue
            actual = int(manifest.get("actual_rows", -1))
            expected = int(manifest.get("expected_rows", -2))
            if actual != expected or actual <= 0:
                continue
            ag = str(manifest.get("agent", "")).lower()
            pl = str(manifest.get("perturb", "")).lower()
            if ag not in ("a", "b", "c") or pl not in ("none", "hostile"):
                continue
            csv_name = manifest.get("csv_file") or f"raw_{ag}_{pl}.csv"
            csv_path = mf.parent / csv_name
            if not csv_path.exists():
                continue
            ts = str(manifest.get("end_time") or manifest.get("start_time") or "")
            if (ag, pl) not in valid_runs or ts > valid_runs[(ag, pl)][0]:
                valid_runs[(ag, pl)] = (ts, csv_path)
        except Exception:
            continue

    result_map: Dict[Tuple[str, str], Path] = {k: p for k, (_, p) in valid_runs.items()}
    for ag in ("a", "b", "c"):
        for pl in ("none", "hostile"):
            if (ag, pl) not in result_map:
                top_csv = results_dir / f"raw_{ag}_{pl}.csv"
                if top_csv.exists():
                    result_map[(ag, pl)] = top_csv
    return result_map


def compute_wilson_score_interval(successes: int, total: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Calculates Wilson score interval for binomial proportions."""
    if total == 0:
        return (0.0, 0.0)
    z = 1.95996  # 95% normal quantile
    p = successes / total
    denom = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denom
    spread = z * math.sqrt((p * (1 - p) + z**2 / (4 * total)) / total) / denom
    lower = max(0.0, centre - spread)
    upper = min(1.0, centre + spread)
    return (round(lower * 100, 2), round(upper * 100, 2))


def compute_fisher_exact_p(
    succ_a: int,
    tot_a: int,
    succ_b: int,
    tot_b: int,
) -> float:
    """Computes two-sided Fisher's exact test p-value for two binomial counts."""
    if tot_a <= 0 or tot_b <= 0:
        return 1.0
    col1 = succ_a + succ_b
    n_total = tot_a + tot_b
    lo = max(0, col1 - tot_b)
    hi = min(tot_a, col1)
    denom = math.comb(n_total, col1)
    if denom == 0:
        return 1.0
    obs_num = math.comb(tot_a, succ_a) * math.comb(tot_b, col1 - succ_a)
    tail_num = 0
    for x in range(lo, hi + 1):
        num = math.comb(tot_a, x) * math.comb(tot_b, col1 - x)
        if num <= obs_num:
            tail_num += num
    return min(1.0, tail_num / denom)


def compute_mean_and_std(values: List[float]) -> Tuple[float, float]:
    """Returns (mean, sample_std) for numeric list."""
    if not values:
        return (0.0, 0.0)
    n = len(values)
    mean = sum(values) / n
    if n <= 1:
        return (round(mean, 2), 0.0)
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    return (round(mean, 2), round(math.sqrt(var), 2))


def summarize_results_csv(csv_path: Path) -> Dict:
    """Reads a raw results CSV and computes overall and per-app summary statistics."""
    if not csv_path.exists():
        return {}

    rows: List[Dict] = []
    with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read().replace("\x00", "")
        reader = csv.DictReader(content.splitlines())
        for r in reader:
            if r:
                rows.append(r)

    if not rows:
        return {}

    total_runs = len(rows)
    successes = sum(1 for r in rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
    success_rate = (successes / total_runs * 100) if total_runs else 0.0
    ci_low, ci_high = compute_wilson_score_interval(successes, total_runs)

    steps_list = [float(r.get("steps", 0)) for r in rows if r.get("steps")]
    secs_list = [float(r.get("seconds", 0)) for r in rows if r.get("seconds")]

    mean_steps, std_steps = compute_mean_and_std(steps_list)
    mean_secs, std_secs = compute_mean_and_std(secs_list)

    # Per-app breakdown
    app_stats: Dict[str, Dict] = {}
    apps = sorted(set(r.get("app", "unknown") for r in rows))
    for a in apps:
        app_rows = [r for r in rows if r.get("app") == a]
        a_tot = len(app_rows)
        a_suc = sum(1 for r in app_rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
        a_rate = (a_suc / a_tot * 100) if a_tot else 0.0
        a_ci = compute_wilson_score_interval(a_suc, a_tot)
        a_steps = [float(r.get("steps", 0)) for r in app_rows]
        a_secs = [float(r.get("seconds", 0)) for r in app_rows]
        m_st, s_st = compute_mean_and_std(a_steps)
        m_sc, s_sc = compute_mean_and_std(a_secs)
        app_stats[a] = {
            "total": a_tot,
            "successes": a_suc,
            "rate": round(a_rate, 2),
            "ci": a_ci,
            "mean_steps": m_st,
            "std_steps": s_st,
            "mean_secs": m_sc,
            "std_secs": s_sc,
        }

    return {
        "file": str(csv_path),
        "total_runs": total_runs,
        "successes": successes,
        "success_rate": round(success_rate, 2),
        "ci_95": (ci_low, ci_high),
        "mean_steps": mean_steps,
        "std_steps": std_steps,
        "mean_seconds": mean_secs,
        "std_seconds": std_secs,
        "apps": app_stats,
    }


def print_summary_card(summary: Dict) -> None:
    """Pretty prints summary stats card to stdout."""
    if not summary:
        print("[Stats] No results to summarize.")
        return

    print("\n" + "=" * 70)
    print(f"  RESULTS SUMMARY: {Path(summary['file']).name}")
    print("=" * 70)
    print(f"Total Runs:       {summary['total_runs']}")
    print(
        f"Success Rate:     {summary['success_rate']:.1f}%  "
        f"(95% CI: [{summary['ci_95'][0]:.1f}%, {summary['ci_95'][1]:.1f}%])"
    )
    print(f"Steps (mean±std): {summary['mean_steps']:.1f} ± {summary['std_steps']:.1f}")
    print(f"Time (mean±std):  {summary['mean_seconds']:.2f}s ± {summary['std_seconds']:.2f}s")
    print("-" * 70)
    print(f"{'App':<15} {'Runs':<8} {'Passed':<8} {'Success Rate':<15} {'Steps (mean)':<12}")
    print("-" * 70)
    for app_name, st in summary["apps"].items():
        print(
            f"{app_name:<15} {st['total']:<8} {st['successes']:<8} "
            f"{st['rate']:>5.1f}% [{st['ci'][0]:.0f}-{st['ci'][1]:.0f}%]  "
            f"{st['mean_steps']:>5.1f}"
        )
    print("=" * 70 + "\n")
