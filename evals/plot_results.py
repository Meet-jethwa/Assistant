"""
evals/plot_results.py — Generates GUI-only success rate bar chart with Wilson 95% CIs
strictly from raw evaluation CSVs in results/.
"""

import csv
import json
from pathlib import Path
from typing import Dict, Tuple

from evals.stats import compute_wilson_score_interval as compute_wilson_ci, find_canonical_result_csvs

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"


def _is_gui_row(row: Dict[str, str]) -> bool:
    val = str(row.get("gui", "")).strip().lower()
    return val in ("true", "1")


def load_gui_metrics(results_dir: Path = RESULTS_DIR) -> Dict[Tuple[str, str], Dict]:
    """Reads canonical raw_{a,b,c}_{none,hostile}.csv from manifests and returns GUI-only metrics + Wilson CIs."""
    canonical = find_canonical_result_csvs(results_dir)
    metrics: Dict[Tuple[str, str], Dict] = {}
    for ag in ("a", "b", "c"):
        for pl in ("none", "hostile"):
            csv_path = canonical.get((ag, pl))
            if not csv_path or not csv_path.exists():
                raise FileNotFoundError(f"Missing raw CSV required for plotting: ({ag}, {pl}) in {results_dir}")
            with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
                rows = [r for r in csv.DictReader(f) if r and _is_gui_row(r)]
            n = len(rows)
            k = sum(1 for r in rows if str(r.get("success", "")).strip().lower() == "true")
            rate = (k / n * 100.0) if n > 0 else 0.0
            ci_low, ci_high = compute_wilson_ci(k, n)
            metrics[(ag, pl)] = {
                "runs": n,
                "passed": k,
                "rate": round(rate, 1),
                "ci_low": ci_low,
                "ci_high": ci_high,
            }
    return metrics


def _get_commit_label(results_dir: Path = RESULTS_DIR) -> str:
    for mf in sorted(results_dir.glob("*/manifest.json")):
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
            c = str(data.get("commit", "")).strip()
            if c and c.lower() != "unknown":
                return c
        except Exception:
            pass
    return "v0.4.0"


def generate_gui_chart(
    results_dir: Path = RESULTS_DIR,
    output_path: Path = RESULTS_DIR / "gui_success_chart.png",
) -> Path:
    """Generates grouped bar chart of GUI-only success rates with Wilson 95% CIs."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    metrics = load_gui_metrics(results_dir)
    commit = _get_commit_label(results_dir)

    labels = ["Baseline A\n(Scripted Replay)", "Agent B\n(Semantic Locators)", "Agent C\n(Adaptive Learning)"]
    agents = ["a", "b", "c"]

    none_rates = [metrics[(ag, "none")]["rate"] for ag in agents]
    none_err_low = [max(0.0, metrics[(ag, "none")]["rate"] - metrics[(ag, "none")]["ci_low"]) for ag in agents]
    none_err_high = [max(0.0, metrics[(ag, "none")]["ci_high"] - metrics[(ag, "none")]["rate"]) for ag in agents]

    hostile_rates = [metrics[(ag, "hostile")]["rate"] for ag in agents]
    hostile_err_low = [max(0.0, metrics[(ag, "hostile")]["rate"] - metrics[(ag, "hostile")]["ci_low"]) for ag in agents]
    hostile_err_high = [max(0.0, metrics[(ag, "hostile")]["ci_high"] - metrics[(ag, "hostile")]["rate"]) for ag in agents]

    n_per_bar = metrics[("a", "none")]["runs"]

    x = np.arange(len(labels))
    width = 0.34

    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    bars_none = ax.bar(
        x - width / 2,
        none_rates,
        width,
        yerr=[none_err_low, none_err_high],
        capsize=5,
        label="No Perturbation (none)",
        color="#3b82f6",
        edgecolor="#1e3a8a",
        error_kw={"ecolor": "#111827", "lw": 1.3},
    )
    bars_hostile = ax.bar(
        x + width / 2,
        hostile_rates,
        width,
        yerr=[hostile_err_low, hostile_err_high],
        capsize=5,
        label="Hostile Perturbation (hostile)",
        color="#ef4444",
        edgecolor="#7f1d1d",
        error_kw={"ecolor": "#111827", "lw": 1.3},
    )

    ax.set_ylabel("GUI Task Success Rate (%)", fontsize=11, fontweight="bold")
    ax.set_title(
        f"Desktop GUI Benchmark: Success Rate by Agent & Perturbation\n"
        f"(N={n_per_bar} GUI runs/bar, 95% Wilson CIs | Commit {commit})",
        fontsize=12,
        fontweight="bold",
        pad=32,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylim(0, 118)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True)

    for bars in (bars_none, bars_hostile):
        for bar in bars:
            h = bar.get_height()
            y_pos = min(h + 4.5, 108.0)
            ax.annotate(
                f"{h:.1f}%",
                xy=(bar.get_x() + bar.get_width() / 2, y_pos),
                ha="center",
                va="bottom",
                fontsize=9.5,
                fontweight="bold",
                color="#111827",
            )

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path


if __name__ == "__main__":
    out = generate_gui_chart()
    print(f"[Plot] Saved GUI benchmark chart to {out}")
