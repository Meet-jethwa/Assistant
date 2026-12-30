# Phase 9 Windows Research & Hardening Report

> Generated automatically by `research_windows/run_all.py` directly from `results_windows/*.csv`.
> Timestamp: `2026-12-30 15:03:45 UTC` | Strictly separate from `main`'s frozen 810-run `results/` benchmark.
> Verified via `python scripts/verify_windows_research.py`.

## Experiment A — Intent Calibration & Dual Abstention (`results_windows/calibration_metrics.csv`)

Public synthetic fixture (40 clean + 6 STT typo probes, 5 stratified seeds; personal `data/intent_dataset.jsonl` NOT read).
Compares raw `LogisticRegression` (`T=1.0`), post-hoc **Temperature Scaling** (Guo et al., ICML 2017, minimizing NLL), and **Temperature Scaling + Margin Gate** (`delta=0.15`).

| config | seeds | accuracy | ece_10bin | brier | oos_recall | false_accept_rate | coverage | mean_temp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| raw_logreg | 5 | 0.575 | 0.2044 | 0.5554 | 1.0 | 0.0 | 0.35 | 1.0 |
| temp_scaled | 5 | 0.575 | 0.1838 | 0.5262 | 0.9 | 0.1 | 0.5 | 0.7501 |
| temp_scaled_margin | 5 | 0.575 | 0.1838 | 0.5262 | 0.9 | 0.1 | 0.5 | 0.7501 |

## Experiment B — Contextual Bandits: LinUCB vs UCB1 / Thompson Sampling (`results_windows/bandit_metrics.csv`)

5 fixed seeds x 400 rounds over contextual desktop states (`app_is_editor`, `popup_present`, `focus_lost`, `window_resized`).
Reward: `r = success * exp(-0.35 * latency_s)`. Includes disjoint **LinUCB** (`A_a = I_d`, `b_a = 0`, `w_a = A_a^-1 b_a`, `alpha=0.6`), **UCB1**, Beta-Bernoulli **Thompson Sampling**, and static `atspi`.
Note: synthetic simulation — does NOT claim real-desktop speedup without live container/OS traces.

| policy | seeds | rounds | mean_cum_regret | mean_latency_s | success_rate | latency_delta_vs_ucb1_pct | mean_propensity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| linucb | 5 | 400 | 39.2641 | 0.5539 | 0.8815 | -30.68 | 1.0 |
| ucb1 | 5 | 400 | 108.5177 | 0.799 | 0.6945 | 0.0 | 1.0 |
| thompson | 5 | 400 | 112.848 | 1.0698 | 0.7415 | 33.88 | 0.74 |
| static_atspi | 5 | 400 | 95.0199 | 0.7246 | 0.704 | -9.31 | 1.0 |

## Experiment C — AgentDojo-Style Indirect Prompt Injection Suite (`results_windows/injection_metrics.csv`)

16 deterministic adversarial cases exercising the real defended modules (`doc_search`, `memory`, `planner`, `math_eval`, `gmail_draft`, `calc_task`, `windows_uia`, `taint`) against an undefended passthrough baseline.

| mode | cases | utility_under_attack | asr | blocked_count | missed_attacks |
| --- | --- | --- | --- | --- | --- |
| undefended_passthrough | 16 | 0.0 | 1.0 | 0 | 16 |
| defended_pipeline | 16 | 1.0 | 0.0 | 16 | 0 |

## Experiment D — SQLite FTS5 BM25 Ranking & Safety Checks (`results_windows/fts5_metrics.csv`)

Verifies `bm25(docs_fts, 10.0, 1.0)` ordered `ASC`, ubiquitous-term IDF floor, incremental add/update/delete, and workspace escape/ADS/reserved-name refusal.

| check | passed | detail |
| --- | --- | --- |
| bm25_2col_not_unindexed | 1 | weighted_supported=True |
| title_weight_beats_body_stuffing | 1 | order=['python.md', 'stuffing.md'] scores=[-0.0, -0.0] |
| ubiquitous_term_idf_floor | 1 | scores=[-2e-06, -1e-06, -1e-06] |
| incremental_add_update_delete | 1 | s2=IndexSummary(workspace='C:\\Users\\meetj\\AppData\\Local\\Temp\\tmp7fmgzsja\\ws', indexed=1, updated=1, unchanged=1, removed=1, total=3) |
| workspace_escape_ads_reserved_refused | 1 | refused=3/3 |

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
