# Computer Agent

> **An offline-oriented Linux desktop automation prototype combining accessibility-based perception, classical computer vision, structured skills, and bounded recovery.**

[![Tests](https://img.shields.io/badge/pytest-37%2F37%20passing-brightgreen)](tests/)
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
- **Zero fabrication guarantee:** Every number in every report originates from code that actually ran. Results are compiled automatically by `evals/make_report.py` from raw execution CSVs. The anti-fabrication gate `scripts/verify_no_fabrication.sh` verifies this continuously.

---

## Project Status & Milestones

| Milestone | Status | Description |
|---|---|---|
| **Phase A: Clean-up & Honesty Reset** | **Done** | Purged legacy mocked benchmarks; isolated hardcoded coordinates into Baseline A fixture; reset commit log. |
| **Phase B: Hostile Environment & Baseline A** | **Done** | Implemented seeded environment perturbations (window repositioning, launch delay, zenity popups); benchmarked Baseline A across 30 runs. |
| **Phase C: Semantic Locators (Agent B)** | **Done** | Implemented AT-SPI tree walker, OCR word matching, multi-scale template matcher, interruption handler, and 20 eval tasks. |
| **Phase D: Safety Policy & Guards** | **Done** | Enforced word-boundary regex policies, StepCap, TimeCap, and dHash StuckDetector. Verified zero false positives. |
| **Phase E: Adaptive Learning (Agent C)** | **Done** | Persistent KnowledgeStore JSON schema, UCB1 strategy bandit, locator memory, timing calibration, and 3-seed regression promotion gate. |
| **Phase F: Quality Assurance & Verification** | **Done** | Automated reports via `evals/make_report.py`, verified anti-fabrication gate (`scripts/verify_no_fabrication.sh`). |
| **Phase G: Advanced Reliability & Grounding** | **Done** | Normalized [0, 1000] coordinate grid, Playwright hybrid DOM dispatcher, 3-tier RecoveryEngine, numbered visual region indexing. |
| **Phase H: Voice-Driven Interaction** | **Done** | Faster-Whisper offline STT, pyttsx3/eSpeak TTS, PulseAudio container binding, `demo_voice.py`, 37/37 unit tests passing. |

---

## Empirical Benchmark Results
[![Docker](https://img.shields.io/badge/docker-isolated%20sandbox-blue)]()
[![Model](https://img.shields.io/badge/LLM%2FVLM-None%20(Classical%20Only)-lightgrey)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## Table of Contents
- [Overview & Architecture](#overview--architecture)
- [Absolute Hard Constraints](#absolute-hard-constraints)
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

## Overview & Architecture

`computer-agent` operates a virtual Linux desktop inside an isolated Docker sandbox (`Xvfb` + `XFCE4` + `xdotool` + `pyatspi` + `noVNC`).

Instead of brittle coordinate sequences that break whenever windows shift or dialogs pop up, the agent resolves targets through semantic perception, executes via a hybrid dispatch engine, and recovers automatically from frozen states.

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
| - Set-of-Marks Badges |      | - 3-Tier Recovery     |      | - Offline Voice I/O   |
+-----------------------+      +-----------------------+      +-----------------------+
                                           │
                                           ▼
+---------------------------------------------------------------------------------------+
|                     State Verifier & Adaptive Knowledge Store                         |
|             (Concrete file/process checks, UCB1 bandit, locator memory)               |
+---------------------------------------------------------------------------------------+
```

---

## Absolute Hard Constraints

- **Zero LLMs or VLMs:** No OpenAI, Anthropic, Ollama, Qwen, or Hugging Face transformers. All perception, resolution, and decisions rely strictly on deterministic classical algorithms (AT-SPI, OpenCV, Tesseract OCR, scikit-learn, UCB1 multi-armed bandit).
- **100% Offline Sandbox:** Runs completely inside Docker. Never executes commands or touches the host machine.
- **Not a General-Purpose Chat Agent:** The system does not parse free-form conversational text. Tasks are structured sequences of parameterized skills with verified preconditions and observable postconditions.
- **Zero Fabrication Guarantee:** Every number in every report, chart, or table originates from code that actually ran. Results sections are compiled automatically by `evals/make_report.py` directly from raw execution CSVs.

---

## Project Status & Milestones

| Milestone | Status | Description |
|---|---|---|
| **Phase A: Clean-up & Honesty Reset** | **Done** | Purged legacy mocked benchmarks; isolated hardcoded coordinates into Baseline A fixture; reset commit log. |
| **Phase B: Hostile Environment & Baseline A** | **Done** | Implemented seeded environment perturbations (window repositioning, launch delay, zenity popups); benchmarked Baseline A across 30 runs. |
| **Phase C: Semantic Locators (Agent B)** | **Done** | Implemented AT-SPI tree walker, OCR word matching, multi-scale template matcher, interruption handler, and 20 eval tasks. |
| **Phase D: Safety Policy & Guards** | **Done** | Enforced word-boundary regex policies (`\brm\b`), StepCap, TimeCap, and perceptual hash StuckDetector. Verified zero false positives. |
| **Phase E: Adaptive Learning (Agent C)** | **Done** | Persistent KnowledgeStore JSON schema, UCB1 strategy bandit, locator memory, timing calibration, and 3-seed regression promotion gate. |
| **Phase F: Quality Assurance & Verification** | **Done** | Automated reports via `evals/make_report.py`, verified anti-fabrication gate (`scripts/verify_no_fabrication.sh`). |
| **Phase G: Advanced Reliability & Grounding** | **Done** | Normalized [0, 1000] coordinate grid, Playwright hybrid DOM dispatcher, 3-tier RecoveryEngine backtracking, Set-of-Marks visual grounding. |
| **Phase H: Voice-Driven Interaction** | **Done** | Faster-Whisper offline STT, pyttsx3 / eSpeak TTS, PulseAudio sound routing, `demo_voice.py` hands-free loop, 37/37 unit tests passing. |

---

## Empirical Benchmark Results

> [!IMPORTANT]
> **Evaluation scope:** Results are based on synthetic tasks executed in a Docker-hosted Xvfb desktop environment. They should not be interpreted as real-world desktop reliability. Sample sizes differ across configurations (Agent C uses 20 runs vs 30 for A/B). The Agent C `file_manager` results (0/5 under both conditions) indicate an unresolved failure area that requires root-cause analysis. The Round 3 control time of 188.92 s is an anomaly that exceeds the 120 s `TimeCap` and is documented as an open investigation item in [`docs/EVALUATION.md`](docs/EVALUATION.md). The learning experiment is preliminary: 5 rounds at 8 runs each do not establish statistical generalization.

### Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.

### Three-Way Agent Comparison

| Agent | Perturbation | Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) |
|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 30 | **16.7%** | [7.3%, 33.6%] | 8.4 | 7.61 |
| Baseline A (Scripted Replay) (A) | hostile | 30 | **16.7%** | [7.3%, 33.6%] | 11.3 | 23.45 |
| Agent B (Semantic Locators) (B) | none | 30 | **33.3%** | [19.2%, 51.2%] | 4.8 | 5.89 |
| Agent B (Semantic Locators) (B) | hostile | 30 | **40.0%** | [24.6%, 57.7%] | 6.1 | 13.21 |
| Agent C (Adaptive Learning) (C) | none | 20 | **75.0%** | [53.1%, 88.8%] | 4.5 | 5.68 |
| Agent C (Adaptive Learning) (C) | hostile | 20 | **60.0%** | [38.7%, 78.1%] | 5.2 | 11.72 |

### Per-App Breakdown

#### Baseline A (Scripted Replay) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 0 | 0.0% | [0%, 43%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 0 | 0.0% | [0%, 28%] |

#### Baseline A (Scripted Replay) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 0 | 0.0% | [0%, 43%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 0 | 0.0% | [0%, 28%] |

#### Agent B (Semantic Locators) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 0 | 0.0% | [0%, 43%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 5 | 50.0% | [24%, 76%] |

#### Agent B (Semantic Locators) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 5 | 100.0% | [57%, 100%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 2 | 20.0% | [6%, 51%] |

#### Agent C (Adaptive Learning) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 5 | 100.0% | [57%, 100%] |
| file_manager | 5 | 0 | 0.0% | [0%, 43%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 5 | 5 | 100.0% | [57%, 100%] |

#### Agent C (Adaptive Learning) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 5 | 100.0% | [57%, 100%] |
| file_manager | 5 | 0 | 0.0% | [0%, 43%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 5 | 2 | 40.0% | [12%, 77%] |

### Failure Analysis by Stop Reason

**Baseline A (Scripted Replay) (none):**
- `completed`: 14 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 4b452a90238a...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 69d8b76c5cb4...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 311b934359a6...)`: 2 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 77ba5ea9c863...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 5f0b8754165c...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: b9ed25d39103...)`: 10 run(s)

**Baseline A (Scripted Replay) (hostile):**
- `completed`: 25 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 068ae487b65d...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 3cd0f6dfce21...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 0c53e479bbb7...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 56253872ab4b...)`: 1 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 7190637fe4b3...)`: 1 run(s)

**Agent B (Semantic Locators) (none):**
- `completed`: 30 run(s)

**Agent B (Semantic Locators) (hostile):**
- `completed`: 29 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: c6c90fc6ba13...)`: 1 run(s)

**Agent C (Adaptive Learning) (none):**
- `completed`: 20 run(s)

**Agent C (Adaptive Learning) (hostile):**
- `completed`: 19 run(s)
- `Screen near-identical for 4 consecutive steps (dHash: 983ede33a629...)`: 1 run(s)

### 5-Round Learning Benchmark (Hostile Perturbation)

Preliminary comparison across 5 consecutive rounds (8 runs each) under hostile perturbation. See [`docs/EVALUATION.md`](docs/EVALUATION.md) for limitations and the Round 3 anomaly investigation.

| Round | Agent C Success Rate | Agent C 95% CI | Agent C Steps | Agent C Time (s) | Control Success Rate | Control 95% CI | Control Steps | Control Time (s) |
|---|---|---|---|---|---|---|---|---|
| Round 1 | **62.5%** | [30.6%, 86.3%] | 4.4 | 8.10 | 75.0% | [40.9%, 92.8%] | 4.5 | 9.57 |
| Round 2 | **62.5%** | [30.6%, 86.3%] | 5.0 | 11.07 | 50.0% | [21.5%, 78.5%] | 5.5 | 12.11 |
| Round 3 | **50.0%** | [21.5%, 78.5%] | 5.0 | 10.01 | 50.0% | [21.5%, 78.5%] | 5.5 | 188.92 ⚠️ |
| Round 4 | **62.5%** | [30.6%, 86.3%] | 6.2 | 13.87 | 62.5% | [30.6%, 86.3%] | 5.6 | 12.80 |
| Round 5 | **62.5%** | [30.6%, 86.3%] | 5.0 | 11.09 | 62.5% | [30.6%, 86.3%] | 5.0 | 11.03 |

⚠️ Round 3 control time (188.92 s) exceeds the configured 120 s `TimeCap`. This is an open anomaly — see [`docs/EVALUATION.md`](docs/EVALUATION.md).

![Learning Curve](results/learning_curve.png)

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

---

## Safety Policy & Guard Enforcement

Every action passes through a deterministic policy evaluator before OS dispatch:

| Policy Decision | Enforced Condition | Behavior |
|---|---|---|
| `ALLOW` | Benign typing, menu clicks, shortcuts, app launches | Executed immediately |
| `CONFIRM` | Sensitive file removals (`\brm\s+[^\s]+`) | Requires interactive prompt; rejected in automated eval mode |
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

### 2. Run Voice Agent (Hands-Free)
Launch interactive offline voice control:
```bash
docker exec -it -e DISPLAY=:1 computer-agent python3 /app/demo_voice.py
```

### 3. Run Side-by-Side Comparison Demo
Executes a task under identical hostile perturbation comparing Baseline A and Agent C:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101
```

### 4. Run the Full Unit Test Suite (37 Tests)
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/ -v
```

### 5. Run Empirical Benchmark Suite
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/evals/run_suite.py --agent C --perturb hostile --repeats 5
```

### 6. Generate Verified Reports
```bash
# Update summary.md and README results
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/make_report.py

# Verify zero data fabrication
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent bash /app/scripts/verify_no_fabrication.sh
```

---

## Repository Structure

```
computer-agent/
├── agent/            # Core perception, normalized actions, safety guards, and voice I/O
├── docs/             # Technical architecture, safety model, and evaluation methodology
├── docker/           # Dockerfile (Ubuntu 22.04 + XFCE4 + audio), compose, and start scripts
├── evals/            # Benchmark suite (20 tasks), perturbation engine, statistical reports
├── results/          # Raw CSV evaluation logs and verified summary tables
├── tests/            # Automated pytest unit test suite (37/37 passing)
├── traces/           # Step-by-step screenshots, actions, and offline HTML viewer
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
│   ├── web_driver.py               # Playwright Chromium driver with DOM selector dispatch
│   ├── core/                       # Core implementation modules (actions, perception, loop, etc.)
│   ├── safety/                     # Deterministic regex policy & guard bounds
│   ├── learning/                   # UCB1 bandit, locator memory, timing calibration, store
│   ├── memory/                     # Skill distillation and perturbed promotion gates
│   ├── skills/                     # Domain automation skills (editor, files, browser)
│   └── baselines/                  # Baseline A blind coordinate replay fixture
├── docs/
│   ├── ARCHITECTURE.md             # Subsystem technical blueprints & implementation details
│   ├── SAFETY.md                   # Threat model, policy layer description, Docker audit
│   └── EVALUATION.md               # Evaluation methodology, open anomalies, limitations
├── docker/
│   ├── Dockerfile                  # Ubuntu 22.04 + XFCE4 + AT-SPI + Audio libraries
│   ├── requirements.txt            # Pinned container Python dependencies
│   └── start.sh                    # Container startup script (Xvfb, D-Bus, noVNC)
├── evals/
│   ├── fixtures/                   # Offline HTML portals
│   ├── tasks/                      # 20 parameterized evaluation tasks
│   ├── make_report.py              # Automated report generator from raw CSVs
│   ├── perturb.py                  # Seeded environment perturbation engine
│   └── run_suite.py                # Benchmark suite runner
├── results/
│   ├── summary.md                  # Generated markdown summary from raw CSVs
│   └── learning_curve.png          # 5-round learning curve plot
├── scripts/
│   └── verify_no_fabrication.sh    # Integrity check: cross-checks claims against summary.md
└── tests/
    ├── test_bandit.py              # UCB1 bandit convergence tests
    ├── test_features_v2.py         # Normalized coords, Playwright, RecoveryEngine, SoM
    ├── test_fuzzy.py               # String normalization and fuzzy matching tests
    ├── test_intent.py              # Scikit-learn classifier tests
    ├── test_policy.py              # Safety policy and guard tests
    ├── test_promotion_gate.py      # 3-seed regression promotion gate tests
    ├── test_resolver.py            # Layered resolver tests
    ├── test_verifier.py            # State verifier tests
    └── test_voice.py               # Offline voice STT/TTS tests
```
</details>

---

## Visual Audit Trails

The system records step-by-step screenshots, mouse click targets, and policy decisions into `traces/`. Open `traces/viewer.html` in any browser to scrub through past runs with step-by-step playback, AT-SPI tree dumps, and numbered region overlays.

---

## Limitations & Honest Engineering Notes

1. **No Natural Language Understanding:** The agent does NOT parse free-form conversational text. It matches structured skills with predefined parameters and verified preconditions.
2. **Synthetic Desktop Environment:** Tasks operate inside an isolated Docker Xvfb sandbox. Real-world desktops contain unpredictable overlays, CAPTCHAs, and anti-automation mechanisms this system is not designed to bypass.
3. **Intentional Baseline:** Baseline A uses blind pixel replay by design. Its failure under perturbation demonstrates why semantic perception is necessary — not an implementation defect.
4. **Learning Scope:** Agent C's adaptive mechanisms (locator memory, strategy bandit, timing calibration) optimize for known skill parameters. They do not discover new application skills autonomously.
5. **Browser Dependency:** Non-browser tasks (Thunar, Mousepad, desktop menus) remain dependent on AT-SPI and computer vision, which have lower element recall than DOM selectors.
6. **Agent C file_manager (0/5):** Both Agent C evaluation conditions show 0/5 success for file_manager tasks. Root cause is undetermined and documented as an open gap in [`docs/EVALUATION.md`](docs/EVALUATION.md).

---

## Contributing & License

- **Contributing:** Pull requests are welcome. All changes must include unit tests. Both `pytest tests/` and `scripts/verify_no_fabrication.sh` must pass before submitting.
- **License:** Licensed under the [MIT License](LICENSE).
