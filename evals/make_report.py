"""
make_report.py — Generates honest evaluation reports and charts strictly from CSV files.

ABSOLUTE RULE:
NEVER fabricate, hardcode, estimate or illustrate any result.
Every number in summary.md, charts, or README is read directly from results/*.csv.
If a CSV file is missing, the report explicitly states 'Pending evaluation run'.
"""

import csv
import math
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
README_PATH = Path(__file__).resolve().parent.parent / "README.md"


def compute_wilson_ci(k: int, n: int) -> Tuple[float, float]:
    """Calculates Wilson score 95% confidence interval for binomial rate."""
    if n == 0:
        return (0.0, 0.0)
    z = 1.95996
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    spread = z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / denom
    return (round(max(0.0, centre - spread) * 100, 2), round(min(1.0, centre + spread) * 100, 2))


def read_raw_csv(csv_path: Path) -> List[Dict]:
    if not csv_path.exists():
        return []
    rows = []
    with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read().replace("\x00", "")
        reader = csv.DictReader(content.splitlines())
        for r in reader:
            if r:
                rows.append(r)
    return rows


def summarize_agent_run(csv_path: Path) -> Optional[Dict]:
    rows = read_raw_csv(csv_path)
    if not rows:
        return None

    n = len(rows)
    successes = sum(1 for r in rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
    rate = (successes / n * 100.0) if n > 0 else 0.0
    ci_low, ci_high = compute_wilson_ci(successes, n)

    steps_list = [float(r.get("steps", 0)) for r in rows if r.get("steps")]
    secs_list = [float(r.get("seconds", 0)) for r in rows if r.get("seconds")]

    mean_steps = sum(steps_list) / len(steps_list) if steps_list else 0.0
    mean_secs = sum(secs_list) / len(secs_list) if secs_list else 0.0

    # Per-app breakdown
    apps = sorted(set(r.get("app", "unknown") for r in rows))
    app_stats = {}
    for a in apps:
        a_rows = [r for r in rows if r.get("app") == a]
        a_n = len(a_rows)
        a_s = sum(1 for r in a_rows if str(r.get("success", "")).strip().lower() in ("true", "1"))
        a_rate = (a_s / a_n * 100.0) if a_n > 0 else 0.0
        a_ci = compute_wilson_ci(a_s, a_n)
        app_stats[a] = {
            "runs": a_n,
            "successes": a_s,
            "rate": round(a_rate, 1),
            "ci": a_ci,
        }

    # Stop reasons
    reasons = {}
    for r in rows:
        sr = r.get("stop_reason", "unknown")
        reasons[sr] = reasons.get(sr, 0) + 1

    return {
        "file": csv_path.name,
        "runs": n,
        "successes": successes,
        "rate": round(rate, 1),
        "ci": (ci_low, ci_high),
        "mean_steps": round(mean_steps, 1),
        "mean_seconds": round(mean_secs, 2),
        "apps": app_stats,
        "stop_reasons": reasons,
    }


def generate_learning_curve_plot(learning_csv: Path, control_csv: Path, output_png: Path) -> bool:
    """Generates matplotlib chart comparing learning ON vs control across rounds."""
    if not HAS_MATPLOTLIB:
        return False
    learn_rows = read_raw_csv(learning_csv)
    ctrl_rows = read_raw_csv(control_csv)

    if not learn_rows and not ctrl_rows:
        return False

    rounds = []
    learn_rates = []
    ctrl_rates = []

    # Aggregate by round
    for r in range(1, 6):
        l_subset = [x for x in learn_rows if str(x.get("round")) == str(r)]
        c_subset = [x for x in ctrl_rows if str(x.get("round")) == str(r)]

        if l_subset or c_subset:
            rounds.append(f"Round {r}")
            if l_subset and "success_rate" in l_subset[0]:
                l_rate = float(l_subset[0]["success_rate"])
            elif l_subset:
                l_suc = sum(1 for x in l_subset if str(x.get("success", "")).lower() in ("true", "1"))
                l_rate = (l_suc / len(l_subset) * 100.0)
            else:
                l_rate = 0.0
            learn_rates.append(l_rate)

            if c_subset and "success_rate" in c_subset[0]:
                c_rate = float(c_subset[0]["success_rate"])
            elif c_subset:
                c_suc = sum(1 for x in c_subset if str(x.get("success", "")).lower() in ("true", "1"))
                c_rate = (c_suc / len(c_subset) * 100.0)
            else:
                c_rate = 0.0
            ctrl_rates.append(c_rate)

    if not rounds:
        return False

    plt.figure(figsize=(8, 4.5), dpi=150)
    plt.plot(rounds, learn_rates, marker="o", color="#2563eb", linewidth=2.5, label="Agent C (Learning ON)")
    plt.plot(rounds, ctrl_rates, marker="s", color="#dc2626", linewidth=2.0, linestyle="--", label="Control (Learning OFF)")
    plt.title("Learning vs Control Under Hostile Perturbation", fontsize=12, fontweight="bold")
    plt.xlabel("Evaluation Round", fontsize=10)
    plt.ylabel("Success Rate (%)", fontsize=10)
    plt.ylim(0, 105)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(loc="lower right")
    plt.tight_layout()
    plt.savefig(output_png)
    plt.close()
    return True


def generate_summary_markdown() -> str:
    """Builds summary.md strictly from CSV files."""
    agents = ["a", "b", "c"]
    perturb_levels = ["none", "hostile"]

    summaries = {}
    for ag in agents:
        for pl in perturb_levels:
            f = RESULTS_DIR / f"raw_{ag}_{pl}.csv"
            res = summarize_agent_run(f)
            summaries[(ag, pl)] = res

    md = []
    md.append("# Verified Evaluation Report\n")
    md.append("> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.\n")
    md.append("## Three-Way Agent Comparison\n")
    md.append("| Agent | Perturbation | Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) |")
    md.append("|---|---|---|---|---|---|---|")

    agent_labels = {
        "a": "Baseline A (Scripted Replay)",
        "b": "Agent B (Semantic Locators)",
        "c": "Agent C (Adaptive Learning)",
    }

    for ag in agents:
        for pl in perturb_levels:
            s = summaries.get((ag, pl))
            label = f"{agent_labels[ag]} ({ag.upper()})"
            if s:
                ci_str = f"[{s['ci'][0]:.1f}%, {s['ci'][1]:.1f}%]"
                md.append(f"| {label} | {pl} | {s['runs']} | **{s['rate']:.1f}%** | {ci_str} | {s['mean_steps']} | {s['mean_seconds']} |")
            else:
                md.append(f"| {label} | {pl} | - | *Pending* | - | - | - |")

    md.append("\n## Per-App Breakdown\n")
    for ag in agents:
        for pl in perturb_levels:
            s = summaries.get((ag, pl))
            if s and s["apps"]:
                md.append(f"### {agent_labels[ag]} — Perturbation: {pl}\n")
                md.append("| Application | Runs | Passed | Success Rate | 95% CI |")
                md.append("|---|---|---|---|---|")
                for app_name, st in s["apps"].items():
                    ci_str = f"[{st['ci'][0]:.0f}%, {st['ci'][1]:.0f}%]"
                    md.append(f"| {app_name} | {st['runs']} | {st['successes']} | {st['rate']:.1f}% | {ci_str} |")
                md.append("")

    md.append("## Failure Analysis by Stop Reason\n")
    for (ag, pl), s in summaries.items():
        if s and s.get("stop_reasons"):
            md.append(f"**{agent_labels[ag]} ({pl}):**")
            for reason, cnt in s["stop_reasons"].items():
                md.append(f"- `{reason}`: {cnt} run(s)")
            md.append("")

    # 5-Round Learning Benchmark (Agent C vs Control)
    l_rows = read_raw_csv(RESULTS_DIR / "by_round.csv")
    c_rows = read_raw_csv(RESULTS_DIR / "control_by_round.csv")
    if l_rows or c_rows:
        md.append("## 5-Round Learning Benchmark (Hostile Perturbation)\n")
        md.append("Empirical comparison across 5 consecutive rounds under hostile perturbation.\n")
        md.append("| Round | Agent C Success Rate | Agent C 95% CI | Agent C Steps | Agent C Time (s) | Control Success Rate | Control 95% CI | Control Steps | Control Time (s) |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for r in range(1, 6):
            l = next((x for x in l_rows if str(x.get("round")) == str(r)), None)
            c = next((x for x in c_rows if str(x.get("round")) == str(r)), None)
            l_rate = f"**{float(l['success_rate']):.1f}%**" if l else "-"
            l_ci = f"[{float(l['ci_low']):.1f}%, {float(l['ci_high']):.1f}%]" if l else "-"
            l_step = f"{float(l['mean_steps']):.1f}" if l else "-"
            l_time = f"{float(l['mean_seconds']):.2f}" if l else "-"

            c_rate = f"{float(c['success_rate']):.1f}%" if c else "-"
            c_ci = f"[{float(c['ci_low']):.1f}%, {float(c['ci_high']):.1f}%]" if c else "-"
            c_step = f"{float(c['mean_steps']):.1f}" if c else "-"
            c_time = f"{float(c['mean_seconds']):.2f}" if c else "-"
            md.append(f"| Round {r} | {l_rate} | {l_ci} | {l_step} | {l_time} | {c_rate} | {c_ci} | {c_step} | {c_time} |")
        md.append("")
        if (RESULTS_DIR / "learning_curve.png").exists():
            md.append("![Learning Curve](results/learning_curve.png)\n")

    content = "\n".join(md)
    summary_path = RESULTS_DIR / "summary.md"
    summary_path.write_text(content, encoding="utf-8")
    return content


def update_readme_with_results(summary_md: str) -> None:
    """Embeds generated summary tables and limitations into README.md."""
    if not README_PATH.exists():
        return

    readme_content = README_PATH.read_text(encoding="utf-8")

    # Marker based injection or append
    marker = "## Empirical Results"
    if marker in readme_content:
        base_part = readme_content.split(marker)[0].strip()
    else:
        base_part = readme_content.strip()

    limitations = """
## Limitations and Honest Engineering Notes

1. **No Natural Language Understanding:** The agent does NOT parse or interpret unconstrained human language. It matches structured skills with predefined parameters and expected effects.
2. **Straw-Man Baseline:** Baseline A is intentionally fragile by design (blind pixel replay). Its failure under perturbation highlights why semantic perception (AT-SPI, OCR) is necessary for robust GUI automation.
3. **Synthetic Desktop Environment:** Tasks operate inside an isolated Docker Xvfb sandbox. Real-world commercial desktops contain unpredictable web overlays, CAPTCHAs, and anti-automation software that this system is not designed to bypass.
4. **Learning Scope:** Agent C's learning mechanisms (locator memory, timing calibration, strategy bandit) optimize robustness, latency, and recovery for known skills. They do not autonomously invent entirely new application skills without human demonstration.
"""

    updated = f"{base_part}\n\n{marker}\n\n{summary_md}\n\n{limitations}\n"
    README_PATH.write_text(updated, encoding="utf-8")
    print(f"[Report] Successfully updated {README_PATH}")


def main():
    print("[Report] Reading CSV files from results/...")
    summary_md = generate_summary_markdown()
    print("[Report] Generated results/summary.md")

    # Generate learning curve plot if CSVs exist
    chart_png = RESULTS_DIR / "learning_curve.png"
    l_csv = RESULTS_DIR / "by_round.csv"
    c_csv = RESULTS_DIR / "control_by_round.csv"
    if generate_learning_curve_plot(l_csv, c_csv, chart_png):
        print(f"[Report] Generated learning curve chart at {chart_png}")

    update_readme_with_results(summary_md)


if __name__ == "__main__":
    main()
