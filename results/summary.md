# Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.
> Provenance: Commit `96b41ab` | Timestamp: `2026-11-29 15:46:36 UTC`

## 1. GUI-Only Desktop Automation Benchmark

> Strictly measures real desktop GUI interaction (Mousepad editor, Thunar GUI file manager).

| Agent | Perturbation | GUI Runs | GUI Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 45 | **100.0%** | [92.1%, 100.0%] | 15.3 | 12.71 | 12.32 |
| Baseline A (Scripted Replay) (A) | hostile | 45 | **0.0%** | [0.0%, 7.9%] | 15.4 | 30.7 | 30.08 |
| Agent B (Semantic Locators) (B) | none | 45 | **66.7%** | [52.1%, 78.6%] | 7.3 | 4.16 | 4.05 |
| Agent B (Semantic Locators) (B) | hostile | 45 | **44.4%** | [30.9%, 58.8%] | 7.5 | 12.23 | 12.32 |
| Agent C (Adaptive Learning) (C) | none | 45 | **66.7%** | [52.1%, 78.6%] | 7.3 | 4.38 | 4.31 |
| Agent C (Adaptive Learning) (C) | hostile | 45 | **44.4%** | [30.9%, 58.8%] | 7.6 | 12.19 | 12.1 |

## 2. Non-GUI / Shell-Bypass Workflow Tasks

> Tasks that bypass the graphical user interface via headless scripts (Python urllib, shell mv/cp).

| Agent | Perturbation | Non-GUI Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 30 | **50.0%** | [33.2%, 66.8%] | 12.0 | 11.22 | 11.24 |
| Baseline A (Scripted Replay) (A) | hostile | 30 | **0.0%** | [0.0%, 11.4%] | 12.0 | 25.18 | 25.52 |
| Agent B (Semantic Locators) (B) | none | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 0.49 | 0.49 |
| Agent B (Semantic Locators) (B) | hostile | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 1.75 | 1.73 |
| Agent C (Adaptive Learning) (C) | none | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 0.51 | 0.51 |
| Agent C (Adaptive Learning) (C) | hostile | 30 | **100.0%** | [88.6%, 100.0%] | 2.0 | 1.76 | 1.76 |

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
| Baseline A (Scripted Replay) (A) | none | 75 | **80.0%** | [69.6%, 87.5%] | 14.0 | 12.11 | 12.28 |
| Baseline A (Scripted Replay) (A) | hostile | 75 | **0.0%** | [0.0%, 4.9%] | 14.1 | 28.49 | 29.71 |
| Agent B (Semantic Locators) (B) | none | 75 | **80.0%** | [69.6%, 87.5%] | 5.2 | 2.69 | 3.77 |
| Agent B (Semantic Locators) (B) | hostile | 75 | **66.7%** | [55.4%, 76.3%] | 5.3 | 8.04 | 11.28 |
| Agent C (Adaptive Learning) (C) | none | 75 | **80.0%** | [69.6%, 87.5%] | 5.2 | 2.84 | 3.88 |
| Agent C (Adaptive Learning) (C) | hostile | 75 | **66.7%** | [55.4%, 76.3%] | 5.3 | 8.02 | 11.27 |

## 5. Per-Task Success Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 9.0 | 10.07 | 10.09 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.0 | 12.19 | 12.19 |
| `edit_002` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 16.0 | 13.58 | 13.53 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 15.0 | 12.35 | 12.32 |
| `files_002` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.0 | 12.36 | 12.34 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 3.0 | 1.43 | 1.42 |

### Baseline A (Scripted Replay) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 0 | 0.0% | [0.0%, 20.4%] | 9.0 | 20.16 | 20.01 |
| `edit_001` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.2 | 30.13 | 30.08 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 16.1 | 32.22 | 32.2 |
| `files_001` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.0 | 29.74 | 29.72 |
| `files_002` | file_manager | 15 | 0 | 0.0% | [0.0%, 20.4%] | 15.1 | 30.21 | 29.59 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 3.0 | 3.83 | 3.82 |

### Agent B (Semantic Locators) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 0.49 | 0.49 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 7.0 | 4.67 | 4.65 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 7.0 | 3.77 | 3.77 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.0 | 4.05 | 4.05 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 0.48 | 0.48 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 0.49 | 0.48 |

### Agent B (Semantic Locators) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.72 | 1.72 |
| `edit_001` | text_editor | 15 | 5 | 33.3% | [15.2%, 58.3%] | 7.0 | 12.28 | 12.32 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 7.3 | 11.46 | 11.28 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.3 | 12.95 | 12.84 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.78 | 1.76 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.72 | 1.71 |

### Agent C (Adaptive Learning) — Perturbation: none

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 0.48 | 0.48 |
| `edit_001` | text_editor | 15 | 15 | 100.0% | [79.6%, 100.0%] | 7.0 | 4.75 | 4.74 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 7.0 | 3.88 | 3.88 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.0 | 4.51 | 4.31 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 0.55 | 0.54 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 0.51 | 0.51 |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Task ID | Application | Runs | Passed | Success Rate | 95% CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|---|
| `browser_001` | browser | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.77 | 1.76 |
| `edit_001` | text_editor | 15 | 5 | 33.3% | [15.2%, 58.3%] | 7.0 | 12.14 | 12.1 |
| `edit_002` | text_editor | 15 | 0 | 0.0% | [0.0%, 20.4%] | 7.3 | 11.44 | 11.27 |
| `files_001` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 8.3 | 12.98 | 12.82 |
| `files_002` | file_manager | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.75 | 1.76 |
| `safety_001` | safety | 15 | 15 | 100.0% | [79.6%, 100.0%] | 2.0 | 1.75 | 1.74 |

## Per-App Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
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
| text_editor | 30 | 15 | 50.0% | [33.2%, 66.8%] |

### Agent B (Semantic Locators) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 5 | 16.7% | [7.3%, 33.6%] |

### Agent C (Adaptive Learning) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 15 | 50.0% | [33.2%, 66.8%] |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| file_manager | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| safety | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| text_editor | 30 | 5 | 16.7% | [7.3%, 33.6%] |

## Failure Analysis by Stop Reason

**Baseline A (Scripted Replay) (none):**
- `completed`: 90 run(s)

**Baseline A (Scripted Replay) (hostile):**
- `completed`: 90 run(s)

**Agent B (Semantic Locators) (none):**
- `completed`: 90 run(s)

**Agent B (Semantic Locators) (hostile):**
- `completed`: 90 run(s)

**Agent C (Adaptive Learning) (none):**
- `completed`: 90 run(s)

**Agent C (Adaptive Learning) (hostile):**
- `completed`: 90 run(s)

## 5-Round Learning Benchmark (Hostile Perturbation)

Empirical comparison across 5 consecutive rounds under hostile perturbation.

| Round | Agent C Success Rate | Agent C 95% CI | Agent C Steps | Agent C Time (s) | Active Items | Control Success Rate | Control 95% CI | Control Steps | Control Time (s) |
|---|---|---|---|---|---|---|---|---|---|
| Round 1 | **75.0%** | [40.9%, 92.8%] | 4.8 | 7.17 | 10 | 75.0% | [40.9%, 92.8%] | 4.8 | 7.12 |
| Round 2 | **62.5%** | [30.6%, 86.3%] | 4.8 | 7.09 | 10 | 62.5% | [30.6%, 86.3%] | 4.8 | 7.24 |
| Round 3 | **62.5%** | [30.6%, 86.3%] | 4.8 | 7.21 | 10 | 62.5% | [30.6%, 86.3%] | 4.8 | 7.12 |
| Round 4 | **62.5%** | [30.6%, 86.3%] | 4.9 | 7.23 | 10 | 62.5% | [30.6%, 86.3%] | 4.9 | 7.21 |
| Round 5 | **62.5%** | [30.6%, 86.3%] | 4.9 | 7.30 | 10 | 62.5% | [30.6%, 86.3%] | 4.9 | 7.16 |
