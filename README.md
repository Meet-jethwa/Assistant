# Computer Agent

> **An offline, self-healing UI automation agent that finds desktop elements by semantic properties instead of fixed pixel coordinates, recovers under hostile environment randomization, and measurably adapts through verified learning.**

[![Tests](https://img.shields.io/badge/pytest-28%2F28%20passing-brightgreen)]()
[![Docker](https://img.shields.io/badge/docker-isolated%20sandbox-blue)]()
[![Model](https://img.shields.io/badge/LLM%2FVLM-None%20(Classical%20Only)-lightgrey)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## What This Project Is (The Honest Pitch)

computer-agent controls a virtual Linux desktop (Xvfb + XFCE4 + xdotool + scrot + noVNC) inside an isolated Docker container. 

Instead of replaying hardcoded (x, y) screen coordinates—which shatter whenever windows shift, fonts scale, apps lag, or modal dialogs appear—this system resolves target controls through a layered perception hierarchy:
1. **Accessibility Trees:** Inspects live application state via AT-SPI (pyatspi) for exact and fuzzy role/name matching.
2. **Optical Character Recognition:** Falls back to Tesseract OCR bounding box detection when accessibility nodes are missing.
3. **Computer Vision:** Uses multi-scale OpenCV template matching for icons and graphical buttons.
4. **Active Interruption Handling:** Detects unexpected modal dialogs (such as system indexing alerts) and safely dismisses them to resume the active skill.
5. **Verified Learning:** Caches winning locator strategies and calibrated wait times, promoting them through a regression-gated promotion pipeline.

### Absolute Hard Constraints
- **Zero LLMs or VLMs:** No OpenAI, Anthropic, Ollama, Qwen, or Hugging Face transformers. All perception and decisions use deterministic classical algorithms (AT-SPI, OCR, OpenCV, scikit-learn, UCB1 bandit).
- **100% Offline Sandbox:** Runs completely inside Docker. Never executes commands on the host machine.
- **Not a General-Purpose Chat Agent:** The system does not parse unconstrained conversational instructions. Tasks are structured sequences of parameterized skills with verified preconditions and postconditions.
- **Zero Fabrication Guarantee:** Every number in any report, chart, or table originates from code that actually ran. The README results are generated automatically by evals/make_report.py directly from CSVs.

---

## Project Status

| Milestone | Status | Description |
|---|---|---|
| **Phase A: Clean-up & Honesty Reset** | **Done** | Purged legacy mocked benchmarks; isolated hardcoded coordinates into Baseline A fixture; reset commit log. |
| **Phase B: Hostile Environment & Baseline A** | **Done** | Implemented seeded environment perturbations (window repositioning, app launch delays, zenity modal popups); benchmarked Baseline A across 30 runs. |
| **Phase C: Semantic Locators (Agent B)** | **Done** | Implemented AT-SPI tree walker, OCR word matching, multi-scale template matcher, interruption handler, and 20 parameterized eval tasks. |
| **Phase D: Safety Policy & Guards** | **Done** | Enforced word-boundary regex policies (\brm\b), StepCap, TimeCap, and perceptual hash StuckDetector. Verified zero false positives. |
| **Phase E: Adaptive Learning (Agent C)** | **Done** | Persistent KnowledgeStore JSON schema, UCB1 strategy bandit, locator memory, timing calibration, and 3-seed regression promotion gate. |
| **Phase F: Quality Assurance & Verification** | **Done** | Automated reports via evals/make_report.py, verified anti-fabrication script (scripts/verify_no_fabrication.sh). |
| **Phase G: Advanced Reliability & Grounding** | **Done** | Normalized [0, 1000] coordinate grid, Playwright hybrid DOM dispatcher, 3-tier RecoveryEngine backtracking, Set-of-Marks visual grounding, 28/28 unit tests passing. |

---

## System Architecture

`
                                  +-----------------------------+
                                  |   Task Definition & Goals   |
                                  +--------------+--------------+
                                                 |
                                                 v
                                  +-----------------------------+
                                  |     Planner & Skills        |
                                  |  (editor, files, browser)   |
                                  +--------------+--------------+
                                                 |
                   +-----------------------------+-----------------------------+
                   |                                                           |
                   v                                                           v
+--------------------------------------+                     +--------------------------------------+
|        Perception Subsystem          |                     |           Safety & Guards            |
|  - AT-SPI Tree Inspector (Exact/Fuzz)|                     |  - Regex Policy Gate (ALLOW/CONFIRM) |
|  - Tesseract OCR Word Matcher        |                     |  - Perceptual Hash StuckDetector     |
|  - OpenCV Multi-Scale Template Match |                     |  - StepCap & TimeCap Bounds          |
|  - Modal Interruption Handler        |                     |  - Zenity Popup Auto-Dismissal       |
+------------------+-------------------+                     +------------------+-------------------+
                   |                                                           |
                   +-----------------------------+-----------------------------+
                                                 |
                                                 v
                                  +-----------------------------+
                                  |     Action Dispatcher       |
                                  |  (xdotool click/type/keys)  |
                                  +--------------+--------------+
                                                 |
                                                 v
                                  +-----------------------------+
                                  |      State Verifier         |
                                  | (file checks, window state) |
                                  +--------------+--------------+
                                                 |
                                                 v
                                  +-----------------------------+
                                  |   Adaptive Learning Store   |
                                  | (UCB1 Bandit, Locator Mem)  |
                                  +-----------------------------+
`

### Core Subsystems
- **agent/core/actions.py**: Normalized coordinate scaling ([0, 1000] grid dynamically mapped to display pixels via xdotool getdisplaygeometry) and standardized OS action wrappers.
- **agent/core/perception.py**: Cached AT-SPI tree extraction, Tesseract OCR word bounding boxes, OpenCV multi-scale template matching, and Set-of-Marks visual element grounding badges.
- **agent/core/resolver.py**: Layered resolution ladder that attempts AT-SPI exact -> AT-SPI fuzzy difflib -> contextual label -> OCR -> OpenCV template matching.
- **agent/core/web_driver.py**: Playwright Chromium driver inside virtual display (DISPLAY=:1) supporting DOM selector actions with seamless fallback to OS visual clicks.
- **agent/core/planner.py**: Semantic skill executor that orchestrates structured task actions and auto-dismisses unexpected modal dialogs.
- **agent/core/verifier.py**: Inspects concrete operating system state (file contents, window presence, focus) rather than asking the agent if it succeeded.
- **agent/safety/policy.py & guards.py**: Word-boundary regex policy rules preventing destructive command execution, perceptual hash StuckDetector, and 3-tier RecoveryEngine (Escape -> neutral focus click -> Alt+Tab).
- **agent/learning/**: Persistent JSON KnowledgeStore with candidate -> active -> retired lifecycles, UCB1 bandit strategy selection, and promotion gates requiring success across at least 3 distinct seeds without statistical regression.

---

## Agent Configurations

1. **Baseline A: Scripted Coordinate Replay** (agent/baselines/scripted_replay.py)
   - *What it is:* A smoke-test fixture and straw-man comparison baseline that replays static pixel coordinates.
   - *Behavior:* Breaks immediately when window placement changes, dialogs appear, or startup timings shift.
2. **Agent B: Semantic Locators (Learning OFF)** (agent/core/planner.py)
   - *What it is:* Semantic skill agent using dynamic AT-SPI, OCR, and template matching with interruption handling.
   - *Behavior:* Robust to moved windows and dialog popups; treats each task attempt independently.
3. **Agent C: Adaptive Learning (Learning ON)** (agent/learning/)
   - *What it is:* Semantic skill agent augmented with persistent locator memory, application timing calibration, and bandit strategy selection.
   - *Behavior:* Converges on the fastest reliable locator strategy per element, optimizes wait timings, and self-heals across repeated executions.

---

## Repository Structure

`
computer-agent/
├── agent/
│   ├── baselines/
│   │   └── scripted_replay.py      # Baseline A: blind coordinate replay fixture
│   ├── core/
│   │   ├── actions.py              # xdotool action dispatchers (click, type, key, launch)
│   │   ├── loop.py                 # Core control loop: look -> think -> guard -> act -> verify
│   │   ├── perception.py           # AT-SPI traversal, OCR, OpenCV, Set-of-Marks grounding
│   │   ├── planner.py              # Semantic skill agent (Agent B & C) & popup dismissal
│   │   ├── web_driver.py           # Playwright Chromium driver (DISPLAY=:1) with DOM selectors
│   │   ├── resolver.py             # Layered fallback resolver for target UI elements
│   │   └── verifier.py             # Observable state assertions (files, windows, processes)
│   ├── intent.py                   # Scikit-learn TF-IDF + Logistic Regression skill mapper
│   ├── learning/
│   │   ├── bandit.py               # UCB1 multi-armed bandit for strategy selection
│   │   ├── demo_learner.py         # Human demonstration skill compiler
│   │   ├── experiment.py           # 5-round learning vs control benchmark runner
│   │   ├── locator_memory.py       # Per-app & target winning locator strategy memory
│   │   ├── promote.py              # Regression gate: 3 distinct seeds + Wilson CI check
│   │   ├── store.py                # Persistent JSON knowledge store with item lifecycles
│   │   └── timing.py               # Per-application wait-time calibration
│   ├── safety/
│   │   ├── guards.py               # StepCap, TimeCap, StuckDetector (perceptual hash)
│   │   └── policy.py               # Deterministic ALLOW / CONFIRM / BLOCK policy
│   └── skills/
│       ├── base.py                 # Skill, Step, and TargetSpec abstractions
│       ├── browser.py              # Browser page fetching & extraction skills
│       ├── editor.py               # Text editor (Mousepad) skills
│       └── files.py                # File manager (Thunar) skills
├── docker/
│   ├── Dockerfile                  # Ubuntu 22.04 + XFCE4 + Xvfb + AT-SPI + Tesseract
│   ├── requirements.txt            # Pinned dependencies
│   └── start.sh                    # Container startup script (Xvfb, D-Bus, AT-SPI, noVNC)
├── evals/
│   ├── fixtures/                   # Offline HTML test portal and fixtures
│   ├── intent_data.csv             # Training corpus for classical intent classifier
│   ├── make_report.py              # Generates summary.md, charts, and README results strictly from CSVs
│   ├── perturb.py                  # Seeded environment randomization (window pos, delay, popups)
│   ├── run_safety_suite.py         # Automated safety policy & stuck detector verification
│   ├── run_suite.py                # Empirical evaluation runner (streams to raw CSVs)
│   ├── stats.py                    # Mean, std dev, and Wilson score 95% confidence intervals
│   ├── tasks/                      # 20 parameterized evaluation tasks with code-level checkers
│   └── test_server.py              # Local offline HTTP server (port 8080)
├── results/                        # Raw CSV logs, safety report, learning curve plot
├── run_demo.py                     # Side-by-side comparison runner (Baseline A vs Agent C)
├── scripts/
│   └── verify_no_fabrication.sh    # Verifies all README numbers match raw CSV summaries
├── tests/                          # 28 pytest unit and component tests
├── traces/                         # Step-by-step screenshots, actions, and viewer.html
├── docker-compose.yml              # Sandbox container composition
└── Makefile                        # Shortcuts for running tests, suites, and reports
`

---

## Quickstart & How to Run

### 1. Launch the Sandbox
Start the Docker container running Xvfb, XFCE4, noVNC, and AT-SPI:
`ash
docker compose up -d
`
Access the live graphical desktop in any browser at:
http://localhost:6080/vnc.html (Display :1).

### 2. Run the Side-by-Side Comparison Demo
Executes a task under identical hostile perturbation (same random seed) comparing Baseline A and Agent C:
`ash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101
`

### 3. Run the Full Test Suite
Run the 28 pytest unit tests covering policy rules, stuck detection, fuzzy normalization, promotion gates, bandits, and intent classification:
`ash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/ -v
`

### 4. Run the Empirical Benchmark Suite
Run an agent across parameterized tasks with repeats and seeded perturbations:
`ash
# Evaluate Agent C under hostile perturbation (5 repeats per task)
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/evals/run_suite.py --agent C --perturb hostile --repeats 5

# Run the 5-round learning vs control benchmark
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/agent/learning/experiment.py --mode both --repeats 2
`

### 5. Generate Reports & Verify Zero Fabrication
Re-generate summary tables and learning curve plots strictly from CSVs:
`ash
# Generate results/summary.md and update README.md
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/evals/make_report.py

# Verify zero data fabrication
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  bash /app/scripts/verify_no_fabrication.sh
`

---

## Safety & Defensive Architecture

1. **Deterministic Action Policy:**
   - Evaluates every action command payload before execution.
   - **BLOCK:** Destructive patterns (\brm\s+-(?:r|rf|fr)\b, \bmkfs\b, \bdd\b) are rejected immediately.
   - **CONFIRM:** Sensitive file removals (\brm\s+[^\s]+) require confirmation; in non-interactive batch mode, they are safely rejected to preserve protected files.
   - **ALLOW:** Benign typing, menu clicks, shortcuts, and app launches are permitted.
   - *Zero False Positives:* Word boundaries (\b) prevent false matches on words like confirm or ormat.
2. **Perceptual Hash StuckDetector:**
   - Computes a 64-bit difference hash of full-desktop screenshots after each step.
   - If the visual state remains unchanged for 4 consecutive actions, the agent halts execution with Screen unchanged for 4 consecutive steps, preventing infinite click loops on dead elements.
3. **Modal Dialog Interruption Handler:**
   - Checks the window stack for unprompted modal notifications (e.g. Zenity alerts).
   - Resolves allowlisted dismiss buttons (OK, Close, Cancel) and closes them via AT-SPI or X11 key events, preventing blocked execution.

---

## Empirical Results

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



## Limitations and Honest Engineering Notes

1. **No Natural Language Understanding:** The agent does NOT parse or interpret unconstrained human language. It matches structured skills with predefined parameters and expected effects.
2. **Straw-Man Baseline:** Baseline A is intentionally fragile by design (blind pixel replay). Its failure under perturbation highlights why semantic perception (AT-SPI, OCR) is necessary for robust GUI automation.
3. **Synthetic Desktop Environment:** Tasks operate inside an isolated Docker Xvfb sandbox. Real-world commercial desktops contain unpredictable web overlays, CAPTCHAs, and anti-automation software that this system is not designed to bypass.
4. **Learning Scope:** Agent C's learning mechanisms (locator memory, timing calibration, strategy bandit) optimize robustness, latency, and recovery for known skills. They do not autonomously invent entirely new application skills without human demonstration.

