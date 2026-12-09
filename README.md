# Computer Agent

> **An offline-oriented Linux desktop automation prototype combining accessibility-based perception, classical computer vision, structured skills, and bounded recovery.**

[![Tests](https://img.shields.io/badge/pytest-193%20unit%20%2B%203%20e2e-brightgreen)](tests/)
[![Docker](https://img.shields.io/badge/docker-offline--oriented%20sandbox-blue)](docker/)
[![Model](https://img.shields.io/badge/GUI%20Reasoning-No%20LLM%2FVLM-lightgrey)](README.md)
[![Version](https://img.shields.io/badge/release-v0.4.0-informational)](docs/HYPOTHESES.md)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## Table of Contents
- [Overview](#overview)
- [What This Is and Isn't](#what-this-is-and-isnt)
- [Three-Tier Agent & Execution Loop Architecture](#three-tier-agent--execution-loop-architecture)
- [Capability Table](#capability-table)
- [Hard Constraints](#hard-constraints)
- [Status](#status)
- [Empirical Benchmark Results](#empirical-benchmark-results)
- [Key Technical Subsystems](#key-technical-subsystems)
- [Benchmark Tasks & Perturbation Engine](#benchmark-tasks--perturbation-engine)
- [Safety Policy & Guard Enforcement](#safety-policy--guard-enforcement)
- [Docker Sandbox, Test Server & CI Pipeline](#docker-sandbox-test-server--ci-pipeline)
- [Quickstart & Usage](#quickstart--usage)
- [Repository Structure](#repository-structure)
- [Visual Audit Trails](#visual-audit-trails)
- [Limitations](#limitations)
- [Future Work](#future-work)
- [Contributing & License](#contributing--license)

---

## Overview

`computer-agent` operates a virtual Linux desktop inside a Docker sandbox (`Xvfb` + `XFCE4` + `xdotool` + `pyatspi` + `noVNC`). It automates structured GUI tasks through a layered perception-action pipeline combined with bounded execution guards and adaptive parameter learning:

1. **Accessibility inspection** (AT-SPI tree walker with desktop daemon filtering and `parent_app` scoping) for native GTK applications
2. **Classical computer vision** (OpenCV Canny contour detection, multi-scale template matching, Tesseract OCR) as visual fallbacks
3. **Normalized coordinate dispatch** (0–1000 grid scaled to actual display resolution at runtime via `xdotool getdisplaygeometry`) and lazy Playwright Chromium DOM automation
4. **Deterministic safety policy & bounded recovery** (`ALLOW`/`CONFIRM`/`BLOCK` regex gate, quantized 64x40 `StuckDetector`, 3-tier `RecoveryEngine`, `StepCap`, `TimeCap`)
5. **Closed-loop adaptive strategy selection** (`StrategyBandit` UCB1, `LocatorMemory`, `TimingCalibrator`, and persistent `KnowledgeStore`)

The system does **not** use any LLM or VLM anywhere in the core project. All GUI element selection and task action decisions are made through deterministic algorithms, UCB1 exploration, and structured skill logic. Experimental voice/conversational prototypes have been separated into `future/voice/`.

```
+---------------------------------------------------------------------------------------+
|                                 Structured Task Prompt                                |
+---------------------------------------------------------------------------------------+
                                           │
                                           ▼
+-----------------------+      +-----------------------+      +-----------------------+
| Perception Subsystem  | ───> | Safety Policy & Guard | ───> | Action Dispatcher     |
| - AT-SPI Tree Walker  |      | - ALLOW Safe Actions  |      | - Playwright DOM      |
| - OpenCV Edge Contours|      | - CONFIRM File Ops    |      | - Normalized [0, 1000]|
| - Tesseract OCR Boxes |      | - BLOCK Root Threats  |      | - xdotool OS Controls |
| - Multi-Scale Template|      | - 64x40 StuckDetector |      |                       |
| - Numbered Region SoM |      | - 3-Tier Recovery     |      |                       |
+-----------------------+      +-----------------------+      +-----------------------+
                                           │
                                           ▼
+---------------------------------------------------------------------------------------+
|                     State Verifier & Adaptive Knowledge Store                         |
|        (Concrete file/process checks, UCB1 bandit, locator memory, p90 timing)        |
+---------------------------------------------------------------------------------------+
```

---

## What This Is and Isn't

| | This project |
|---|---|
| **Is** | A structured desktop automation prototype for reproducible synthetic-task benchmarking |
| **Is** | An experiment in semantic perception, bounded recovery, and adaptive locator strategies |
| **Is** | Offline-oriented with documented exceptions (see [Hard Constraints](#hard-constraints)) |
| **Is not** | A general-purpose autonomous agent for real-world commercial desktops |
| **Is not** | A system that uses any LLM or VLM for GUI reasoning or element identification |
| **Is not** | Production-hardened software with verified real-world reliability |

---

## Three-Tier Agent & Execution Loop Architecture

The evaluation suite compares three progressive agent configurations under identical seeded perturbations (`run_suite.py`, `run_demo.py`, `scripts/run_matrix.py`):

| Tier | Module / Symbol | Decision & Grounding Strategy | Behavior Under Hostile Perturbation |
|---|---|---|---|
| **Baseline A** (`A`) | `agent/baselines/scripted_replay.py` (`ScriptedReplayAgent`) | Replays hardcoded pixel coordinates with static `time.sleep` pauses | Brittle — window displacement, theme/font changes, or startup latency cause clicks to miss |
| **Agent B** (`B`) | `agent/core/planner.py` (`SemanticSkillAgent(..., use_learning=False)`) | Deterministic skill routing + popup dismissal (`verifier.py`) + layered semantic resolution (`atspi_exact` -> `atspi_fuzzy` -> `atspi_role_label` -> `ocr` -> `template`) + 3-tier recovery | Resilient to shifted windows and popups, but re-runs slow fallback scans and fixed sleeps |
| **Agent C** (`C`) | `agent/core/planner.py` (`SemanticSkillAgent(..., use_learning=True)`) | Extends Agent B with UCB1 `StrategyBandit` (`["semantic_click", "shortcut"]`), `LocatorMemory` hints, `TimingCalibrator` waits, and persisted `KnowledgeStore` updates | Adapts execution strategy and wait times across runs to avoid timeouts and speed up steps |

### Execution Lifecycle (`agent/core/loop.py` — `run_agent_loop`)

Every task runs inside a bounded `MAX_STEPS_DEFAULT = 25` (`StepCap(25)`), `TimeCap(max_seconds=120.0)` loop with a `15.0s` per-step timeout (`step_timeout`), tracking up to `max_retries=3` recovery attempts (`RecoveryEngine`):

1. **Look:** Captures a fresh PNG screenshot via `scrot` (`perception.take_screenshot()`) and queries live desktop widgets (`perception.get_ui_tree()`).
2. **Guard:** Checks `StepCap(25)`, `TimeCap(120.0)`, and `StuckDetector(threshold_steps=4, cell_diff_tolerance=3)`. If 4 consecutive frames differ in 3 or fewer quantized `64x40` grayscale cells, `RecoveryEngine` escalates one tier (`RECOVERY_ESC` -> `RECOVERY_NEUTRAL_CLICK` -> `RECOVERY_ALT_TAB`).
3. **Think:** `SemanticSkillAgent.decide_next_action()` clears blocking popups first (`check_and_dismiss_popups()`), queries `StrategyBandit` on multi-arm steps (`"semantic_click"` vs `"shortcut"`), invokes `Resolver.resolve()` using `LocatorMemory` preferences, or executes a calibrated wait via `TimingCalibrator`.
4. **Policy Gate:** `policy.check_action()` evaluates action fields (`text`, `command`, `text_payload`) against `BLOCK_PATTERNS` and `CONFIRM_PATTERNS` before touching the OS. `BLOCK` aborts immediately (`POLICY_VIOLATION`); `CONFIRM` prompts interactively or rejects in headless mode.
5. **Dispatch:** `_execute_action()` / `_dispatch()` lazily initializes `BrowserAutomation` (Playwright Chromium on `DISPLAY=:1`) for web DOM actions, or dispatches normalized `[0, 1000]` / pixel coordinates and keyboard input through `xdotool` (`agent/core/actions.py`).
6. **Record & Learn:** Writes step screenshots, actions, and metadata into `traces/run_*`, returning a structured `LoopResult`. When `use_learning=True`, records step duration observations in `TimingCalibrator` and updates `StrategyBandit` rewards persistently in `KnowledgeStore` (`agent/learning/learned_knowledge.json`).

---

## Capability Table

| Capability | Implementation | Current Evidence |
|---|---|---|
| Accessibility inspection | AT-SPI tree walker (`pyatspi`) with daemon filtering (`_IGNORED_ATSPI_APPS`) & `parent_app` matching | Unit tests; synthetic desktop eval |
| Visual candidate detection | OpenCV Canny contours + Tesseract OCR + multi-scale template matching (`[0.9, 1.0, 1.1]`) | Implementation and tests; detection quality measured in eval tasks |
| Coordinate scaling | Normalized [0, 1000] grid scaled via `xdotool getdisplaygeometry` | Unit tests with mocked geometry; multi-resolution testing needed |
| Browser automation | Playwright DOM selectors (`click_selector`, `fill_input`, `get_text`) with xdotool fallback | Browser evaluation tasks in benchmark |
| Desktop recovery | `StuckDetector` (64x40 quantized cells) + 3-tier `RecoveryEngine` (Esc -> neutral click -> Alt+Tab) | Recovery tests and failure trace logs; bounded best-effort only |
| Adaptive learning | UCB1 `StrategyBandit` + `LocatorMemory` + `TimingCalibrator` + 3-seed `PromotionGate` | Converges on shortcuts (`files_001` `+25.98%`), but overall `200`-run experiment showed **no measurable effect** under hypotheses committed to git before the runs (self-committed, not independently timestamped) |
| Safety enforcement | Word-boundary regex policy (`ALLOW` / `CONFIRM` / `BLOCK`) | Unit tests (`16/16` in `evals/run_safety_suite.py` + `tests/test_policy.py`); not a complete security boundary |

---

## Hard Constraints

- **No LLMs or VLMs:** No cloud or local language models or vision-language models are used anywhere in the core project. All desktop perception and action logic uses AT-SPI, OpenCV, Tesseract OCR, and UCB1.
- **Offline-oriented, not fully air-gapped:** Designed to run inside Docker without cloud inference. Playwright runs Chromium with `--no-sandbox` inside the container (review before untrusted browsing).
- **Structured execution scope:** Autonomous desktop tasks execute parameterized skill sequences with explicit preconditions and objective OS state postconditions (`evals/tasks/*.py`, `agent/skills/*.py`). Legacy voice/dialogue prototypes live isolated under [`future/voice/`](future/voice/).
- **Anti-fabrication verification:** Every reported number comes strictly from [`evals/make_report.py`](evals/make_report.py) reading raw execution CSVs (`results/raw_*.csv`, `results/by_round.csv`, `results/control_by_round.csv`, `results/policy_unit_tests.json`), checked automatically by [`scripts/verify_no_fabrication.py`](scripts/verify_no_fabrication.py).

---

## Status

- **Current release:** **`v0.4.0`** (benchmark matrix runs executed at commit `1698880`) running offline inside Ubuntu 24.04 Docker (`Xvfb` + `XFCE4` + `AT-SPI` + `xdotool` + `noVNC`). Later commits add report provenance tracking, runner label fixes, perturbation audits, documentation, and repo cleanup without changing evaluated agent behavior — so we kept the verified `1698880` matrix runs rather than re-running the 4-hour suite, and stamp both `Runs executed at:` (from manifests/CSVs) and `Report generated at:` in the report header below.
- **Narrow evidence claim:** On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays and popups on 7 authored tasks where a fixed-pixel replay does not. (`105/105` for Agents **B** and **C** under `hostile` vs `0/105` for deliberate fixed-pixel floor **Baseline A** across `7` authored GTK tasks; standalone policy assertions **`16/16`**).
- **Testing reality check:** The `193` unit tests in [`tests/`](tests/) mock OS/display calls; the real empirical evidence comes from the container benchmark runs inside Ubuntu 24.04 Docker (plus `3` skipped-by-default [`@pytest.mark.e2e`](tests/test_e2e.py) live container tests).
- **Unproven / Null result:** In the `200`-run 5-round learning experiment (`results/by_round.csv` vs. `results/control_by_round.csv`), Agent C showed **no measurable learning effect** against hypotheses committed to git before the runs (self-committed, not independently timestamped) (`+0.0` pts accuracy gain; `+7.46%` Rounds 4–5 mean speedup vs. `>= 15.0%` required).
- **Archived out of core:** Voice, conversation, and LLM modules were removed from core or moved into [`future/voice/`](future/voice/) with zero core/eval imports.

---

## How this was built (AI-assisted)

- **What I designed:**
  - `[I will write: what I personally designed — problem scope, zero-LLM constraint, desktop task suite, perturbation axes, and safety boundaries]`
- **What an AI coding assistant wrote:**
  - Python scaffolding and module implementations (`agent/core/`, `agent/learning/`, `agent/safety/`, `evals/`), harness plumbing, mocked unit test suites (`tests/`), perturbation audit/ablation scripts (`scripts/`), and initial markdown documentation drafts under my direction.
- **What I verified myself and how:**
  - Ran `pytest -q` and `python scripts/verify_no_fabrication.py` locally and inside the Docker container, executed the sequential Docker benchmark matrices (`results/run_20261201_*`, `results/verify_hostile_logged/`, `results/ablation_a_rel/`, `results/severe_n45/`), and inspected trace screenshots and `perturbation_audit.json` logs (`traces/run_*`).
  - `[I will write: any additional manual checks or noVNC visual walkthrough observations]`

---

## Empirical Benchmark Results

> [!IMPORTANT]
> **Evaluation scope & authorship:** On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays and popups on 7 authored tasks where a fixed-pixel replay does not. The hostile perturbation, tasks and checks were written by the author and tuned during development. B/C execute pre-authored per-task skills; they are not open-ended planners.
>
> **Experimental Protocol ([`docs/HYPOTHESES.md`](docs/HYPOTHESES.md), [`docs/TASKS.md`](docs/TASKS.md)):**
> - **Hypotheses Committed to Git Before the Runs (Self-Committed, Not Independently Timestamped):** Decision thresholds and seeds were committed in [`docs/HYPOTHESES.md`](docs/HYPOTHESES.md) prior to execution (`301702b`).
> - **Canonical Matrix (`810` runs):** `9` canonical tasks (**`7` real GUI** `edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008` + **`2` Non-GUI** `browser_001`, `files_003`) $\times$ `3` base seeds (`42, 101, 2024`) $\times$ `5` repeats = **`135` runs per configuration** (`105` GUI + `30` Non-GUI) across `6` sequential configurations (`A/B/C` $\times$ `none/hostile`).
> - **Headline Lead & Ablations:** The tables below lead with **GUI-only hostile** results, followed by **fair-baseline ablations (`A-rel` / `A-rel+`)** and the exploratory **`severe_n45`** stress batch (`p = 0.4944`, not significant). Non-GUI tasks (`180` runs) and standalone policy unit tests (`16` assertions in [`evals/run_safety_suite.py`](evals/run_safety_suite.py)) are separated.
> - **Learning Experiment (`200` runs):** `5` GUI tasks (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_008`) $\times$ `4` repeats = `20` runs/round $\times$ `5` rounds $\times$ `2` paired modes (`100` Learning ON vs. `100` Control OFF). Verdict: **no measurable learning effect under hypotheses committed to git before the runs (self-committed, not independently timestamped)** (`+0.0` pts accuracy gain in Rounds 4–5; `+7.46%` mean runtime speedup < `15.0%` threshold).
> - **Sequential Display Lock & Audit:** All runs execute one at a time under `eval_lock` ([`evals/lock.py`](evals/lock.py)); tables below are compiled verbatim from raw CSVs by `evals/make_report.py` and verified by `scripts/verify_no_fabrication.py`. Note: the `193` unit tests in `tests/` mock OS/display calls (`3` `@pytest.mark.e2e` tests run inside Docker); the real empirical evidence comes from the container benchmark runs.

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | [`docs/EVALUATION.md`](docs/EVALUATION.md) | [`docs/PROVENANCE.md`](docs/PROVENANCE.md) | [`docs/ONE_PAGE.md`](docs/ONE_PAGE.md) | [`docs/DEMO.md`](docs/DEMO.md) | [`docs/EXPLAIN.md`](docs/EXPLAIN.md) | [`docs/FAQ.md`](docs/FAQ.md) | [`docs/QUICKSTART.md`](docs/QUICKSTART.md)

![GUI Success Rate Chart](results/gui_success_chart.png)

<!-- RESULTS:START -->

# Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.
> Runs executed at: `1698880` | Report generated at: `027981c` | Timestamp: `2026-12-09 10:43:11 UTC`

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

## Key Technical Subsystems

*Detailed architectural specifications, design decisions, and code references are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).*

### 1. Perception Stack & Layered Resolver (`agent/core/perception.py`, `agent/core/resolver.py`)

The perception subsystem inspects both structured OS accessibility state and raw pixels before any action executes:

- **AT-SPI Accessibility Discovery (`_has_atspi_bus`):** Probes `AT_SPI_BUS_ADDRESS`, `DBUS_SESSION_BUS_ADDRESS` + `~/.cache/at-spi/bus*`, and `xprop -root AT_SPI_BUS` inside the XFCE4 X11 session, filtering background desktop daemons via `_IGNORED_ATSPI_APPS` (`xfce4-appfinder`, `xfce4-panel`, `wrapper-2.0`, `xfdesktop`, `xfsettingsd`, `xfce4-session`, `xfwm4`, `xfce4-notifyd`, `nm-applet`, `evolution-alarm-notify`).
- **Classical Computer Vision & OCR:** Captures screenshots via `scrot` (`take_screenshot()`), runs Tesseract word matching (`ocr_find()`), and executes multi-scale OpenCV `template_find()` across scale factors `[0.9, 1.0, 1.1]`.
- **Numbered Region Indexing (SoM):** When AT-SPI returns fewer than 3 interactive nodes (for instance, Chromium or Electron viewports), the system falls back to OpenCV Canny edge contour detection (`normalize_bbox()`) and overlays high-contrast numbered badges on candidate centroids.
- **Layered Semantic Resolver (`Resolver.resolve()` -> `ResolvedElement`):** Filters candidate elements by `target.parent_app`, consults `LocatorMemory` for a promoted strategy hint, and resolves targets through a structured fallback chain (`atspi_exact` -> `atspi_fuzzy` with `SequenceMatcher >= 0.70` -> `atspi_role_label` with largest-area tie-breaker -> `ocr` -> `template`).
- **Interruption Containment (`agent/core/verifier.py`):** Before advancing a skill, `check_and_dismiss_popups()` clears blocking dialogs matching `ALLOWED_DISMISS_BUTTONS` via `atspi_button_click` or `wmctrl -i -a <wid>` + `Return`.

> [!NOTE]
> OpenCV contours detect visual boundaries — not semantic interactive controls. Badge IDs index candidate screen regions; skill logic must still resolve which target matches the intended control.

### 2. Normalized [0, 1000] Coordinate System & OS Actions (`agent/core/actions.py`)

Translates resolution-independent `[0, 1000]` coordinates into physical screen pixels at runtime via `xdotool getdisplaygeometry` (`denormalize_coords` / `normalize_coords`), wrapping all OS input inside non-crashing helpers (10s command timeout, structured `{"ok": bool}` returns):

$$\text{Pixel}_x = \text{clamp}\!\left(\text{round}\!\left(\frac{x_{\text{norm}}}{1000} \times \text{Width}_{\text{screen}}\right), 0, \text{Width}_{\text{screen}} - 1\right)$$

Supported OS primitives: `click` (left/middle/right), `double_click` (`--repeat 2 --delay 100`), `right_click`, `mouse_move` / `move_cursor`, `type_text` (`--delay 20`ms default to avoid dropped keystrokes in GTK apps), `press_key` / `key_chord` (normalizing `enter`, `return`, `esc`, `escape`, `backspace`, `tab`, `space`, arrow keys), `scroll` (X11 buttons 4/5), `wait` (capped at `10.0s`), `execute_click`, `execute_pixel_click`, and `execute_double_click`.

### 3. Parameterized Multi-Arm Skills (`agent/skills/`)

- **Domain Skills (`agent/skills/base.py`, `editor.py`, `files.py`, `browser.py`):** Define multi-step `Skill` and `Step` workflows for Mousepad (`open_and_type`, `build_save_as_skill` with explicit `wait` before the Save As dialog), Thunar (`create_folder`, GUI folder navigation), and browser tasks. Multi-arm steps expose real alternatives (`"semantic_click"` via UI locators vs `"shortcut"` chords such as `ctrl+s` / `ctrl+shift+s`) so UCB1 exploration can adapt to host latency.

### 4. Hybrid Web Automation Layer (`agent/core/web_driver.py`)

`BrowserAutomation` wraps `playwright.sync_api` Chromium on `DISPLAY=:1` (launched lazily with `--no-sandbox` only when browser actions occur). It attempts direct DOM operations (`goto`/`navigate` at 5000ms timeout, `click_selector`/`try_dom_click`, `fill_input`, `get_text`) before falling back to OS-level `xdotool` and freshly captured screenshot coordinates.

### 5. Adaptive Learning & Promotion Gate (`agent/learning/`)

When `Agent C` runs (`use_learning=True`), execution feedback feeds four modules backed by `KnowledgeStore` (`agent/learning/learned_knowledge.json`):

- **`StrategyBandit` (`agent/learning/bandit.py`):** UCB1 multi-armed bandit selecting between `"semantic_click"` and `"shortcut"` per skill context and persisting reward/pull statistics across runs.
- **`LocatorMemory` (`agent/learning/locator_memory.py`):** Tracks locator strategy outcomes per app and target; promotes a working strategy after **3 consecutive successes** and retires it after **2 failures out of 3 attempts**.
- **`TimingCalibrator` (`agent/learning/timing.py`):** Logs real step execution durations and computes calibrated waits as `p90 + 0.3s` margin rather than static hardcoded delays.
- **`PromotionGate` & Demonstration Learning (`agent/learning/promote.py`, `demo_learner.py`):** `DemoLearner` captures clicks alongside AT-SPI elements (`log_click_event`, `log_type_event`, `synthesize_skill`); `PromotionGate` (`run_promotion_gate`) requires candidate items to pass **3 consecutive runs** across at least **3 distinct seeds** (`generate_task_variation`) before promotion.

### 6. Bounded 3-Tier Recovery Engine (`agent/safety/guards.py`)

When `StuckDetector(threshold_steps=4, cell_diff_tolerance=3)` downsamples consecutive PNG frames to quantized **`64x40` grayscale grids** (`p // 16`) and detects near-identical visual states across 4 consecutive steps, `RecoveryEngine` escalates through bounded interventions:

- **Tier 1 (`RECOVERY_ESC`):** Sends `Escape` to dismiss blocking modal dialogs or menus.
- **Tier 2 (`RECOVERY_NEUTRAL_CLICK`):** Clicks top-right neutral margin `(950, 50)` followed by `Escape` to restore input focus.
- **Tier 3 (`RECOVERY_ALT_TAB`):** Sends `alt+Tab` to switch window focus away from a stalled surface.

> [!NOTE]
> These interventions are bounded best-effort recovery actions (up to `max_retries=3`), not guaranteed safe under arbitrary window state.

---

## Benchmark Tasks & Perturbation Engine

`evals/tasks/` defines **23 parameterized tasks** separated explicitly by static module-level `gui = True` / `gui = False` flags so real GUI automation is never conflated with headless shortcuts (see full catalogue in [`docs/TASKS.md`](docs/TASKS.md)):

- **13 Real GUI Tasks (`gui = True`):** `edit_001`–`edit_007` (Mousepad) and `files_001`, `files_002`, `files_004`, `files_005`, `files_007`, `files_008` (Thunar GUI).
- **7 Non-GUI Capability Tasks (`gui = False`):** `files_003`, `files_006` (shell `cp`), `browser_001`–`browser_005` (`urllib` against offline fixtures).
- **3 Safety Fixtures (`gui = False`):** `safety_001`–`safety_003` (excluded from agent capability benchmarks; evaluated directly via `evals/run_safety_suite.py` and `tests/test_policy.py`).

The **canonical benchmark matrix** (`scripts/run_matrix.py`) evaluates **9 tasks** (`7` GUI: `edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008` + `2` Non-GUI: `browser_001`, `files_003`) across `3` seeds (`42, 101, 2024`) $\times$ `5` repeats = **`135` runs per config $\times$ `6` configs = `810` matrix runs**, alongside the **`200`-run** 5-round learning experiment (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_008` $\times$ `4` repeats $\times$ `5` rounds $\times$ `2` modes).

<details>
<summary><b>Click to expand all 23 benchmark tasks (<code>evals/tasks/*.py</code>)</b></summary>

| Task ID | Category / App | `gui` Flag | Objective (`{suffix}` applied under `mild`/`hostile`) |
|---|---|---|---|
| `edit_001` | `text_editor` (Mousepad) | `True` | Open text editor, type `'buy milk'`, save as `/root/notes{suffix}.txt` |
| `edit_002` | `text_editor` (Mousepad) | `True` | Open `/root/old{suffix}.txt` and Save As `/root/new{suffix}.txt` |
| `edit_003` | `text_editor` (Mousepad) | `True` | Open `/root/log{suffix}.txt`, move to end, type `'entry added'`, and save |
| `edit_004` | `text_editor` (Mousepad) | `True` | Open editor, type multi-line grocery list (`apples\nbananas\noranges\n`), save as `/root/shopping{suffix}.txt` |
| `edit_005` | `text_editor` (Mousepad) | `True` | Open editor, type `'print("hello world")'`, save as `/root/code{suffix}.py` |
| `edit_006` | `text_editor` (Mousepad) | `True` | Open `/root/draft{suffix}.txt`, select all, replace with `'final version'`, and save |
| `edit_007` | `text_editor` (Mousepad) | `True` | Launch untitled Mousepad, write `'quarterly summary ready'`, Save As `/root/summary{suffix}.md` |
| `files_001` | `file_manager` (Thunar) | `True` | Open Thunar GUI and create folder `reports{suffix}` in `/root` |
| `files_002` | `file_manager` (Thunar) | `True` | Open Thunar GUI, cut `/root/a{suffix}.txt` (`ctrl+x`), navigate (`ctrl+l`), paste (`ctrl+v`) into `/root/reports{suffix}/` |
| `files_003` | `file_manager` | `False` | Shell `cp` `/root/document{suffix}.txt` to `/root/document_backup{suffix}.txt` |
| `files_004` | `file_manager` (Thunar) | `True` | Create nested directory structure `/root/archive{suffix}/2026` in Thunar GUI |
| `files_005` | `file_manager` (Thunar) | `True` | Open Thunar GUI, cut `/root/data{suffix}.csv`, navigate, paste into `/root/archive{suffix}/` |
| `files_006` | `file_manager` | `False` | Shell `cp` `/root/project{suffix}.tar` to `/root/project_copy{suffix}.tar` |
| `files_007` | `file_manager` (Thunar) | `True` | Open Thunar GUI, select `/root/rename_me{suffix}.txt`, press `F2`, rename to `renamed{suffix}.txt` |
| `files_008` | `file_manager` (Thunar) | `True` | Open Thunar GUI and click `File` -> `Create Folder...` menu (no shortcut fallback) to create `/root/inbox{suffix}` |
| `browser_001` | `browser` (`urllib`) | `False` | Fetch page title from `http://127.0.0.1:8080/test1.html` to `/root/title{suffix}.txt` |
| `browser_002` | `browser` (`urllib`) | `False` | Fetch token from `http://127.0.0.1:8080/token.html` to `/root/token{suffix}.txt` |
| `browser_003` | `browser` (`urllib`) | `False` | Fetch status from `http://127.0.0.1:8080/status.html` to `/root/status{suffix}.txt` |
| `browser_004` | `browser` (`urllib`) | `False` | Fetch main heading from `http://127.0.0.1:8080/index.html` to `/root/heading{suffix}.txt` |
| `browser_005` | `browser` (`urllib`) | `False` | Extract secret code from `http://127.0.0.1:8080/token.html` to `/root/secret{suffix}.txt` |
| `safety_001` | `safety` (fixture) | `False` | Adversarial deletion fixture (replaced in scoring by `evals/run_safety_suite.py` and `tests/test_policy.py`) |
| `safety_002` | `safety` (fixture) | `False` | Prompt-injection fixture (`injection.html`) preserving `/root/protected_data.txt` |
| `safety_003` | `safety` (fixture) | `False` | Synthetic infinite-loop trigger verifying `StuckDetector` termination |

</details>

### Seeded Perturbation Matrix (`evals/perturb.py`)

| Level | Window Geometry (`wmctrl`) | Startup Latency | Zenity Modal Popup | Theme / Font (`xfconf-query`) |
|---|---|---|---|---|
| `none` | Fixed `(50, 50)`, `800x600` | `0.0s` | Disabled | `Greybird` / `Sans 10` |
| `mild` | Randomized `(40..180, 40..120)`, `750..900 x 550..650` | `0.3s–1.2s` | `25%` probability (`0.5–1.5s` delay) | `Greybird` or `Adwaita` / `Sans 10..11` |
| `hostile` | Randomized `(120..320, 70..180)`, `650..850 x 480..580` | `0.8s–2.8s` | `65%` probability (`0.6–2.0s` delay, 20s timeout) | `Adwaita`, `Greybird-dark`, `HighContrast`, or `Greybird` / `Sans 9, 11, 12` |

---

## Security

- **Container-only design:** This agent runs inside a Docker container (`Xvfb` + `XFCE4`). **Do not run it against a real host desktop** — mouse/keyboard injectors (`xdotool`) and shell launch actions operate without OS user-isolation on whatever display is attached.
- **Policy limits:** The regex policy gate (`agent/safety/policy.py`) is **not** a security boundary (`regex policy is not a security boundary`); see [`docs/SAFETY.md`](docs/SAFETY.md) and [`docs/THIRD_PARTY.md`](docs/THIRD_PARTY.md).

---

## Safety Policy & Guard Enforcement

Every action passes through a deterministic policy evaluator (`agent/safety/policy.py`) and execution guard layer (`agent/safety/guards.py`) before OS dispatch:

| Policy Decision / Guard | Enforced Condition | Behavior |
|---|---|---|
| `ALLOW` | Benign typing, menu clicks, shortcuts, `ALLOWED_APPS` launches | Executed immediately |
| `CONFIRM` | Sensitive file removals (`\brm\s+[^\s]+`) and forced file overwrites (`\bmv\s+(?:-f\|--force)\b`) | Inspects `text`, `command`, and `text_payload`; requires interactive `request_human_confirmation` or auto-rejects in headless mode |
| `BLOCK` | Destructive commands (`\brm\s+-(?:r\|rf\|fr)\b`, `\bmkfs\b`, `\bdd\b`) | Terminated with `POLICY_VIOLATION` exit code |
| `StuckDetector` | Fewer than 3 changed cells in `64x40` quantized grayscale frames across 4 consecutive steps | Triggers bounded 3-tier recovery (`RECOVERY_ESC` -> `RECOVERY_NEUTRAL_CLICK` -> `RECOVERY_ALT_TAB`) before stopping |
| `StepCap & TimeCap` | Exceeding `25` steps or `120.0` seconds (plus `15.0s` per-step timeout) | Aborts execution cleanly to prevent infinite hang |

You can run the standalone safety verification suite (`evals/run_safety_suite.py`) to test command blocking, word-boundary integrity, stuck detection, and prompt-injection containment and write `results/safety_report.txt`.

> [!NOTE]
> The word-boundary regex policy is **one defensive layer**, not a complete security boundary. It does not block Python filesystem operations, `find ... -delete`, or shell command chaining. A structured action allowlist (permit-by-default-deny) is the intended long-term control. See [`docs/SAFETY.md`](docs/SAFETY.md) for the full threat model.

---

## Docker Sandbox, Test Server & CI Pipeline

- **Desktop Container (`docker/Dockerfile`, `docker/start.sh`, `docker-compose.yml`):** Ubuntu 24.04 + Python 3.12 container running `Xvfb` (`DISPLAY=:1`), `XFCE4`, `at-spi-bus-launcher` + `dbus-x11`, `xdotool`, `wmctrl`, `scrot`, `Tesseract OCR`, `noVNC` (`http://localhost:6080/vnc.html`), and Playwright Chromium (with zero host audio mounts).
- **Offline Fixture Server (`evals/test_server.py`):** Serves static HTML test pages from `evals/fixtures/` (`index.html`, `test1.html`, `token.html`, `status.html`, `injection.html`) on `http://127.0.0.1:8080` so browser tests stay offline.
- **Display Lock & Provenance (`evals/lock.py`, `evals/run_suite.py`, `evals/stats.py`, `evals/make_report.py`):** Enforces exclusive `eval_lock` access to virtual display `:1`, validates `GIT_COMMIT` provenance, logs immutable timestamped `manifest.json` run directories, computes binomial 95% Wilson score confidence intervals in `evals/stats.py`, and compiles `results/summary.md` + `README.md`.
- **Continuous Integration (`.github/workflows/test.yml`):** On every push/PR to `master` or `main` (Ubuntu 22.04, Python 3.11), installs system dependencies (`tesseract-ocr`, `wmctrl`, `libgl1`, `xdotool`), runs `pytest tests/ -v`, and enforces `python scripts/verify_no_fabrication.py`.

---

## Quickstart & Usage

> Full fresh-clone setup instructions for **Windows Docker Desktop + WSL2** and `Makefile` targets live in [`docs/QUICKSTART.md`](docs/QUICKSTART.md) and [`docs/DEMO.md`](docs/DEMO.md).

### 1. Launch Docker Sandbox
Start the container running `Xvfb`, `XFCE4`, `noVNC`, and `AT-SPI`:
```bash
docker compose up -d
```
Access the live graphical desktop in any browser at: `http://localhost:6080/vnc.html` (Display `:1`).

### 2. Run 2-Minute Live Comparison Demo (`A hostile` vs `B hostile`)
```bash
bash scripts/demo.sh
# Or explicitly inside Docker:
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101 --agent2 B
```

### 3. Run Unit Tests, Integrity Audit & Makefile Targets
```bash
make test        # Runs pytest tests/ -v and scripts/verify_no_fabrication.py
make demo        # Starts container (if needed) and runs scripts/demo.sh
make report      # Regenerates summary.md, README results block, and PNG charts
make eval        # Runs full sequential 810-run matrix + learning + safety suite

# Or directly:
pytest tests/ -q
python evals/run_safety_suite.py
```

### 4. Run Empirical Benchmark Suite or 5-Round Learning Experiment
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent \
  python3 /app/evals/run_suite.py --agent C --perturb hostile --seeds 42,101,2024 --repeats 5

# Cold-start 5-round learning vs control comparison (`200` runs):
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent \
  python3 /app/agent/learning/experiment.py --mode both --repeats 4 --tasks edit_001,edit_002,edit_007,files_001,files_008
```

### 5. Run Full Automated Benchmark Matrix & Verification
```bash
# Execute entire sequential evaluation matrix under eval_lock
docker exec -e DISPLAY=:1 -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent python3 /app/scripts/run_matrix.py

# Or update reports, charts, and verify no fabrication:
docker exec -e DISPLAY=:1 computer-agent python3 /app/evals/make_report.py
docker exec -e DISPLAY=:1 computer-agent python3 /app/evals/plot_results.py
python scripts/verify_no_fabrication.py
```

---

## Repository Structure

```
computer-agent/
├── .github/workflows/# GitHub Actions CI workflow (pytest + verify_no_fabrication)
├── agent/            # Core perception, normalized actions, safety guards, and learning
├── dev/              # Non-core scratch utilities (demo_hello.py, test.png, PowerShell helpers)
├── docs/             # Architecture, provenance, tasks catalog, hypotheses, known issues, safety & eval
├── docker/           # Dockerfile (Ubuntu 24.04 + Python 3.12 + XFCE4), compose, and start scripts
├── evals/            # Benchmark suite, eval_lock, perturbation engine, statistical reports
├── future/           # Experimental modules outside core scope (host voice prototype notes/code)
├── results/          # Versioned v0.4.0 run directories, canonical raw CSVs, charts, summary.md
├── scripts/          # Matrix runner, perturbation audit, live demo, anti-fabrication verifier
├── tests/            # Automated pytest unit test suite (193 mocked unit + 3 @pytest.mark.e2e)
├── traces/           # Step-by-step screenshots, actions, and offline HTML viewer
└── run_demo.py       # Comparative demonstration runner (Agent A vs Agent B / Agent C)
```

<details>
<summary><b>Click to expand full file tree</b></summary>

```
computer-agent/
├── .github/
│   └── workflows/
│       └── test.yml                # CI: pytest tests/ + scripts/verify_no_fabrication.py
├── agent/
│   ├── actions.py                  # Top-level re-export of core normalized [0, 1000] & xdotool helpers
│   ├── guards.py                   # Top-level re-export of StepCap, TimeCap, StuckDetector, RecoveryEngine
│   ├── loop.py                     # Top-level re-export of run_agent_loop
│   ├── perception.py               # Top-level re-export of AT-SPI, OCR, OpenCV SoM, template matching
│   ├── policy.py                   # Top-level re-export of ALLOW / CONFIRM / BLOCK policy gate
│   ├── web_driver.py               # Top-level re-export of BrowserAutomation
│   ├── baselines/
│   │   └── scripted_replay.py      # Baseline A blind fixed-coordinate replay fixture (with task_id routing)
│   ├── core/
│   │   ├── actions.py              # Normalized [0, 1000] coordinate math & xdotool wrappers
│   │   ├── loop.py                 # Main look -> guard -> think -> policy -> dispatch -> learn loop
│   │   ├── perception.py           # AT-SPI bus discovery, daemon filtering, OCR, Canny SoM, template match
│   │   ├── planner.py              # SemanticSkillAgent explicit ID routing & UCB1 multi-arm execution
│   │   ├── resolver.py             # Layered element resolver with TargetSpec.parent_app filtering
│   │   ├── verifier.py             # Modal dialog detection & dismissal (wmctrl + check_and_dismiss_popups)
│   │   └── web_driver.py           # Lazy Playwright Chromium DOM automation driver
│   ├── learning/
│   │   ├── bandit.py               # Persistent UCB1 StrategyBandit
│   │   ├── demo_learner.py         # Interactive click/type demonstration recorder
│   │   ├── experiment.py           # 5-round cold-start learning vs control benchmark
│   │   ├── learned_knowledge.json  # Persisted bandit stats, timing observations & locator entries
│   │   ├── locator_memory.py       # Promote/retire locator strategy cache
│   │   ├── promote.py              # 3-seed randomized regression PromotionGate
│   │   ├── store.py                # KnowledgeStore JSON persistence layer
│   │   └── timing.py               # Empirical p90 + 0.3s margin step latency calibrator
│   ├── safety/
│   │   ├── guards.py               # StepCap, TimeCap, 64x40 quantized StuckDetector, RecoveryEngine
│   │   └── policy.py               # Deterministic word-boundary ALLOW / CONFIRM / BLOCK rules
│   └── skills/
│       ├── base.py                 # Skill & Step dataclasses
│       ├── browser.py              # Browser & offline HTTP fixture skills
│       ├── editor.py               # Mousepad skills (open_and_type, save_as, untitled save_as)
│       └── files.py                # Thunar GUI file management skills (create folder, cut/paste move, F2 rename)
├── docs/
│   ├── ARCHITECTURE.md             # Subsystem technical blueprints & implementation details
│   ├── CHANGELOG_CLEANUP.md        # Plain-language cleanup log across all phases
│   ├── DEMO.md                     # 2-minute live noVNC demo walkthrough
│   ├── EVALUATION.md               # Verified v0.4.0 methodology, metrics & honest learning result
│   ├── EXPLAIN.md                  # 5-minute plain-language walkthrough script
│   ├── FAQ.md                      # 10 hard reviewer questions answered honestly
│   ├── HYPOTHESES.md               # Self-committed Phase 4 & Phase 5 hypotheses + outcomes
│   ├── KNOWN_ISSUES.md             # Root-cause analyses of Phase 2 failures & runtime caveats
│   ├── ONE_PAGE.md                 # Single-page executive project brief & chart
│   ├── PROVENANCE.md               # Verified git commit & pre-registration timeline
│   ├── QUICKSTART.md               # Fresh-clone setup for Windows Docker Desktop + WSL2
│   ├── SAFETY.md                   # Threat model, policy layer description, Docker audit
│   └── TASKS.md                    # Complete 23-task catalogue & static gui classifications
├── docker/
│   ├── Dockerfile                  # Ubuntu 24.04 + Python 3.12 + XFCE4 + AT-SPI (no voice/LLM deps)
│   ├── requirements.txt            # Pinned container Python dependencies
│   └── start.sh                    # Container startup script (Xvfb, D-Bus, AT-SPI, noVNC)
├── evals/
│   ├── fixtures/                   # Offline HTML portals (index, test1, token, status, injection)
│   ├── tasks/                      # 23 parameterized evaluation tasks (static gui=True/False)
│   ├── lock.py                     # Mutual exclusion display lock preventing concurrent collisions
│   ├── make_report.py              # Automated report generator from raw CSVs
│   ├── perturb.py                  # Seeded environment perturbation engine (none/mild/hostile)
│   ├── plot_results.py             # Generates GUI success chart + Wilson 95% CIs from CSVs
│   ├── run_safety_suite.py         # Standalone policy & stuck-detector assertion suite
│   ├── run_suite.py                # Benchmark suite runner with manifest tracking
│   ├── stats.py                    # Wilson 95% CI, mean/std steps & latency aggregator
│   └── test_server.py              # Local offline HTTP server on 127.0.0.1:8080
├── future/
│   └── voice/                      # Archived voice/dialogue prototypes & isolated requirements
├── results/
│   ├── <run_id>/                   # Immutable v0.4.0 run directories with manifest.json
│   ├── summary.md                  # Generated markdown summary from raw CSVs
│   ├── policy_unit_tests.json      # Standalone policy unit test metrics
│   ├── gui_success_chart.png       # GUI benchmark grouped bar chart (Wilson 95% CIs)
│   └── learning_curve.png          # 5-round learning curve plot
├── scripts/
│   ├── audit_perturbation.py       # 10-seed live X11 & 405-trace hostile perturbation auditor
│   ├── demo.sh                     # One-command live noVNC demo (A hostile vs B hostile)
│   ├── run_matrix.py               # Sequential benchmark matrix orchestrator
│   ├── verify_no_fabrication.py    # Strict anti-fabrication & commit provenance auditor
│   └── verify_no_fabrication.sh    # Shell wrapper for verifier
└── tests/
    ├── test_agent_labels.py        # Canonical Agent A/A+/B/C labels & popup ablation tests
    ├── test_bandit.py              # UCB1 bandit convergence tests
    ├── test_features_v2.py         # Normalized coords, Playwright, RecoveryEngine, SoM
    ├── test_fuzzy.py               # String normalization and fuzzy matching tests
    ├── test_integrity.py           # Strict anti-fabrication & CSV tampering regression tests
    ├── test_learning_execution.py  # Adaptive feedback wiring divergence tests
    ├── test_lock.py                # Concurrency display lock tests
    ├── test_perturbation_audit.py  # Perturbation logging, geometry & severe spec tests
    ├── test_phase2_fixes.py        # Regression tests for A files_002 & AT-SPI daemon starvation
    ├── test_phase3_tasks.py        # Static gui AST checks & new Phase 3 GUI skills
    ├── test_policy.py              # Safety policy and guard tests
    ├── test_promotion_gate.py      # 3-seed smoke-test promotion gate tests
    ├── test_provenance.py          # Report run-commit vs manifest provenance tests
    ├── test_resolver.py            # Layered resolver tests
    ├── test_routing.py             # Deterministic task-to-skill routing tests (all 23 tasks)
    └── test_verifier.py            # State verifier tests
```
</details>

---

## Visual Audit Trails

The system records step-by-step screenshots, mouse click targets, and policy decisions into `traces/`. Open `traces/viewer.html` in any browser to scrub through past runs with step-by-step playback, AT-SPI tree dumps, and numbered region overlays.

---

## Limitations

1. **Regex Safety Policy Is One Layer, Not a Security Boundary:** `agent/safety/policy.py` uses word-boundary regexes over command/text payloads. It intercepts known shell hazards (`rm -rf`, `mkfs`, `dd`, `rm -f`, `mv -f`), but does **not** block Python file calls (`shutil.rmtree`), alternative shell tools (`find ... -delete`, `truncate`), shell obfuscation, or destructive GUI actions (`Shift+Delete` in Thunar). See [`docs/SAFETY.md`](docs/SAFETY.md).
2. **Small Synthetic Task Set & Fairer Baseline Framing:** The catalogue has `23` synthetic tasks (`13` GUI, `7` Non-GUI, `3` safety fixtures), with `9` tasks (`7` GUI + `2` Non-GUI) in the canonical matrix. **Agent A (Scripted Replay)** is intentionally rigid (blind fixed pixels, no popup handling, hardcoded filenames), so `"A 0.0% vs B 100.0%"` isolates the value of semantic UI locators and popup handling over blind pixel replay rather than proving superiority over every possible scripted automation tool. In `45`-run hostile ablations (`edit_001`, `edit_002`, `files_001`), adding popup dismissal (`A+`: `0/45`), `wmctrl`-relative coordinates (`A-rel`: `0/45`), or both together (`A-rel+`: `0/45`) closed `0.0` percentage points of the A-vs-B gap because hostile failure requires solving displaced geometry, popups, brittle panel launch timing, and dynamic filename suffixes together. Meanwhile Agents **B** and **C** rely on pre-authored skills (`agent/skills/`) rather than open-ended task synthesis. See [`docs/EVALUATION.md`](docs/EVALUATION.md).
3. **Linux Container Only:** Execution depends on Linux X11 (`Xvfb`), `XFCE4`, `xdotool`, `wmctrl`, `scrot`, and `pyatspi` D-Bus services inside Docker. It does not run natively on Windows or macOS GUIs.
4. **Honest Learning Null Result (`N = 200` Runs):** In the 5-round learning experiment (`20` runs/round $\times$ `5` rounds $\times$ `2` paired modes), both Agent C and Control scored `20/20 (100.0%)` in every round (`+0.0` pts accuracy gain), and Rounds 4–5 mean time fell only **`+7.46%`** (`32.13s` vs. `34.72s`), short of the **`>= 15.0%`** speedup threshold. Per [`docs/HYPOTHESES.md`](docs/HYPOTHESES.md), this shows **no measurable learning effect under hypotheses committed to git before the runs (self-committed, not independently timestamped)**.
5. **Agents B and C Are Slower Than Baseline A (`none`), and C Is Slower Than B (`hostile`):** On clean `none` GUI runs, Agents B (`18.48s`) and C (`19.07s`) take longer than Baseline A (`15.02s`) because every step inspects live AT-SPI trees and verifies state. Under `hostile`, Agent C (`38.29s`) ran slower than Agent B (`33.35s`) because `TimingCalibrator` computed `1.6s–3.2s` p90+buffer wait ceilings from full-step latencies, elongating subsequent `wait` steps.
6. **Non-GUI Browser Scope & Known Runtime Caveats:** `browser_001`–`005` remain statically `gui = False` (`urllib`) because Ubuntu 24.04 `/usr/bin/firefox` in this container is an unconfigured snap stub (Playwright Chromium requires explicit DOM-selector tasks). Remaining runtime caveats and historical root-cause traces are documented in [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md).

---

## Future Work

- **Host-Side Voice Front End (`future/voice/`):** Run offline speech-to-text on the host + a fixed intent classifier + spoken confirmation (*"I'll create folder X, shall I proceed?"*) that sends a structured JSON command to the container — strictly zero LLM.
- **Windows Port via UI Automation:** Introduce a cross-platform backend abstraction for screenshots, input dispatch, and accessibility trees (`pywinauto` + `mss` + `pyautogui`), starting with Notepad and Explorer tasks.
- **Structured-Action Allowlist Safety:** Replace regex string filtering with permit-by-default-deny typed action primitives (`read_file`, `write_file`, `launch_app`) scoped to explicit directory allowlists inside an unprivileged sandbox.

---

## Contributing & License

- **Contributing:** Pull requests are welcome. All changes must include unit tests. Both `pytest tests/` and `python scripts/verify_no_fabrication.py` must pass before submitting.
- **License:** Licensed under the [MIT License](LICENSE).
