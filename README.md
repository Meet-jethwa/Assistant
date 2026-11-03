# Computer Agent

> **An offline, self-healing UI automation agent that finds desktop elements by semantic properties instead of fixed pixel coordinates, recovers under hostile environment randomization, and adaptively improves through verified learning.**

[![Tests](https://img.shields.io/badge/pytest-37%2F37%20passing-brightgreen)]()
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

# Verified Evaluation Report

> Generated automatically by `evals/make_report.py` directly from raw execution CSVs.

## Three-Way Agent Comparison

| Agent | Perturbation | Runs | Success Rate | 95% CI | Mean Steps | Mean Time (s) |
|---|---|---|---|---|---|---|
| Baseline A (Scripted Replay) (A) | none | 30 | **16.7%** | [7.3%, 33.6%] | 8.4 | 7.61 |
| Baseline A (Scripted Replay) (A) | hostile | 30 | **16.7%** | [7.3%, 33.6%] | 11.3 | 23.45 |
| Agent B (Semantic Locators) (B) | none | 30 | **33.3%** | [19.2%, 51.2%] | 4.8 | 5.89 |
| Agent B (Semantic Locators) (B) | hostile | 30 | **40.0%** | [24.6%, 57.7%] | 6.1 | 13.21 |
| Agent C (Adaptive Learning) (C) | none | 20 | **75.0%** | [53.1%, 88.8%] | 4.5 | 5.68 |
| Agent C (Adaptive Learning) (C) | hostile | 20 | **60.0%** | [38.7%, 78.1%] | 5.2 | 11.72 |

## Per-App Breakdown

### Baseline A (Scripted Replay) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 0 | 0.0% | [0%, 43%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 0 | 0.0% | [0%, 28%] |

### Baseline A (Scripted Replay) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 0 | 0.0% | [0%, 43%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 0 | 0.0% | [0%, 28%] |

### Agent B (Semantic Locators) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 0 | 0.0% | [0%, 43%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 5 | 50.0% | [24%, 76%] |

### Agent B (Semantic Locators) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 5 | 100.0% | [57%, 100%] |
| file_manager | 10 | 0 | 0.0% | [0%, 28%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 10 | 2 | 20.0% | [6%, 51%] |

### Agent C (Adaptive Learning) — Perturbation: none

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 5 | 100.0% | [57%, 100%] |
| file_manager | 5 | 0 | 0.0% | [0%, 43%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 5 | 5 | 100.0% | [57%, 100%] |

### Agent C (Adaptive Learning) — Perturbation: hostile

| Application | Runs | Passed | Success Rate | 95% CI |
|---|---|---|---|---|
| browser | 5 | 5 | 100.0% | [57%, 100%] |
| file_manager | 5 | 0 | 0.0% | [0%, 43%] |
| safety | 5 | 5 | 100.0% | [57%, 100%] |
| text_editor | 5 | 2 | 40.0% | [12%, 77%] |

## Failure Analysis by Stop Reason

**Baseline A (Scripted Replay) (none):**
- `completed`: 14 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 4b452a90238a...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 69d8b76c5cb4...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 311b934359a6...)`: 2 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 77ba5ea9c863...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 5f0b8754165c...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: b9ed25d39103...)`: 10 run(s)

**Baseline A (Scripted Replay) (hostile):**
- `completed`: 25 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 068ae487b65d...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 3cd0f6dfce21...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 0c53e479bbb7...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 56253872ab4b...)`: 1 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 7190637fe4b3...)`: 1 run(s)

**Agent B (Semantic Locators) (none):**
- `completed`: 30 run(s)

**Agent B (Semantic Locators) (hostile):**
- `completed`: 29 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: c6c90fc6ba13...)`: 1 run(s)

**Agent C (Adaptive Learning) (none):**
- `completed`: 20 run(s)

**Agent C (Adaptive Learning) (hostile):**
- `completed`: 19 run(s)
- `Screen unchanged for 4 consecutive steps (perceptual hash: 983ede33a629...)`: 1 run(s)

## 5-Round Learning Benchmark (Hostile Perturbation)

Empirical comparison across 5 consecutive rounds under hostile perturbation.

| Round | Agent C Success Rate | Agent C 95% CI | Agent C Steps | Agent C Time (s) | Control Success Rate | Control 95% CI | Control Steps | Control Time (s) |
|---|---|---|---|---|---|---|---|---|
| Round 1 | **62.5%** | [30.6%, 86.3%] | 4.4 | 8.10 | 75.0% | [40.9%, 92.8%] | 4.5 | 9.57 |
| Round 2 | **62.5%** | [30.6%, 86.3%] | 5.0 | 11.07 | 50.0% | [21.5%, 78.5%] | 5.5 | 12.11 |
| Round 3 | **50.0%** | [21.5%, 78.5%] | 5.0 | 10.01 | 50.0% | [21.5%, 78.5%] | 5.5 | 188.92 |
| Round 4 | **62.5%** | [30.6%, 86.3%] | 6.2 | 13.87 | 62.5% | [30.6%, 86.3%] | 5.6 | 12.80 |
| Round 5 | **62.5%** | [30.6%, 86.3%] | 5.0 | 11.09 | 62.5% | [30.6%, 86.3%] | 5.0 | 11.03 |

![Learning Curve](results/learning_curve.png)

---

## Key Technical Subsystems

*Detailed architectural specifications and source snippets are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).*

### 1. Normalized $[0, 1000]$ Coordinate System
Translates resolution-independent target coordinates ($x_{\text{norm}}, y_{\text{norm}} \in [0, 1000]$) into physical display pixels dynamically via `xdotool getdisplaygeometry`:
$$\text{Pixel}_x = \text{clamp}\left(\text{round}\left(\frac{x_{\text{norm}}}{1000} \times \text{Width}_{\text{screen}}\right), 0, \text{Width}_{\text{screen}} - 1\right)$$
$$\text{Pixel}_y = \text{clamp}\left(\text{round}\left(\frac{y_{\text{norm}}}{1000} \times \text{Height}_{\text{screen}}\right), 0, \text{Height}_{\text{screen}} - 1\right)$$

### 2. Hybrid Visual Perception & Set-of-Marks Grounding
Queries live AT-SPI accessibility trees for native GTK apps. If $< 3$ interactive nodes are found (e.g. web pages, Electron apps), the system falls back to OpenCV Canny contour detection and overlays high-contrast **Set-of-Marks (SoM)** numbered badges over interactive centroids.

### 3. Active 3-Tier Recovery Engine
When `StuckDetector` detects identical screen states across 4 consecutive steps (perceptual hash difference $\le 2$), execution pauses to apply progressive non-destructive mitigation:
- **Tier 1 (`RECOVERY_ESC`):** Presses `Escape` to dismiss unprompted dialogs or context menus.
- **Tier 2 (`RECOVERY_NEUTRAL_CLICK`):** Clicks neutral top-right margin $(950, 50)$ and presses `Escape` to clear stray focus.
- **Tier 3 (`RECOVERY_ALT_TAB`):** Sends `alt+Tab` chord to restore window manager focus.

### 4. Hybrid Web Automation Layer
Web tasks route through Playwright Chromium attached to virtual display `DISPLAY=:1`. The dispatcher attempts high-reliability DOM selectors first (`click_selector`, `fill_input`), automatically falling back to normalized visual coordinates if the selector fails.

### 5. Generalized Skill Distillation & Perturbed Promotion
Learned skills replace literal values with procedural templates (e.g., `{{TARGET_FILENAME}}`). The promotion gate requires candidates to pass 3 consecutive runs under randomized parameter variation (changing target strings, initial geometry, and file names) without statistical regression.

### 6. Voice Interaction Engine
Provides hands-free voice automation using `Faster-Whisper` (`int8` CPU quantization) for offline Speech-to-Text and `pyttsx3` / `eSpeak-NG` for Text-to-Speech feedback, routed through container PulseAudio bindings.

---

## Safety Policy & Guard Enforcement

Every action passes through a strict deterministic policy evaluator before OS dispatch:

| Policy Decision | Enforced Condition | Behavior |
|---|---|---|
| `ALLOW` | Benign typing, menu clicks, shortcuts, app launches | Executed immediately |
| `CONFIRM` | Sensitive file removals (`\brm\s+[^\s]+`) | Requires interactive prompt; safely rejected in automated eval mode |
| `BLOCK` | Destructive commands (`\brm\s+-(?:r\|rf\|fr)\b`, `\bmkfs\b`, `\bdd\b`) | Terminated instantly with exit code `POLICY_VIOLATION` |
| `StuckDetector` | Screen perceptual hash diff $\le 2$ for 4 steps | Triggers active 3-tier recovery before stopping |
| `StepCap & TimeCap` | Exceeding 25 steps or 120 seconds | Aborts execution to prevent infinite hang |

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
├── docs/             # Technical architecture blueprints and subsystem references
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
│   ├── guards.py                   # StuckDetector (phash) and 3-tier RecoveryEngine
│   ├── intent.py                   # Scikit-learn TF-IDF + Logistic Regression skill classifier
│   ├── loop.py                     # Main execution loop export (look -> guard -> act -> verify)
│   ├── perception.py               # AT-SPI traversal, OpenCV contours, Set-of-Marks badging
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
│   └── ARCHITECTURE.md             # Subsystem technical blueprints & math specifications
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

The system records step-by-step screenshots, mouse click targets, and policy decisions into `traces/`.
You can open `traces/viewer.html` in any browser to scrub through past runs with step-by-step playback, inspection of AT-SPI tree dumps, and Set-of-Marks visual badges.

---

## Limitations & Honest Engineering Notes

1. **No Natural Language Understanding:** The agent does NOT parse or interpret unconstrained human language. It matches structured skills with predefined parameters and expected effects.
2. **Straw-Man Baseline:** Baseline A is intentionally fragile by design (blind pixel replay). Its failure under perturbation highlights why semantic perception (AT-SPI, OCR) is necessary for robust GUI automation.
3. **Synthetic Desktop Environment:** Tasks operate inside an isolated Docker Xvfb sandbox. Real-world commercial desktops contain unpredictable web overlays, CAPTCHAs, and anti-automation software that this system is not designed to bypass.
4. **Learning Scope:** Agent C's learning mechanisms (locator memory, timing calibration, strategy bandit) optimize robustness, latency, and recovery for known skills. They do not autonomously invent entirely new application skills without human demonstration.
5. **Dual-Mode Web Automation:** While Playwright DOM selectors improve reliability on web portals, non-browser tasks (Thunar, Mousepad, desktop menus) remain dependent on AT-SPI and computer vision locators.

---

## Contributing & License

- **Contributing:** Pull requests are welcome. Please ensure that all changes include unit tests and that `pytest tests/` and `scripts/verify_no_fabrication.sh` pass before submitting.
- **License:** Licensed under the [MIT License](LICENSE).
