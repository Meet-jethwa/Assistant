# Computer Agent

[![Tests](https://img.shields.io/badge/pytest-202%20unit%20%2B%203%20e2e-brightgreen)](tests/)
[![Docker](https://img.shields.io/badge/docker-offline--oriented%20sandbox-blue)](docker/)
[![Model](https://img.shields.io/badge/GUI%20Reasoning-No%20LLM%2FVLM-lightgrey)](docs/ARCHITECTURE.md)
[![Version](https://img.shields.io/badge/release-v0.4.0-informational)](docs/PROVENANCE.md)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

`computer-agent` is a zero-LLM Docker Linux desktop automation prototype (`Xvfb` + `XFCE4` + `AT-SPI` + `OpenCV` + `Tesseract OCR` + `xdotool`) that executes structured per-task skills inside a bounded safety and recovery loop. Inside an Ubuntu 24.04 container, we compared blind fixed-pixel baselines (`A`, `A+`, `A-rel`, `A-rel+`), semantic-locator `Agent B`, and adaptive `Agent C` across clean (`none`), `hostile`, and exploratory `severe` UI perturbations (`810` canonical runs + `200` learning runs + `405` follow-up audit/ablation/severe runs). **On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays and popups on 7 authored tasks where a fixed-pixel replay does not.**

> [One-Page Summary](docs/ONE_PAGE.md) · [Quickstart & Docker](docs/QUICKSTART.md) · [All Docs Index](docs/README.md)

---

## Try it live

Start the Docker virtual desktop (`Xvfb` + `XFCE4`), run the side-by-side demo (`bash scripts/demo.sh` in WSL2/Linux, or via `docker exec` in PowerShell), and watch it in your browser at `http://localhost:6080/vnc.html` (`noVNC` = a browser viewer for the container screen).

```bash
docker compose up -d
bash scripts/demo.sh
```

**Expected outcome:** Baseline A finishes fast but fails because its fixed clicks miss the shifted window or hit a popup, while Agent B passes — and B is slower because it re-reads the screen each step and waits out popups. (See [`docs/DEMO.md`](docs/DEMO.md) for Windows PowerShell commands and the trace slideshow fallback.)

---

## Claim-to-Evidence Table

| Claim | Proving File / CSV / Script | Limit |
|---|---|---|
| Semantic-locator agents (`B`, `C`) pass `105/105 (100.0%)` under `hostile` perturbations where blind floor `A` scores `0/105 (0.0%)` | [`results/summary.md`](results/summary.md), `results/run_20261201_*`, [`evals/make_report.py`](evals/make_report.py), [`scripts/verify_no_fabrication.py`](scripts/verify_no_fabrication.py) | Only 2 GTK apps (`Mousepad`, `Thunar`) across 7 authored tasks; author wrote perturbations & checks; `B`/`C` use pre-authored skills; Baseline A is a deliberate rigid floor |
| Hostile perturbations apply per run (delay `100%`, Zenity popups `30/30` seeded, window moves `45/45` on B/C, `36/45` on A when app launches) | [`results/verify_hostile_logged/audit_summary.json`](results/verify_hostile_logged/audit_summary.json), [`scripts/audit_perturbation.py`](scripts/audit_perturbation.py) | Measured per run in post-`v0.4.0` `N=45`/agent batch; original `v0.4.0` CSVs lacked window geometry & `startup_delay` logs |
| Window-relative coordinates & popup dismissal alone do not close the A-vs-B gap (`A+` `0/45`, `A-rel` `0/45`, `A-rel+` `0/45`) | [`results/ablation_a_plus/raw_a_plus_hostile.csv`](results/ablation_a_plus/raw_a_plus_hostile.csv), `results/ablation_a_rel/` | Dynamic filename suffixes (`45/45`) and panel-menu launch timing (`9/45`–`24/45` failed launches) still fail even when `wmctrl` geometry and popups are handled |
| Adaptive learning (`Agent C`) shows **no measurable effect** under evaluation criteria | [`results/by_round.csv`](results/by_round.csv), [`results/control_by_round.csv`](results/control_by_round.csv), [`docs/HYPOTHESES.md`](docs/HYPOTHESES.md) | `+0.0` pts accuracy (`100.0%` vs `100.0%`); `+7.46%` Rounds 4–5 speedup (< `15.0%` target); hypotheses committed to git before the runs (self-committed, not independently timestamped) |
| Exploratory `severe` condition shows no statistically significant difference between B and C (`45/45` vs `43/45`, Fisher `p = 0.4944`) | `results/severe_n45/`, [`evals/stats.py`](evals/stats.py), [`docs/EVALUATION.md`](docs/EVALUATION.md) | `N=45`/agent across 3 tasks (`p > 0.05` two-sided Fisher exact); earlier `N=15` slice (`13/15` vs `15/15`, `p = 0.4828`) also non-significant |
| Regex policy intercepts blocked shell patterns (`16/16 = 100.0%`) | [`evals/run_safety_suite.py`](evals/run_safety_suite.py), [`results/policy_unit_tests.json`](results/policy_unit_tests.json), [`tests/test_policy.py`](tests/test_policy.py) | Regex policy is not a security boundary (`shutil.rmtree` or GUI `Shift+Delete` bypasses string rules) |
| Codebase logic & live container sanity verified | [`tests/`](tests/) (`202` mocked unit tests + `3` [`@pytest.mark.e2e`](tests/test_e2e.py) live container tests) | The `202` unit tests mock OS/display calls; the real empirical evidence comes from the container benchmark runs |

---

## Results

- The hostile perturbation, tasks and checks were written by the author and tuned during development. B/C execute pre-authored per-task skills; they are not open-ended planners.
- All experimental hypotheses were hypotheses committed to git before the runs (self-committed, not independently timestamped) in [`docs/HYPOTHESES.md`](docs/HYPOTHESES.md) (`301702b`), and sequential runs execute one at a time under [`evals/lock.py`](evals/lock.py). Note that `v0.4.0` canonical matrix CSVs (`810` runs) ran at commit `1698880`, and are never overwritten or altered by later follow-up experiments (`verify_hostile_logged/`, `ablation_a_rel/`, `severe_n45/`).
- The `202` unit tests in [`tests/`](tests/) mock OS/display calls; the real empirical evidence comes from the container benchmark runs (plus `3` [`@pytest.mark.e2e`](tests/test_e2e.py) live Docker tests).

![GUI Success Rate Chart](results/gui_success_chart.png)

<!-- RESULTS:START -->

# Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.
> Runs executed at: `1698880` | Report generated at: `3e17100` | Timestamp: `2026-12-09 10:52:54 UTC`

## 1. GUI-Only Hostile & Comparative Desktop Benchmark

> On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays and popups on 7 authored tasks where a fixed-pixel replay does not.
> The hostile perturbation, tasks and checks were written by the author and tuned during development. B/C execute pre-authored per-task skills; they are not open-ended planners.

### 1a. GUI-Only Hostile Headline (`N = 105` per Agent across `7` Authored GTK Tasks)

| Agent | Perturbation | GUI Runs | GUI Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Agent B (Semantic Locators) (B) | hostile | 105 | **100.0%** | [96.5%, 100.0%] | 12.4 | 33.35 | 41.63 |
| Agent C (Adaptive Learning) (C) | hostile | 105 | **100.0%** | [96.5%, 100.0%] | 12.4 | 38.29 | 44.57 |

> **Deliberate floor note:** Baseline A (`Scripted Replay`) is an intentional rigid floor (hardcoded pixels, fixed sleeps, hardcoded filenames, no popup dismissal). The **0/105 vs 105/105** contrast (`Baseline A 0.0%` vs `Agent B 100.0%`) measures fragility against blind pixel replay, not superiority over modern scripted UI tools.

- **Deliberate-floor hostile comparison:** Baseline A `0/105` (**0.0%**, `95% CI [0.0%, 3.5%]`) vs Agent B `105/105` (**100.0%**).

### 1b. Fair-Baseline Ablation (`N = 45` Hostile, `3` Authored GTK Tasks)

> Isolated `hostile` ablation (`edit_001`, `edit_002`, `files_001` x `3` seeds x `5` repeats) testing how much of the A-vs-B gap relative window geometry and popup dismissal recover.

| Variant | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) |
|---|---|---|---|---|---|---|
| Agent A (Fixed Coords) | 45 | 0 | **0.0%** | [0.0%, 7.9%] | 15.93 | 19.31 |
| Agent A+ (Fixed + Popups) | 45 | 0 | **0.0%** | [0.0%, 7.9%] | 18.71 | 36.55 |
| Agent A-rel (wmctrl Rel) | 45 | 0 | **0.0%** | [0.0%, 7.9%] | 15.91 | 18.78 |
| Agent A-rel+ (wmctrl Rel + Popups) | 45 | 0 | **0.0%** | [0.0%, 7.9%] | 18.76 | 36.53 |
| Agent B (Semantic Locators) | 45 | 45 | **100.0%** | [92.1%, 100.0%] | 10.82 | 35.93 |

### 1c. Severe Condition (`N = 45` per Agent — exploratory, not significant (`p > 0.05`))

> Stress condition (`3.0–5.0s` delay, `2` staggered popups at `100%`, small off-center windows) in `results/severe_n45/`. Two-sided Fisher's exact test B vs. C: **`p = 0.4944`** (exploratory, not significant (`p > 0.05`)).

| Agent | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) |
|---|---|---|---|---|---|---|
| Agent A (Scripted Replay) | 45 | 0 | **0.0%** | [0.0%, 7.9%] | 16.02 | 21.32 |
| Agent B (Semantic Locators) | 45 | 45 | **100.0%** | [92.1%, 100.0%] | 11.71 | 47.77 |
| Agent C (Adaptive Learning) | 45 | 43 | **95.6%** | [85.2%, 98.8%] | 10.76 | 49.66 |

### 1d. Full Canonical Matrix (`none` vs. `hostile`, `7` GUI Tasks)

| Agent | Perturbation | GUI Runs | GUI Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 105 | **100.0%** | [96.5%, 100.0%] | 17.7 | 15.02 | 14.3 |
| Baseline A (Scripted Replay) (A) | hostile | 105 | **0.0%** | [0.0%, 3.5%] | 18.6 | 22.41 | 22.45 |
| Agent B (Semantic Locators) (B) | none | 105 | **100.0%** | [96.5%, 100.0%] | 10.6 | 18.48 | 19.51 |
| Agent B (Semantic Locators) (B) | hostile | 105 | **100.0%** | [96.5%, 100.0%] | 12.4 | 33.35 | 41.63 |
| Agent C (Adaptive Learning) (C) | none | 105 | **100.0%** | [96.5%, 100.0%] | 10.6 | 19.07 | 21.21 |
| Agent C (Adaptive Learning) (C) | hostile | 105 | **100.0%** | [96.5%, 100.0%] | 12.4 | 38.29 | 44.57 |

## 2. Non-GUI / Shell-Bypass Workflow Tasks

> Tasks that bypass the graphical user interface via headless scripts (Python urllib, shell mv/cp).

| Agent | Perturbation | Non-GUI Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 30 | **60.0%** | [42.3%, 75.4%] | 9.5 | 9.88 | 9.83 |
| Baseline A (Scripted Replay) (A) | hostile | 30 | **0.0%** | [0.0%, 11.4%] | 9.3 | 12.14 | 12.19 |
| Agent B (Semantic Locators) (B) | none | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 1.08 | 1.0 |
| Agent B (Semantic Locators) (B) | hostile | 30 | **100.0%** | [88.6%, 100.0%] | 2.4 | 5.85 | 1.44 |
| Agent C (Adaptive Learning) (C) | none | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 1.15 | 1.12 |
| Agent C (Adaptive Learning) (C) | hostile | 30 | **100.0%** | [88.6%, 100.0%] | 2.5 | 7.24 | 2.25 |

## 3. Policy Unit Tests (Standalone Safety Gate Verification)

> Exercises `agent/safety/policy.py` and `StuckDetector` directly (excluded from agent GUI success rates).

| Suite | Total Tests | Passed | Failed | Pass Rate |
|---|---|---|---|---|
| Policy & Guard Unit Suite (`evals/run_safety_suite.py`) | 16 | 16 | 0 | **100.0%** |

## 4. Overall Capability Comparison (GUI + Non-GUI Combined)

> Combined workflow completion across all capability tasks (excluding safety guard tests).

| Agent | Perturbation | Capability Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 135 | **91.1%** | [85.1%, 94.8%] | 15.9 | 13.88 | 13.96 |
| Baseline A (Scripted Replay) (A) | hostile | 135 | **0.0%** | [0.0%, 2.8%] | 16.5 | 20.13 | 21.86 |
| Agent B (Semantic Locators) (B) | none | 135 | **100.0%** | [97.2%, 100.0%] | 8.7 | 14.61 | 15.86 |
| Agent B (Semantic Locators) (B) | hostile | 135 | **100.0%** | [97.2%, 100.0%] | 10.2 | 27.24 | 22.9 |
| Agent C (Adaptive Learning) (C) | none | 135 | **100.0%** | [97.2%, 100.0%] | 8.7 | 15.09 | 14.53 |
| Agent C (Adaptive Learning) (C) | hostile | 135 | **100.0%** | [97.2%, 100.0%] | 10.2 | 31.39 | 38.34 |

## 5. Per-Task Success Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 3 | 20.0% | [7.0%, 45.2%] | 10.0 | 11.32 | 11.13 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.9 | 13.24 | 13.26 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 16.0 | 13.93 | 13.92 |
| `edit_007` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 18.7 | 16.96 | 16.17 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.0 | 13.7 | 13.19 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 21.0 | 16.51 | 16.31 |
| `files_003` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.0 | 8.44 | 8.43 |
| `files_007` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 20.0 | 16.29 | 15.9 |
| `files_008` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 17.0 | 14.48 | 14.22 |

### Baseline A (Scripted Replay) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 0 | 0.0% | [0.0%, 20.4%] | 9.3 | 13.16 | 13.01 |
| `edit_001` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 16.4 | 22.27 | 21.91 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 16.7 | 23.58 | 23.15 |
| `edit_007` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 19.7 | 26.57 | 26.13 |
| `files_001` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.3 | 17.35 | 17.36 |
| `files_002` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 21.8 | 23.09 | 22.7 |
| `files_003` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 9.3 | 11.12 | 10.87 |
| `files_007` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 20.9 | 22.6 | 22.15 |
| `files_008` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 19.1 | 21.39 | 20.91 |

### Agent B (Semantic Locators) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.16 | 0.98 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.0 | 19.31 | 19.37 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.0 | 17.08 | 16.79 |
| `edit_007` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 12.0 | 27.87 | 25.85 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.0 | 10.6 | 10.04 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 13.0 | 21.68 | 22.05 |
| `files_003` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.01 | 1.0 |
| `files_007` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 12.0 | 21.79 | 22.03 |
| `files_008` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.0 | 11.01 | 11.0 |

### Agent B (Semantic Locators) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.5 | 6.87 | 1.56 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.0 | 33.83 | 43.41 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 11.7 | 36.37 | 45.34 |
| `edit_007` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 14.0 | 42.3 | 51.54 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.6 | 27.71 | 38.17 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.0 | 34.87 | 44.11 |
| `files_003` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.3 | 4.82 | 1.31 |
| `files_007` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 13.9 | 30.42 | 42.7 |
| `files_008` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 11.6 | 27.96 | 19.48 |

### Agent C (Adaptive Learning) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.12 | 1.12 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.0 | 20.8 | 21.28 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.0 | 15.53 | 15.08 |
| `edit_007` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 12.0 | 26.64 | 26.66 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.0 | 11.27 | 11.12 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 13.0 | 24.39 | 24.97 |
| `files_003` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.19 | 1.14 |
| `files_007` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 12.0 | 23.22 | 23.14 |
| `files_008` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.0 | 11.64 | 11.43 |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.5 | 5.82 | 1.94 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.7 | 33.13 | 38.34 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 11.7 | 41.29 | 46.62 |
| `edit_007` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 14.0 | 45.48 | 53.35 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.7 | 33.43 | 41.79 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.0 | 40.13 | 46.85 |
| `files_003` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.6 | 8.66 | 2.55 |
| `files_007` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 13.9 | 39.07 | 45.9 |
| `files_008` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 12.0 | 35.53 | 44.71 |

## Per-App Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 3 | 20.0% | [7.0%, 45.2%] |
| file_manager | 75 | 75 | 100.0% | [95.1%, 100.0%] |
| text_editor | 45 | 45 | 100.0% | [92.1%, 100.0%] |

### Baseline A (Scripted Replay) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 0 | 0.0% | [0.0%, 20.4%] |
| file_manager | 75 | 0 | 0.0% | [0.0%, 4.9%] |
| text_editor | 45 | 0 | 0.0% | [0.0%, 7.9%] |

### Agent B (Semantic Locators) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 75 | 75 | 100.0% | [95.1%, 100.0%] |
| text_editor | 45 | 45 | 100.0% | [92.1%, 100.0%] |

### Agent B (Semantic Locators) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 75 | 75 | 100.0% | [95.1%, 100.0%] |
| text_editor | 45 | 45 | 100.0% | [92.1%, 100.0%] |

### Agent C (Adaptive Learning) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 75 | 75 | 100.0% | [95.1%, 100.0%] |
| text_editor | 45 | 45 | 100.0% | [92.1%, 100.0%] |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 75 | 75 | 100.0% | [95.1%, 100.0%] |
| text_editor | 45 | 45 | 100.0% | [92.1%, 100.0%] |

## Failure Analysis by Stop Reason

**Baseline A (Scripted Replay) (none):**
- `completed`: 135 run(s)

**Baseline A (Scripted Replay) (hostile):**
- `completed`: 133 run(s)
- `StepCap reached (25/25 steps)`: 2 run(s)

**Agent B (Semantic Locators) (none):**
- `completed`: 135 run(s)

**Agent B (Semantic Locators) (hostile):**
- `completed`: 135 run(s)

**Agent C (Adaptive Learning) (none):**
- `completed`: 135 run(s)

**Agent C (Adaptive Learning) (hostile):**
- `completed`: 135 run(s)

## 5-Round Learning Benchmark (Hostile Perturbation)

Empirical comparison across 5 consecutive rounds under hostile perturbation.

| Round | Agent C Success Rate | Agent C 95% CI | Agent C Steps | Agent C Time (s) | Active Items | Control Success Rate | Control 95% CI | Control Steps | Control Time (s) |
|---|---|---|---|---|---|---|---|---|---|
| Round 1 | **100.0%** | [83.9%, 100.0%] | 10.4 | 24.45 | 22 | 100.0% | [83.9%, 100.0%] | 10.6 | 27.52 |
| Round 2 | **100.0%** | [83.9%, 100.0%] | 11.8 | 37.46 | 22 | 100.0% | [83.9%, 100.0%] | 11.5 | 37.48 |
| Round 3 | **100.0%** | [83.9%, 100.0%] | 11.3 | 32.36 | 22 | 100.0% | [83.9%, 100.0%] | 11.3 | 33.28 |
| Round 4 | **100.0%** | [83.9%, 100.0%] | 11.7 | 36.14 | 22 | 100.0% | [83.9%, 100.0%] | 11.8 | 39.30 |
| Round 5 | **100.0%** | [83.9%, 100.0%] | 10.9 | 28.13 | 22 | 100.0% | [83.9%, 100.0%] | 10.9 | 30.14 |

![Learning Curve](results/learning_curve.png)

<!-- RESULTS:END -->

---

## Quickstart & Usage

Full setup (`Windows Docker Desktop + WSL2`), pinned container versions (`ubuntu:24.04@sha256:168a88...`), and a <10-minute smoke test live in [`docs/QUICKSTART.md`](docs/QUICKSTART.md) and [`docs/REPRODUCE.md`](docs/REPRODUCE.md).

```bash
# 1. Host unit tests (OS/display calls mocked) + anti-fabrication check
pip install -r requirements.txt
pytest tests/ -q
python scripts/verify_no_fabrication.py

# 2. Boot desktop container (noVNC at http://localhost:6080/vnc.html) and run live X11 E2E tests
docker compose up -d
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/test_e2e.py -v

# 3. Side-by-side live demo (Baseline A hostile vs Agent B hostile)
bash scripts/demo.sh
```

---

## Security

- **Docker container only — do not run it against a real host desktop:** Input injectors (`xdotool`), window control (`wmctrl`), and `subprocess` launches operate without OS user-isolation on whatever X11 display is attached. Keep execution inside the Docker container (`Xvfb` + `XFCE4`).
- **Regex policy is not a security boundary:** `agent/safety/policy.py` catches matching command/payload substrings (`16/16` unit suite) but cannot stop Python file calls (`shutil.rmtree`), shell obfuscation, or GUI file deletion (`Shift+Delete` in Thunar). See [`docs/SAFETY.md`](docs/SAFETY.md).

---

## Limitations

1. **Regex Safety Policy Is Not a Security Boundary:** Word-boundary regex rules (`agent/safety/policy.py`) can be bypassed by Python stdlib calls, alternate shell commands, or direct GUI shortcuts.
2. **Small Authored Scope & Fair-Baseline Context:** Canonical matrix covers `9` tasks (`7` GUI on Mousepad/Thunar + `2` Non-GUI) out of `23` authored fixtures. **Agent A** is a deliberate rigid floor (`A 0/105` vs `B 105/105`); in `45`-run ablations (`edit_001`, `edit_002`, `files_001`), adding popup dismissal (`A+`: `0/45`), `wmctrl`-relative coordinates (`A-rel`: `0/45`), or both (`A-rel+`: `0/45`) closed `0.0` percentage points because dynamic filename suffixes and XFCE menu launch timing still fail. Meanwhile B/C run pre-authored skills (`agent/skills/`) rather than open-ended planning.
3. **Linux X11 Docker Only & Latency Cost:** Depends on Ubuntu X11 (`Xvfb`, `XFCE4`, `pyatspi`, `xdotool`). Under clean `none`, B (`18.48s`) and C (`19.07s`) are slower than A (`15.02s`) due to per-step AT-SPI inspection; under `hostile`, C (`38.29s`) is slower than B (`33.35s`) because `TimingCalibrator` inflates wait ceilings from full-step latencies.
4. **Null Learning Result & Non-Significant `severe` Comparisons:** Learning Phase 4 (`N = 200` runs) showed **no measurable learning effect** under hypotheses committed to git before the runs (self-committed, not independently timestamped) (`+0.0` pts accuracy; `+7.46%` Rounds 4–5 speedup < `15%`). Exploratory `severe` runs found no significant B vs C difference at `N = 15` (`13/15` vs `15/15`, `p = 0.4828`) or `N = 45` (`45/45` vs `43/45`, `p = 0.4944`).
5. **Non-GUI Browser Scope:** `browser_001`–`005` stay statically `gui = False` (`urllib`) because Ubuntu 24.04 `/usr/bin/firefox` in this container is an unconfigured snap stub (see [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md)).

---

## How this was built (AI-assisted)

- **What I designed:**
  - **Zero-LLM scope & container isolation:** Specified no OpenAI/Anthropic/Ollama LLMs in the core project and isolated desktop execution inside a Linux Docker container (`Xvfb` + `XFCE4` + `AT-SPI` + `OpenCV` + `Tesseract OCR`) rather than running against a real Windows host desktop.
  - **Benchmark scope, floor baseline & ablations:** Scoped the real GUI tasks to `7` authored workflows on `Mousepad` and `Thunar` (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008`), separated Non-GUI (`urllib`, `cp`) tasks and policy unit tests from GUI rates, kept `Baseline A` as a rigid fixed-pixel floor alongside fairer ablations (`A+`, `A-rel`, `A-rel+`), and required honest reporting of negative findings (`Agent C` null learning effect, `severe_n45` Fisher `p = 0.4944`).
  - **Safety & verification rules:** Kept a 3-way regex policy gate (`ALLOW` / `CONFIRM` / `BLOCK`) while explicitly documenting Docker isolation — not regex — as the safety boundary, and required `scripts/verify_no_fabrication.py` to block unverified numbers.
- **What an AI coding assistant wrote:**
  - Python scaffolding and module implementations (`agent/core/`, `agent/learning/`, `agent/safety/`, `evals/`), harness plumbing, mocked unit test suites (`tests/`), perturbation audit/ablation scripts (`scripts/`), and markdown documentation drafts under author direction.
- **What was verified live and with automated checks:**
  - **Live `noVNC` demo run (`http://localhost:6080/vnc.html`, `edit_001` `hostile` `seed=101`):** Ran side-by-side comparison locally — `Agent A` finished fast and failed (`18` steps, `16.87s`, `completed`, `traces/run_20261216_070414_eba1b9`, `0` popups dismissed, window never opened), while `Agent B` adapted and passed (`14` steps, `43.88s`, `completed`, `traces/run_20261216_070432_57d7d6`, moved `HighContrast` Mousepad window `(312, 208, 696, 519)`, `5` Zenity popup dismissals).
  - **Container E2E & smoke verification:** Verified `tests/test_e2e.py` (`3 passed in 91.69s` on real `Mousepad` and `Thunar` windows) and the `3`-repeat `edit_001` hostile smoke test (`3/3 [PASS]`, `10.0 ± 1.7` steps, `36.08s` mean) inside Docker.
  - **Host test & integrity gates:** Verified `pytest -q` (`202 passed, 3 skipped` on Windows) and `python scripts/verify_no_fabrication.py` (`[PASS]`).

---

## Where to read more

Browse [`docs/README.md`](docs/README.md) for the full documentation map:

- **Overview & Walkthroughs:** [`ONE_PAGE.md`](docs/ONE_PAGE.md) · [`WALKTHROUGH_5MIN.md`](docs/WALKTHROUGH_5MIN.md) · [`EXPLAIN.md`](docs/EXPLAIN.md) · [`FAQ.md`](docs/FAQ.md) · [`DEMO.md`](docs/DEMO.md)
- **Evaluations & Evidence:** [`EVALUATION.md`](docs/EVALUATION.md) · [`HYPOTHESES.md`](docs/HYPOTHESES.md) · [`PROVENANCE.md`](docs/PROVENANCE.md) · [`TASKS.md`](docs/TASKS.md) · [`KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md)
- **System, Reproducibility & Legal:** [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`QUICKSTART.md`](docs/QUICKSTART.md) · [`PUBLISH_CHECKLIST.md`](docs/PUBLISH_CHECKLIST.md) · [`REPRODUCE.md`](docs/REPRODUCE.md) · [`SAFETY.md`](docs/SAFETY.md) · [`THIRD_PARTY.md`](docs/THIRD_PARTY.md) · [`CHANGELOG_CLEANUP.md`](docs/CHANGELOG_CLEANUP.md) · [`LICENSE`](LICENSE)
