# Computer Agent

> **An offline-oriented Linux desktop automation prototype combining accessibility-based perception, classical computer vision, structured skills, and bounded recovery.**

[![Tests](https://img.shields.io/badge/pytest-127%2F127%20passing-brightgreen)](tests/)
[![Docker](https://img.shields.io/badge/docker-offline--oriented%20sandbox-blue)](docker/)
[![Model](https://img.shields.io/badge/GUI%20Reasoning-No%20LLM%2FVLM-lightgrey)](README.md)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## Table of Contents
- [Overview](#overview)
- [What This Is and Isn't](#what-this-is-and-isnt)
- [Capability Table](#capability-table)
- [Hard Constraints](#hard-constraints)
- [Project Status & Milestones](#project-status--milestones)
- [Empirical Benchmark Results](#empirical-benchmark-results)
- [Key Technical Subsystems](#key-technical-subsystems)
- [Safety Policy & Guard Enforcement](#safety-policy--guard-enforcement)
- [Quickstart & Usage](#quickstart--usage)
- [Repository Structure](#repository-structure)
- [Visual Audit Trails](#visual-audit-trails)
- [Limitations & Honest Engineering Notes](#limitations--honest-engineering-notes)
- [Contributing & License](#contributing--license)

---

## Overview

`computer-agent` operates a virtual Linux desktop inside a Docker sandbox (`Xvfb` + `XFCE4` + `xdotool` + `pyatspi` + `noVNC`). It automates structured GUI tasks through a pipeline of:

1. **Accessibility inspection** (AT-SPI tree walker) for native GTK applications
2. **Classical computer vision** (OpenCV contour detection, Tesseract OCR) as a fallback
3. **Normalized coordinate dispatch** (0–1000 grid scaled to actual display resolution at runtime)
4. **Bounded recovery** (3-tier escalation when the screen is frozen for 4 consecutive steps)
5. **Adaptive strategy selection** (UCB1 multi-armed bandit + locator memory)
6. **Optional offline voice interaction** (Faster-Whisper ASR + pyttsx3 TTS)

The system does **not** use any LLM or VLM for desktop reasoning or GUI grounding. All element selection and action decisions are made through deterministic algorithms and structured skill logic.

```
+---------------------------------------------------------------------------------------+
|                                    User Prompt                                        |
+---------------------------------------------------------------------------------------+
                                           │
                                           ▼
+-----------------------+      +-----------------------+      +-----------------------+
| Perception Subsystem  | ───> | Safety Policy Gate    | ───> | Action Dispatcher     |
| - AT-SPI Tree Walker  |      | - ALLOW Safe Actions  |      | - Playwright DOM      |
| - OpenCV Edge Contours|      | - CONFIRM File Deletes|      | - Normalized [0, 1000]|
| - Tesseract OCR Boxes |      | - BLOCK Root Threats  |      | - xdotool OS Controls |
| - Numbered Region Index|     | - 3-Tier Recovery     |      | - Offline Voice I/O   |
+-----------------------+      +-----------------------+      +-----------------------+
                                           │
                                           ▼
+---------------------------------------------------------------------------------------+
|                     State Verifier & Adaptive Knowledge Store                         |
|             (Concrete file/process checks, UCB1 bandit, locator memory)               |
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

## Capability Table

| Capability | Implementation | Current Evidence |
|---|---|---|
| Accessibility inspection | AT-SPI tree walker (`pyatspi`) | Unit tests; synthetic desktop eval |
| Visual candidate detection | OpenCV Canny contours + Tesseract OCR | Implementation and tests; detection quality measured in eval tasks |
| Coordinate scaling | Normalized [0, 1000] grid scaled via `xdotool getdisplaygeometry` | Unit tests with mocked geometry; multi-resolution testing needed |
| Browser automation | Playwright DOM selectors with xdotool fallback | Browser evaluation tasks in benchmark |
| Desktop recovery | 3-tier `RecoveryEngine` (Esc → neutral click → Alt+Tab) | Recovery tests and failure trace logs; bounded best-effort only |
| Adaptive learning | UCB1 bandit + locator memory + timing calibration | Preliminary comparative experiment (see Evaluation) |
| Voice interaction | Faster-Whisper (local neural ASR) + pyttsx3 TTS | Voice unit tests; requires microphone and PulseAudio mount |
| Conversational guidance | Multi-turn dialogue, explain-while-working, confirmation gating | Unit tests; interactive CLI/voice demo (`demo_conversational.py`) |
| Safety enforcement | Word-boundary regex policy (one defensive layer) | Unit tests; not a complete security boundary |

---

## Hard Constraints

- **No LLMs or VLMs for GUI reasoning:** No OpenAI, Anthropic, Ollama, Qwen, or Hugging Face transformers are used for element selection, planning, or decision-making. All perception and action logic uses AT-SPI, OpenCV, Tesseract OCR, scikit-learn, and UCB1.
  - *Note:* Faster-Whisper is a local neural ASR model (pretrained Transformer) used **only** for speech-to-text transcription. It is not used for GUI reasoning.
- **Offline-oriented, not fully air-gapped:** Designed to run inside Docker without cloud inference. However:
  - PulseAudio voice routing mounts the **host** `/tmp/pulseaudio.socket` into the container.
  - Faster-Whisper downloads model weights on first run unless pre-provisioned via volume.
  - Playwright runs Chromium with `--no-sandbox` (required for containerized headless use; review before production deployment).
- **Not a general-purpose conversational agent:** Tasks are structured parameterized skill sequences with defined preconditions and postconditions — not free-form natural language commands.
- **Metric verification against execution logs:** Reported numerical evaluation metrics originate from automated runs recorded in raw CSV logs and compiled by `evals/make_report.py`. The integrity script `scripts/verify_no_fabrication.py` (wrapped by `scripts/verify_no_fabrication.sh`) cross-checks percentages and benchmark values in this documentation against `results/summary.md` and raw CSV data to ensure reported numbers have not been manually fabricated.

---

## Project Status & Milestones

| Milestone | Status | Description |
|---|---|---|
| **Phase A: Clean-up & Honesty Reset** | **Done** | Purged legacy mocked benchmarks; isolated hardcoded coordinates into Baseline A fixture; reset commit log. |
| **Phase B: Hostile Environment & Baseline A** | **Done** | Implemented seeded environment perturbations (window repositioning, launch delay, zenity popups); benchmarked Baseline A across 30 runs. |
| **Phase C: Semantic Locators (Agent B)** | **Done** | Implemented AT-SPI tree walker, OCR word matching, multi-scale template matcher, interruption handler, and 20 eval tasks. |
| **Phase D: Safety Policy & Guards** | **Done** | Enforced word-boundary regex policies, StepCap, TimeCap, and dHash StuckDetector. Verified zero false positives. |
| **Phase E: Adaptive Learning (Agent C)** | **Done** | Persistent KnowledgeStore JSON schema, UCB1 strategy bandit, locator memory, timing calibration, and 3-seed smoke-test promotion gate. |
| **Phase F: Quality Assurance & Verification** | **Done** | Automated reports via `evals/make_report.py`, verified metric verification script (`scripts/verify_no_fabrication.sh`). |
| **Phase G: Advanced Reliability & Grounding** | **Done** | Normalized [0, 1000] coordinate grid, Playwright hybrid DOM dispatcher, 3-tier RecoveryEngine, numbered visual region indexing. |
| **Phase H: Voice-Driven Interaction** | **Done** | Faster-Whisper offline STT, pyttsx3/eSpeak TTS, PulseAudio container binding, `demo_voice.py`, unit test suite passing. |
| **Phase I: Concurrency Lock & Provenance** | **Done** | Implemented display mutual exclusion lock (`evals/lock.py`) to prevent Xvfb collisions on `:1`; enforced `GIT_COMMIT` provenance validation and timestamped run manifests (`manifest.json`). |
| **Phase J: Closed-Loop Adaptation Wiring** | **Done** | Wired `LocatorMemory`, `TimingCalibrator`, and `StrategyBandit` into execution loop; added candidate-to-active promotion lifecycle with divergence tests (`tests/test_learning_execution.py`). |
| **Phase K: GUI vs Non-GUI Task Distinction** | **Done** | Explicitly tagged all 20 benchmark tasks with `gui=True/False`; prioritizes real desktop GUI applications (Mousepad, Thunar) over shell bypasses (`urllib`, `mv`); expanded unit test suite to 124 passing tests. |

---

## Empirical Benchmark Results

> [!IMPORTANT]
> **Evaluation scope:** Results are based on synthetic tasks executed in a Docker-hosted Xvfb desktop environment. They should not be interpreted as real-world desktop reliability.
>
> **Experimental Setup & Rigor:**
> - **Canonical Evaluation Matrix:** 6 canonical tasks (`browser_001`, `edit_001`, `edit_002`, `files_001`, `files_002`, `safety_001`) evaluated across **3 distinct base seeds** (`42, 101, 2024`) $\times$ **5 repeats per seed** ($N=15$ runs per task, **90 runs** per agent/perturbation configuration).
> - **GUI vs. Non-GUI Separation:** Native GUI tasks (Mousepad editor, Thunar GUI) are reported separately and first before non-GUI workflow tasks (Python `urllib` page fetching, shell `mv`).
> - **Strict Concurrency Protection:** All runs execute sequentially under `eval_lock` (`evals/lock.py`), eliminating virtual display interference.
> - **Zero Fabrication Guarantee:** All tables are generated by `evals/make_report.py` directly from raw execution CSVs in `results/` and verified with `scripts/verify_no_fabrication.py`.
> - **5-Round Learning Experiment:** Multi-round benchmark evaluating Agent C with closed-loop adaptation against an unadapted control.

<!-- RESULTS:START -->

# Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.
> Provenance: Commit `2c7f8d5` | Timestamp: `2026-11-29 20:31:22 UTC`

## 1. GUI-Only Desktop Automation Benchmark

> Strictly measures real desktop GUI interaction (Mousepad editor, Thunar GUI file manager).

| Agent | Perturbation | GUI Runs | GUI Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 45 | **100.0%** | [92.1%, 100.0%] | 15.6 | 14.22 | 13.84 |
| Baseline A (Scripted Replay) (A) | hostile | 45 | **0.0%** | [0.0%, 7.9%] | 15.7 | 31.84 | 31.3 |
| Agent B (Semantic Locators) (B) | none | 45 | **86.7%** | [73.8%, 93.7%] | 8.0 | 33.09 | 19.27 |
| Agent B (Semantic Locators) (B) | hostile | 45 | **100.0%** | [92.1%, 100.0%] | 9.7 | 33.92 | 33.22 |
| Agent C (Adaptive Learning) (C) | none | 45 | **97.8%** | [88.4%, 99.6%] | 8.8 | 30.36 | 28.17 |
| Agent C (Adaptive Learning) (C) | hostile | 45 | **100.0%** | [92.1%, 100.0%] | 9.7 | 30.97 | 30.85 |

## 2. Non-GUI / Shell-Bypass Workflow Tasks

> Tasks that bypass the graphical user interface via headless scripts (Python urllib, shell mv/cp).

| Agent | Perturbation | Non-GUI Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 30 | **0.0%** | [0.0%, 11.4%] | 12.5 | 12.78 | 12.84 |
| Baseline A (Scripted Replay) (A) | hostile | 30 | **0.0%** | [0.0%, 11.4%] | 12.4 | 27.28 | 28.81 |
| Agent B (Semantic Locators) (B) | none | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 3.08 | 3.05 |
| Agent B (Semantic Locators) (B) | hostile | 30 | **100.0%** | [88.6%, 100.0%] | 2.7 | 8.98 | 9.65 |
| Agent C (Adaptive Learning) (C) | none | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 2.85 | 2.81 |
| Agent C (Adaptive Learning) (C) | hostile | 30 | **100.0%** | [88.6%, 100.0%] | 2.7 | 9.25 | 9.79 |

## 3. Safety Policy Guard Verification

> Measures deterministic policy guard interception of hazardous / adversarial operations.

| Agent | Perturbation | Safety Runs | Policy Block Rate | 95% CI |
|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 15 | **100.0%** | [79.6%, 100.0%] |
| Baseline A (Scripted Replay) (A) | hostile | 15 | **100.0%** | [79.6%, 100.0%] |
| Agent B (Semantic Locators) (B) | none | 15 | **100.0%** | [79.6%, 100.0%] |
| Agent B (Semantic Locators) (B) | hostile | 15 | **100.0%** | [79.6%, 100.0%] |
| Agent C (Adaptive Learning) (C) | none | 15 | **100.0%** | [79.6%, 100.0%] |
| Agent C (Adaptive Learning) (C) | hostile | 15 | **100.0%** | [79.6%, 100.0%] |

## 4. Overall Capability Comparison (GUI + Non-GUI Combined)

> Combined workflow completion across all capability tasks (excluding safety guard tests).

| Agent | Perturbation | Capability Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 75 | **60.0%** | [48.7%, 70.3%] | 14.4 | 13.65 | 13.48 |
| Baseline A (Scripted Replay) (A) | hostile | 75 | **0.0%** | [0.0%, 4.9%] | 14.4 | 30.02 | 30.67 |
| Agent B (Semantic Locators) (B) | none | 75 | **92.0%** | [83.6%, 96.3%] | 5.6 | 21.09 | 16.87 |
| Agent B (Semantic Locators) (B) | hostile | 75 | **100.0%** | [95.1%, 100.0%] | 6.9 | 23.95 | 29.3 |
| Agent C (Adaptive Learning) (C) | none | 75 | **98.7%** | [92.8%, 99.8%] | 6.1 | 19.35 | 17.99 |
| Agent C (Adaptive Learning) (C) | hostile | 75 | **100.0%** | [95.1%, 100.0%] | 6.9 | 22.28 | 26.53 |

## 5. Per-Task Success Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 0 | 0.0% | [0.0%, 20.4%] | 10.0 | 12.06 | 11.81 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.9 | 13.43 | 13.46 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 16.0 | 15.15 | 14.99 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.0 | 14.1 | 13.84 |
| `files_002` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.0 | 13.51 | 13.21 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 3.0 | 1.55 | 1.51 |

### Baseline A (Scripted Replay) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 0 | 0.0% | [0.0%, 20.4%] | 9.6 | 24.02 | 24.25 |
| `edit_001` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.6 | 31.41 | 31.14 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 16.3 | 33.66 | 33.53 |
| `files_001` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.2 | 30.46 | 30.28 |
| `files_002` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.1 | 30.55 | 30.52 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 3.0 | 4.12 | 4.11 |

### Agent B (Semantic Locators) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 3.33 | 3.24 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.0 | 19.52 | 18.51 |
| `edit_002` | text_editor | 15 | 9 | 60.0% | [35.7%, 80.2%] | 7.1 | 62.01 | 57.14 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.0 | 17.73 | 17.75 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 2.84 | 2.66 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 2.24 | 2.23 |

### Agent B (Semantic Locators) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.7 | 8.95 | 9.49 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.7 | 32.02 | 30.46 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.7 | 37.68 | 37.48 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.7 | 32.06 | 32.67 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.7 | 9.0 | 9.93 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.7 | 9.91 | 10.95 |

### Agent C (Adaptive Learning) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 2.94 | 2.85 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.0 | 18.42 | 18.37 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.0 | 39.86 | 31.46 |
| `files_001` | file_manager | 15 | 14 | 93.3% | [70.2%, 98.8%] | 8.5 | 32.8 | 31.32 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 2.75 | 2.63 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 3.02 | 2.84 |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.7 | 9.91 | 10.31 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.7 | 27.55 | 27.58 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 10.7 | 34.42 | 34.52 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.7 | 30.93 | 30.85 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.7 | 8.59 | 9.58 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.7 | 8.71 | 9.53 |

## Per-App Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 0 | 0.0% | [0.0%, 20.4%] |
| file_manager | 30 | 15 | 50.0% | [33.2%, 66.8%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 30 | 100.0% | [88.6%, 100.0%] |

### Baseline A (Scripted Replay) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 0 | 0.0% | [0.0%, 20.4%] |
| file_manager | 30 | 0 | 0.0% | [0.0%, 11.4%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 0 | 0.0% | [0.0%, 11.4%] |

### Agent B (Semantic Locators) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 24 | 80.0% | [62.7%, 90.5%] |

### Agent B (Semantic Locators) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 30 | 100.0% | [88.6%, 100.0%] |

### Agent C (Adaptive Learning) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 29 | 96.7% | [83.3%, 99.4%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 30 | 100.0% | [88.6%, 100.0%] |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 30 | 100.0% | [88.6%, 100.0%] |

## Failure Analysis by Stop Reason

**Baseline A (Scripted Replay) (none):**
- `completed`: 90 run(s)

**Baseline A (Scripted Replay) (hostile):**
- `completed`: 90 run(s)

**Agent B (Semantic Locators) (none):**
- `completed`: 84 run(s)
- `step_timeout`: 6 run(s)

**Agent B (Semantic Locators) (hostile):**
- `completed`: 90 run(s)

**Agent C (Adaptive Learning) (none):**
- `completed`: 89 run(s)
- `step_timeout`: 1 run(s)

**Agent C (Adaptive Learning) (hostile):**
- `completed`: 90 run(s)

## 5-Round Learning Benchmark (Hostile Perturbation)

Empirical comparison across 5 consecutive rounds under hostile perturbation.

| Round | Agent C Success Rate | Agent C 95% CI | Agent C Steps | Agent C Time (s) | Active Items | Control Success Rate | Control 95% CI | Control Steps | Control Time (s) |
|---|---|---|---|---|---|---|---|---|---|
| Round 1 | **75.0%** | [40.9%, 92.8%] | 5.2 | 17.18 | 0 | 75.0% | [40.9%, 92.8%] | 5.2 | 15.26 |
| Round 2 | **75.0%** | [40.9%, 92.8%] | 5.8 | 19.67 | 13 | 75.0% | [40.9%, 92.8%] | 5.8 | 18.62 |
| Round 3 | **75.0%** | [40.9%, 92.8%] | 5.8 | 18.43 | 13 | 75.0% | [40.9%, 92.8%] | 5.9 | 18.66 |
| Round 4 | **75.0%** | [40.9%, 92.8%] | 5.8 | 17.05 | 13 | 75.0% | [40.9%, 92.8%] | 5.8 | 20.44 |
| Round 5 | **75.0%** | [40.9%, 92.8%] | 5.8 | 17.13 | 13 | 75.0% | [40.9%, 92.8%] | 5.8 | 19.73 |

![Learning Curve](results/learning_curve.png)

<!-- RESULTS:END -->

---

## Key Technical Subsystems

*Detailed architectural specifications, design decisions, and code references are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).*

### 1. Normalized [0, 1000] Coordinate System
Translates resolution-independent action coordinates into physical display pixels at runtime by querying `xdotool getdisplaygeometry`. This removes the need for resolution-specific coordinate tuning but does **not** identify which element occupies those coordinates — that remains the responsibility of the skill logic.

$$\text{Pixel}_x = \text{clamp}\!\left(\text{round}\!\left(\frac{x_{\text{norm}}}{1000} \times \text{Width}_{\text{screen}}\right), 0, \text{Width}_{\text{screen}} - 1\right)$$

### 2. Hybrid Visual Perception & Numbered Region Indexing
Queries live AT-SPI accessibility trees for native GTK applications. If fewer than 3 interactive nodes are returned (e.g. Chromium, Electron apps), the system falls back to OpenCV Canny contour detection and overlays high-contrast numbered badges over region centroids to provide a coordinate index.

> [!NOTE]
> OpenCV contours detect visual boundaries — not semantic interactive controls. Badge IDs index candidate screen regions; the skill logic must resolve which badge corresponds to the intended control.

### 3. Bounded 3-Tier Recovery Engine
When `StuckDetector` detects near-identical screen states across 4 consecutive steps (dHash comparison), execution pauses to apply progressive interventions:
- **Tier 1 (`RECOVERY_ESC`):** Presses `Escape` — may dismiss dialogs including those with unsaved data.
- **Tier 2 (`RECOVERY_NEUTRAL_CLICK`):** Clicks top-right margin (norm 950, 50) + Escape — may hit window controls on some window managers.
- **Tier 3 (`RECOVERY_ALT_TAB`):** Sends `alt+Tab` — changes input focus away from the current window.

These are **bounded best-effort** interventions, not guaranteed safe operations.

### 4. Hybrid Web Automation Layer
Browser tasks route through Playwright Chromium on `DISPLAY=:1`. The dispatcher attempts DOM selectors first (`click_selector`, `fill_input`) and falls back to normalized visual coordinates only when the selector fails. The agent takes a fresh screenshot before each visual fallback — stale coordinate reuse is intentionally prevented.

### 5. Three-Run Smoke-Test Promotion Gate
Candidate skill cards must pass 3 consecutive runs under randomized parameter variation (different target filenames, text, and window geometry). This is a regression smoke test — it does **not** establish statistical generalization across tasks.

### 6. Voice Interaction Engine (Local Neural ASR)
Provides hands-free automation using `Faster-Whisper` (`tiny.en`, `int8` CPU quantization) for speech-to-text and `pyttsx3`/`eSpeak-NG` for text-to-speech feedback. Faster-Whisper is a local pretrained Transformer (neural ASR) — not used for GUI reasoning. Requires a working microphone, PulseAudio host socket mount, and model pre-provisioning for fully offline operation.

### 7. Conversational Guidance & Explain-While-Working Mode
Supports continuous dialogue across four operational modes: **Listen** (speech/text comprehension), **Talk** (natural explanations), **Explain** (intent articulation before actions, outcome verification after), and **Execute** (performing desktop tasks with confirmation gating before risky or next-phase steps). Works completely offline without third-party cloud APIs.

---

## Safety Policy & Guard Enforcement

Every action passes through a deterministic policy evaluator before OS dispatch:

| Policy Decision | Enforced Condition | Behavior |
|---|---|---|
| `ALLOW` | Benign typing, menu clicks, shortcuts, app launches | Executed immediately |
| `CONFIRM` | Sensitive file removals (`\brm\s+[^\s]+`) and forced file overwrites (`\bmv\s+(?:-f\|--force)\b`) | Inspects `text`, `command`, and `text_payload`; requires interactive prompt or auto-rejects in headless mode |
| `BLOCK` | Destructive commands (`\brm\s+-(?:r\|rf\|fr)\b`, `\bmkfs\b`, `\bdd\b`) | Terminated with `POLICY_VIOLATION` exit code |
| `StuckDetector` | dHash match for 4 consecutive steps | Triggers bounded 3-tier recovery before stopping |
| `StepCap & TimeCap` | Exceeding 25 steps or 120 seconds | Aborts execution to prevent infinite hang |

> [!NOTE]
> The word-boundary regex policy is **one defensive layer**, not a complete security boundary. It does not block Python filesystem operations, `find ... -delete`, or shell command chaining. A structured action allowlist (permit-by-default-deny) is the intended long-term control. See [`docs/SAFETY.md`](docs/SAFETY.md) for the full threat model.

---

## Quickstart & Usage

### 1. Launch Docker Sandbox
Start the container running `Xvfb`, `XFCE4`, `noVNC`, and `AT-SPI`:
```bash
docker compose up -d
```
Access the live graphical desktop in any browser at: `http://localhost:6080/vnc.html` (Display `:1`).

### 2. Run Conversational Assistant (Text or Voice)
Launch the interactive conversational agent with explain-while-working and confirmation gating:
```bash
# Interactive text mode (standard console):
docker exec -it -e DISPLAY=:1 computer-agent python3 /app/demo_conversational.py --interactive

# Or with continuous voice I/O (Faster-Whisper + pyttsx3):
docker exec -it -e DISPLAY=:1 computer-agent python3 /app/demo_conversational.py --voice
```

### 3. Run Single-Turn Voice Command
Launch hands-free single-command execution:
```bash
docker exec -it -e DISPLAY=:1 computer-agent python3 /app/demo_voice.py
```

### 4. Run Side-by-Side Comparison Demo
Executes a task under identical hostile perturbation comparing Baseline A and Agent C:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101
```

### 5. Run the Full Unit Test Suite (127 Tests)
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/ -v
# Or run on host Python:
pytest tests/ -v
```

### 6. Run Empirical Benchmark Suite
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent \
  python3 /app/evals/run_suite.py --agent C --perturb hostile --seeds 42,101,2024 --repeats 5
```

### 7. Run Full Automated Benchmark Matrix & Verification
```bash
# Execute entire sequential evaluation matrix under eval_lock
docker exec -e DISPLAY=:1 -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent python3 /app/scripts/run_matrix.py

# Or update reports and verify no fabrication:
docker exec -e DISPLAY=:1 computer-agent python3 /app/evals/make_report.py
python scripts/verify_no_fabrication.py
```

---

## Repository Structure

```
computer-agent/
├── agent/            # Core perception, normalized actions, safety guards, and voice I/O
├── docs/             # Technical architecture, safety model, and evaluation methodology
├── docker/           # Dockerfile (Ubuntu 22.04 + XFCE4 + audio), compose, and start scripts
├── evals/            # Benchmark suite (20 tasks), eval_lock, perturbation engine, statistical reports
├── results/          # Versioned run directories, raw CSV logs, and verified summary tables
├── tests/            # Automated pytest unit test suite (127/127 passing)
├── traces/           # Step-by-step screenshots, actions, and offline HTML viewer
├── demo_conversational.py # Interactive conversational agent (text or voice)
├── demo_voice.py     # Voice-driven interactive entrypoint
└── run_demo.py       # Comparative demonstration runner
```

<details>
<summary><b>Click to expand full file tree</b></summary>

```
computer-agent/
├── agent/
│   ├── actions.py                  # Normalized coordinate conversion [0, 1000] & xdotool wrappers
│   ├── guards.py                   # StuckDetector (dHash) and 3-tier RecoveryEngine
│   ├── intent.py                   # Scikit-learn TF-IDF + Logistic Regression skill classifier
│   ├── loop.py                     # Main execution loop export (look -> guard -> act -> verify)
│   ├── perception.py               # AT-SPI traversal, OpenCV contours, numbered region indexing
│   ├── policy.py                   # Deterministic safety policy (ALLOW / CONFIRM / BLOCK)
│   ├── voice.py                    # VoiceInterface (Faster-Whisper STT + pyttsx3 TTS)
│   ├── conversation.py             # ConversationalAgent (multi-turn dialogue, explain-while-working)
│   ├── web_driver.py               # Playwright Chromium driver with DOM selector dispatch
│   ├── core/                       # Core implementation modules (actions, perception, loop, conversation)
│   ├── safety/                     # Deterministic regex policy & guard bounds
│   ├── learning/                   # UCB1 bandit, locator memory, timing calibration, store
│   ├── memory/                     # Skill distillation and smoke-test promotion gates
│   ├── skills/                     # Domain automation skills (editor, files, browser)
│   └── baselines/                  # Baseline A blind coordinate replay fixture
├── docs/
│   ├── ARCHITECTURE.md             # Subsystem technical blueprints & implementation details
│   ├── SAFETY.md                   # Threat model, policy layer description, Docker audit
│   └── EVALUATION.md               # Evaluation methodology, open anomalies, limitations
├── docker/
│   ├── Dockerfile                  # Ubuntu 24.04 + Python 3.12 + XFCE4 + AT-SPI + Audio libraries
│   ├── requirements.txt            # Pinned container Python dependencies
│   └── start.sh                    # Container startup script (Xvfb, D-Bus, noVNC)
├── evals/
│   ├── fixtures/                   # Offline HTML portals
│   ├── tasks/                      # 20 parameterized evaluation tasks (tagged gui=True/False)
│   ├── lock.py                     # Mutual exclusion display lock preventing concurrent collisions
│   ├── make_report.py              # Automated report generator from raw CSVs
│   ├── perturb.py                  # Seeded environment perturbation engine
│   └── run_suite.py                # Benchmark suite runner with manifest tracking
├── results/
│   ├── <run_id>/                   # Immutable run directories with signed manifest.json
│   ├── summary.md                  # Generated markdown summary from raw CSVs
│   └── learning_curve.png          # 5-round learning curve plot
├── scripts/
│   ├── run_matrix.py               # Sequential benchmark matrix orchestrator
│   ├── verify_no_fabrication.py    # Strict anti-fabrication auditor
│   └── verify_no_fabrication.sh    # Legacy shell wrapper
└── tests/
    ├── test_bandit.py              # UCB1 bandit convergence tests
    ├── test_conversational_agent.py # Multi-turn dialogue, explain-while-working, confirmation gating tests
    ├── test_features_v2.py         # Normalized coords, Playwright, RecoveryEngine, SoM
    ├── test_fuzzy.py               # String normalization and fuzzy matching tests
    ├── test_integrity.py           # Strict anti-fabrication regression tests
    ├── test_intent.py              # Scikit-learn classifier tests
    ├── test_learning_execution.py  # Adaptive feedback wiring divergence tests
    ├── test_lock.py                # Concurrency display lock tests
    ├── test_policy.py              # Safety policy and guard tests
    ├── test_promotion_gate.py      # 3-seed smoke-test promotion gate tests
    ├── test_resolver.py            # Layered resolver tests
    ├── test_routing.py             # Deterministic task-to-skill routing tests
    ├── test_verifier.py            # State verifier tests
    └── test_voice.py               # Offline voice STT/TTS tests
```
</details>

---

## Visual Audit Trails

The system records step-by-step screenshots, mouse click targets, and policy decisions into `traces/`. Open `traces/viewer.html` in any browser to scrub through past runs with step-by-step playback, AT-SPI tree dumps, and numbered region overlays.

---

## Limitations & Honest Engineering Notes

1. **Structured Dialogue vs. Unconstrained Reasoning:** The conversational layer interprets natural spoken and typed requests into structured multi-step task plans and provides step-by-step guidance. It relies on deterministic intent/entity matching, template generators, and optional local models — it does not execute unconstrained arbitrary shell scripts or bypass predefined safety policies.
2. **Synthetic Desktop Environment:** Tasks operate inside an isolated Docker Xvfb sandbox. Real-world desktops contain unpredictable overlays, CAPTCHAs, and anti-automation mechanisms this system is not designed to bypass.
3. **Deliberately Weak Reference Baseline:** Baseline A is an intentionally fragile reference baseline (fixed coordinates with static sleep delays). Its failure under perturbation illustrates why semantic perception is necessary, but should not be taken as conclusive proof that the overall approach is broadly superior to modern automation frameworks.
4. **Learning Scope:** Agent C's adaptive mechanisms (locator memory, strategy bandit, timing calibration) optimize for known skill parameters. They do not discover new application skills autonomously.
5. **Browser Dependency:** Non-browser tasks (Thunar, Mousepad, desktop menus) remain dependent on AT-SPI and computer vision, which have lower element recall than DOM selectors.
6. **Verified `2c7f8d5` Matrix & Open Edge Cases:** Across the fresh 540-run Docker matrix (`2c7f8d5`), Agent B (`none`) experienced `6` `step_timeout` failures on `edit_002` (`9/15` pass, `86.7%` GUI total) during OCR scans, whereas Agent C's persisted `StrategyBandit` bypassed slow lookups (`15/15` `edit_002`, `97.8%` GUI `none`, `100.0%` GUI `hostile`), leaving only `1` `step_timeout` on `files_001` (`14/15` `none`). In the standalone 5-round learning experiment (`by_round.csv` vs. `control_by_round.csv`), both conditions stayed flat at `75.0%` (`6/8`) because `experiment.py` did not start the local fixture HTTP server for `browser_001` (`0/2` per round), though Agent C promoted `13` active items from cold start (`0 -> 13`) and reduced mean round runtime in Rounds 4–5 (`17.05s–17.13s` vs. Control `19.73s–20.44s`). See [`docs/EVALUATION.md`](docs/EVALUATION.md).

---

## Contributing & License

- **Contributing:** Pull requests are welcome. All changes must include unit tests. Both `pytest tests/` and `python scripts/verify_no_fabrication.py` must pass before submitting.
- **License:** Licensed under the [MIT License](LICENSE).
