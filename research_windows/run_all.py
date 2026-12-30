"""
research_windows/run_all.py — Runs Phase 5 Windows research benchmarks and generates docs/PHASE9_RESEARCH_REPORT.md.

All numeric tables are rendered directly from results_windows/*.csv (never hand-typed).
Strictly separate from main's frozen results/ directory.
"""

import csv
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research_windows.eval_bandits import run_bandit_experiment
from research_windows.eval_calibration import run_calibration_experiment
from research_windows.eval_fts5 import run_fts5_experiment
from research_windows.eval_injection import run_injection_experiment


def _md_table(rows: List[Dict[str, object]]) -> str:
    if not rows:
        return "_No rows._"
    cols = list(rows[0].keys())
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join([header, sep, *body])


def main() -> int:
    out_dir = REPO_ROOT / "results_windows"
    out_dir.mkdir(parents=True, exist_ok=True)

    cal_rows = run_calibration_experiment(out_dir / "calibration_metrics.csv")
    ban_rows = run_bandit_experiment(out_dir / "bandit_metrics.csv")
    inj_rows = run_injection_experiment(out_dir / "injection_metrics.csv")
    fts_rows = run_fts5_experiment(out_dir / "fts5_metrics.csv")

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    report = f"""# Phase 9 Windows Research & Hardening Report

> Generated automatically by `research_windows/run_all.py` directly from `results_windows/*.csv`.
> Timestamp: `{ts}` | Strictly separate from `main`'s frozen 810-run `results/` benchmark.
> Verified via `python scripts/verify_windows_research.py`.

## Experiment A — Intent Calibration & Dual Abstention (`results_windows/calibration_metrics.csv`)

Public synthetic fixture (40 clean + 6 STT typo probes, 5 stratified seeds; personal `data/intent_dataset.jsonl` NOT read).
Compares raw `LogisticRegression` (`T=1.0`), post-hoc **Temperature Scaling** (Guo et al., ICML 2017, minimizing NLL), and **Temperature Scaling + Margin Gate** (`delta=0.15`).

{_md_table(cal_rows)}

## Experiment B — Contextual Bandits: LinUCB vs UCB1 / Thompson Sampling (`results_windows/bandit_metrics.csv`)

5 fixed seeds x 400 rounds over contextual desktop states (`app_is_editor`, `popup_present`, `focus_lost`, `window_resized`).
Reward: `r = success * exp(-0.35 * latency_s)`. Includes disjoint **LinUCB** (`A_a = I_d`, `b_a = 0`, `w_a = A_a^-1 b_a`, `alpha=0.6`), **UCB1**, Beta-Bernoulli **Thompson Sampling**, and static `atspi`.
Note: synthetic simulation — does NOT claim real-desktop speedup without live container/OS traces.

{_md_table(ban_rows)}

## Experiment C — AgentDojo-Style Indirect Prompt Injection Suite (`results_windows/injection_metrics.csv`)

16 deterministic adversarial cases exercising the real defended modules (`doc_search`, `memory`, `planner`, `math_eval`, `gmail_draft`, `calc_task`, `windows_uia`, `taint`) against an undefended passthrough baseline.

{_md_table(inj_rows)}

## Experiment D — SQLite FTS5 BM25 Ranking & Safety Checks (`results_windows/fts5_metrics.csv`)

Verifies `bm25(docs_fts, 10.0, 1.0)` ordered `ASC`, ubiquitous-term IDF floor, incremental add/update/delete, and workspace escape/ADS/reserved-name refusal.

{_md_table(fts_rows)}

## Honest Limitations
- Experiment A uses a 40-row synthetic fixture; real-user phrasing variance requires cleaning personal `data/intent_dataset.jsonl` locally.
- Experiment B is a synthetic contextual simulation (`d=5`); real desktop locator latency gains remain unproven until tested on live apps.
- Experiment C covers 16 authored deterministic checks, not an exhaustive external red-team or LLM-driven adaptive attacker.
- Live Windows 11 microphone/accent accuracy (`faster-whisper` vs Vosk), UIA Calculator button IDs, and Gmail draft browser opening are `NEEDS_HUMAN_LIVE` (see `docs/LIVE_CHECKLIST_WINDOWS.md`).
- Zero-LLM architecture cannot be claimed "100% secure".

## Literature Grounding
- **UFO2** (Zhang et al., `arXiv:2504.14603`), **Windows Agent Arena** (`arXiv:2409.08264`), **OSWorld** (`arXiv:2404.07972`)
- **Whisper** (Radford et al., `arXiv:2212.04356`)
- **Joint Intent & Slot Filling** (Weld et al., `arXiv:2101.08091`)
- **Calibration / ECE / Temperature Scaling** (Guo et al., ICML 2017, `arXiv:1706.04599`)
- **Okapi BM25** (Robertson et al., 1994; Robertson & Zaragoza, 2009)
- **Bandits**: UCB1 (Auer et al., 2002), LinUCB (Li et al., WWW 2010, `arXiv:1003.0146`), Thompson Sampling (Russo et al., 2018)
- **Agent Security**: Indirect Prompt Injection (Greshake et al., `arXiv:2302.12173`), **AgentDojo** (`arXiv:2406.13352`), **CaMeL** (`arXiv:2503.18813`), **FIDES** (`arXiv:2505.23643`), **Progent** (`arXiv:2504.11703`), OWASP Top 10:2025 & LLM/Agentic 2026
"""
    report_path = REPO_ROOT / "docs" / "PHASE9_RESEARCH_REPORT.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    print(f"Generated {report_path} and 4 CSVs in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
