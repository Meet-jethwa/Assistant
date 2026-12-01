# Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.
> Provenance: Commit `b8a86c6` | Timestamp: `2026-12-01 07:53:44 UTC`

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
| Round 1 | **100.0%** | [83.9%, 100.0%] | 10.4 | 24.45 | 22 | 100.0% | [83.9%, 100.0%] | 10.6 | 27.52 |
| Round 2 | **100.0%** | [83.9%, 100.0%] | 11.8 | 37.46 | 22 | 100.0% | [83.9%, 100.0%] | 11.5 | 37.48 |
| Round 3 | **100.0%** | [83.9%, 100.0%] | 11.3 | 32.36 | 22 | 100.0% | [83.9%, 100.0%] | 11.3 | 33.28 |
| Round 4 | **100.0%** | [83.9%, 100.0%] | 11.7 | 36.14 | 22 | 100.0% | [83.9%, 100.0%] | 11.8 | 39.30 |
| Round 5 | **100.0%** | [83.9%, 100.0%] | 10.9 | 28.13 | 22 | 100.0% | [83.9%, 100.0%] | 10.9 | 30.14 |

![Learning Curve](results/learning_curve.png)
