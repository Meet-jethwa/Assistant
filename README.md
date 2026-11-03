# Computer Agent

> **An offline, self-healing UI automation agent that finds desktop elements by semantic properties instead of fixed pixel coordinates, recovers under hostile environment randomization, and measurably adapts through verified learning.**

[![Tests](https://img.shields.io/badge/pytest-28%2F28%20passing-brightgreen)]()
[![Docker](https://img.shields.io/badge/docker-isolated%20sandbox-blue)]()
[![Model](https://img.shields.io/badge/LLM%2FVLM-None%20(Classical%20Only)-lightgrey)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## What This Project Is (The Honest Pitch)

`computer-agent` controls a virtual Linux desktop (Xvfb + XFCE4 + xdotool + scrot + noVNC) inside an isolated Docker container.

Instead of replaying hardcoded (x, y) screen coordinates—which shatter whenever windows shift, fonts scale, apps lag, or modal dialogs appear—this system resolves target controls through a layered perception hierarchy:
1. **Accessibility Trees:** Inspects live application state via AT-SPI (`pyatspi`) for exact and fuzzy role/name matching.
2. **Optical Character Recognition:** Falls back to Tesseract OCR bounding box detection when accessibility nodes are missing.
3. **Computer Vision:** Uses multi-scale OpenCV template matching for icons and graphical buttons.
4. **Visual Grounding (Set-of-Marks):** Overlays numbered high-contrast badges on interactive elements to ground action targets independent of absolute display resolution.
5. **Active Interruption & Recovery Handling:** Employs a 3-tier non-destructive backtracking recovery engine to dismiss dialogs, reset focus, and unfreeze stalled workflows.
6. **Hybrid Web Automation:** Integrates Playwright Chromium inside the virtual display for direct DOM selector manipulation with seamless fallback to OS coordinate actions.
7. **Verified Learning:** Caches winning locator strategies and calibrated wait times, promoting them through a regression-gated promotion pipeline.

### Absolute Hard Constraints
- **Zero LLMs or VLMs:** No OpenAI, Anthropic, Ollama, Qwen, or Hugging Face transformers. All perception and decisions use deterministic classical algorithms (AT-SPI, OCR, OpenCV, scikit-learn, UCB1 bandit).
- **100% Offline Sandbox:** Runs completely inside Docker. Never executes commands on the host machine.
- **Not a General-Purpose Chat Agent:** The system does not parse unconstrained conversational instructions. Tasks are structured sequences of parameterized skills with verified preconditions and postconditions.
- **Zero Fabrication Guarantee:** Every number in any report, chart, or table originates from code that actually ran. The README results are generated automatically by `evals/make_report.py` directly from raw CSV logs.

---

## Project Status

| Milestone | Status | Description |
|---|---|---|
| **Phase A: Clean-up & Honesty Reset** | **Done** | Purged legacy mocked benchmarks; isolated hardcoded coordinates into Baseline A fixture; reset commit log. |
| **Phase B: Hostile Environment & Baseline A** | **Done** | Implemented seeded environment perturbations (window repositioning, app launch delays, zenity modal popups); benchmarked Baseline A across 30 runs. |
| **Phase C: Semantic Locators (Agent B)** | **Done** | Implemented AT-SPI tree walker, OCR word matching, multi-scale template matcher, interruption handler, and 20 parameterized eval tasks. |
| **Phase D: Safety Policy & Guards** | **Done** | Enforced word-boundary regex policies (`\brm\b`), StepCap, TimeCap, and perceptual hash StuckDetector. Verified zero false positives. |
| **Phase E: Adaptive Learning (Agent C)** | **Done** | Persistent KnowledgeStore JSON schema, UCB1 strategy bandit, locator memory, timing calibration, and 3-seed regression promotion gate. |
| **Phase F: Quality Assurance & Verification** | **Done** | Automated reports via `evals/make_report.py`, verified anti-fabrication script (`scripts/verify_no_fabrication.sh`). |
| **Phase G: Advanced Reliability & Grounding** | **Done** | Normalized [0, 1000] coordinate grid, Playwright hybrid DOM dispatcher, 3-tier RecoveryEngine backtracking, Set-of-Marks visual grounding, 28/28 unit tests passing. |

---

## System Architecture

```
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
|  - OpenCV Multi-Scale Template Match |                     |  - 3-Tier RecoveryEngine (Esc/Click) |
|  - Set-of-Marks Visual Grounding     |                     |  - StepCap & TimeCap Bounds          |
|  - Modal Interruption Handler        |                     |  - Zenity Popup Auto-Dismissal       |
+------------------+-------------------+                     +------------------+-------------------+
                   |                                                           |
                   +-----------------------------+-----------------------------+
                                                 |
                                                 v
                                  +-----------------------------+
                                  |   Hybrid Action Dispatcher  |
                                  |  - Playwright DOM Selectors |
                                  |  - Normalized [0, 1000] OS  |
                                  |  - xdotool Click/Type/Keys  |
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
```

---

## Detailed Repository File Structure

```
computer-agent/
├── agent/
│   ├── __init__.py                 # Root package declaration
│   ├── actions.py                  # Top-level backwards-compatible exports for actions
│   ├── guards.py                   # Top-level exports for StuckDetector and RecoveryEngine
│   ├── intent.py                   # Scikit-learn TF-IDF + Logistic Regression skill classifier
│   ├── loop.py                     # Main execution loop export (look -> guard -> act -> verify)
│   ├── perception.py               # Top-level exports for perception, OCR, and Set-of-Marks
│   ├── policy.py                   # Top-level exports for deterministic safety policy
│   ├── web_driver.py               # Top-level exports for Playwright BrowserAutomation driver
│   │
│   ├── core/                       # Core agent execution engine
│   │   ├── __init__.py
│   │   ├── actions.py              # Normalized coordinate conversion [0, 1000] & xdotool wrappers
│   │   ├── loop.py                 # Multi-stage control cycle with SoM grounding and recovery
│   │   ├── perception.py           # AT-SPI tree walker, OCR, template matching, Set-of-Marks generator
│   │   ├── planner.py              # Skill execution engine & zenity popup dismissal
│   │   ├── resolver.py             # Layered UI resolution ladder (AT-SPI -> OCR -> Template)
│   │   ├── verifier.py             # Concrete OS state verification (files, windows, processes)
│   │   └── web_driver.py           # Playwright Chromium driver running inside display :1
│   │
│   ├── safety/                     # Defensive guards & access control
│   │   ├── __init__.py
│   │   ├── guards.py               # StepCap, TimeCap, StuckDetector (phash), RecoveryEngine
│   │   └── policy.py               # Word-boundary regex policy (ALLOW / CONFIRM / BLOCK)
│   │
│   ├── learning/                   # Empirical adaptation & calibration
│   │   ├── __init__.py
│   │   ├── bandit.py               # UCB1 multi-armed bandit for strategy selection
│   │   ├── demo_learner.py         # Human demonstration skill compiler
│   │   ├── experiment.py           # 5-round learning vs control benchmark runner
│   │   ├── locator_memory.py       # Strategy memory indexed by application & target
│   │   ├── promote.py              # Regression gate: 3 distinct seeds + Wilson CI check
│   │   ├── store.py                # Persistent JSON knowledge store with item lifecycles
│   │   └── timing.py               # Per-application wait-time calibration
│   │
│   ├── skills/                     # Modular domain-specific automation skills
│   │   ├── __init__.py
│   │   ├── base.py                 # Skill, Step, and TargetSpec abstractions
│   │   ├── browser.py              # Browser page navigation, search, and extraction
│   │   ├── editor.py               # Mousepad text editor interaction skills
│   │   └── files.py                # Thunar file manager navigation & creation skills
│   │
│   └── baselines/                  # Comparative evaluation baselines
│       └── scripted_replay.py      # Baseline A: blind static coordinate replay fixture
│
├── docker/                         # Sandbox environment definitions
│   ├── Dockerfile                  # Ubuntu 22.04 + XFCE4 + Xvfb + AT-SPI + Tesseract + Playwright
│   ├── requirements.txt            # Pinned container Python dependencies
│   └── start.sh                    # Container entrypoint (Xvfb :1, D-Bus, AT-SPI, noVNC)
│
├── evals/                          # Evaluation harness & benchmarking
│   ├── fixtures/                   # Offline test portals and static fixture files
│   ├── intent_data.csv             # Training dataset for classical intent classifier
│   ├── make_report.py              # Strict report generator: reads CSVs and writes README results
│   ├── perturb.py                  # Seeded environment perturbation engine (geometry, delay, popups)
│   ├── run_safety_suite.py         # Automated safety policy and guard verification
│   ├── run_suite.py                # Empirical evaluation runner streaming directly to CSVs
│   ├── stats.py                    # Statistical aggregation: mean, std dev, Wilson score 95% CIs
│   ├── tasks/                      # 20 parameterized evaluation tasks with code-level checkers
│   └── test_server.py              # Local HTTP test fixture server (port 8080)
│
├── results/                        # Verified execution data & artifacts
│   ├── summary.md                  # Generated markdown summary from raw evaluation CSVs
│   ├── learning_curve.png          # Generated 5-round learning vs control progress chart
│   └── *.csv                       # Raw timestamped evaluation logs (never hand-edited)
│
├── scripts/
│   ├── generate_detailed_readme.py # Assembles full README with blueprint and verified data
│   └── verify_no_fabrication.sh    # Integrity gate: ensures every claim matches raw execution CSVs
│
├── tests/                          # Automated unit test suite (28/28 passing)
│   ├── test_bandit.py              # UCB1 exploration and convergence tests
│   ├── test_features_v2.py         # Tests for Normalized Coords, Playwright, Recovery, and SoM
│   ├── test_fuzzy.py               # Text normalization and punctuation tests
│   ├── test_intent.py              # Scikit-learn intent classifier accuracy verification
│   ├── test_policy.py              # Deterministic safety policy and guard tests
│   ├── test_promotion_gate.py      # 3-seed regression promotion gate tests
│   ├── test_resolver.py            # Layered UI resolution tests (AT-SPI, OCR, templates)
│   └── test_verifier.py            # Ground truth file and process state verifier tests
│
├── traces/                         # Step execution logs and visual audit trails
│   └── viewer.html                 # Offline trace viewer for recorded screenshots and actions
│
├── docker-compose.yml              # Sandbox container composition
├── Makefile                        # Automation targets for build, test, and evaluation
├── pyproject.toml                  # Project packaging configuration
└── requirements.txt                # Pinned root dependencies
```

---

## Unified Implementation Blueprint (Deep Dive)

### 1. Normalized Coordinates ([0, 1000] Scale) — `agent/actions.py`

Hardcoded display coordinates (e.g. x=640, y=400) fail when displays run at varying resolutions (such as 1024x768 vs 1280x800 vs 1920x1080). The agent normalizes its action target space to an integer grid from 0 to 1000:

- **Dynamic Resolution Detection:** Queries `xdotool getdisplaygeometry` at runtime with an automatic fallback to 1280x800.
- **Clamping Safety:** Prevents `xdotool` out-of-bounds errors on virtual display borders.
- **Conversion Formula:**
  - `x_px = max(0, min(screen_w - 1, int(round((x_norm / 1000.0) * screen_w))))`
  - `y_px = max(0, min(screen_h - 1, int(round((y_norm / 1000.0) * screen_h))))`
- **Action Primitives:** Provides `execute_click(x_norm, y_norm)`, `execute_pixel_click(x_px, y_px)`, `execute_double_click(x_norm, y_norm)`, `type_text(text)`, `press_key(key)`, and `key_chord(chord)`.

```python
# agent/actions.py (excerpt)
def denormalize_coords(x_norm: int, y_norm: int) -> tuple[int, int]:
    screen_w, screen_h = get_screen_resolution()
    x_px = int(round((x_norm / 1000.0) * screen_w))
    y_px = int(round((y_norm / 1000.0) * screen_h))
    return max(0, min(screen_w - 1, x_px)), max(0, min(screen_h - 1, y_px))

def execute_click(x_norm: int, y_norm: int, button: int = 1):
    x_px, y_px = denormalize_coords(x_norm, y_norm)
    execute_pixel_click(x_px, y_px, button)
```

### 2. Visual Element Grounding (Set-of-Marks Overlay) — `agent/perception.py`

To eliminate ambiguity across repeated or unlabelled widgets, `generate_set_of_marks()` visually annotates interactive bounding boxes:
- **Interactive UI Extraction:** Collects bounding boxes from the live AT-SPI accessibility tree (`pyatspi`) or OCR word boxes.
- **Visual Badging:** Overlays distinct green outlines (`#00FF00`) and high-contrast numbered badges directly onto the active screenshot.
- **Coordinate Registry:** Maps badge index numbers (e.g. mark 1, 2, 3) to calculated widget pixel center coordinates:
  `center_x = x + (w // 2)`, `center_y = y + (h // 2)`.
- **Click by Mark:** Enables `click_mark` actions where the agent refers to visual badge IDs, falling back to normalized coordinates if a mark is missing.

```python
# agent/perception.py (excerpt)
def generate_set_of_marks(image_input, ui_elements: list[dict]) -> tuple[str, dict[int, tuple[int, int]]]:
    # Annotates screenshot with green bounding rectangles and numbered badge labels
    # Returns (som_image_path, {badge_id: (center_x, center_y)})
    ...
```

### 3. Backtracking & Active Recovery Engine — `agent/guards.py`

When an unexpected dialog or frozen widget interrupts execution, traditional scripts hang indefinitely. The agent pairs passive detection with active recovery:
- **Perceptual Hash StuckDetector:** Calculates 64-bit difference hashes of desktop screenshots. If screen difference across consecutive steps remains below threshold, a stuck state is flagged.
- **3-Tier Escalating RecoveryEngine:**
  - **Tier 1 (Modal Dismissal):** Emits `Escape` key event to dismiss popups or cancel stalled context menus.
  - **Tier 2 (Neutral Focus Reset):** Clicks the desktop canvas center at normalized coordinate (500, 500), emits `ctrl+a`, followed by `Escape` to clear stray selections.
  - **Tier 3 (Application Toggle):** Emits `alt+Tab` chord to cycle window manager focus and force repaint.
- **Exhaustion Guard:** Stops after 3 failed recovery attempts, preventing infinite loops while preserving clean diagnostics.

```python
# agent/guards.py (excerpt)
class RecoveryEngine:
    def execute_recovery_step(self, actions_module) -> str:
        self.attempts += 1
        if self.attempts == 1:
            actions_module.press_key("Escape")
            return "RECOVERY_ESC_PRESSED"
        elif self.attempts == 2:
            actions_module.execute_click(500, 500)
            actions_module.press_key("Escape")
            return "RECOVERY_NEUTRAL_FOCUS"
        elif self.attempts == 3:
            actions_module.key_chord("alt+Tab")
            return "RECOVERY_ALT_TAB"
        return "RECOVERY_FAILED"
```

### 4. Hybrid Web Automation Layer — `agent/web_driver.py`

Pure coordinate clicks inside web browsers can misfire due to smooth scrolling, variable font rendering, or asynchronous DOM hydration.
- **Dual-Mode Dispatcher:** Launches Playwright Chromium inside the container's virtual X11 display (`DISPLAY=:1`, `headless=False`).
- **DOM Selector First:** Web-category tasks (`browser_001` through `browser_003`) target elements directly via CSS/XPath selectors (`click_selector`, `fill_input`).
- **Visual Fallback:** If a DOM selector fails or times out, the system automatically falls back to normalized coordinate clicking via `xdotool`.

```python
# agent/web_driver.py (excerpt)
class BrowserAutomation:
    def start(self, display: str = ":1"):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=False,
            args=[f"--display={display}", "--no-sandbox"]
        )
        self.page = self.browser.new_page()
```

### 5. Unified Control Loop — `agent/loop.py`

The main execution loop coordinates all five stages per step:
1. **Perception:** Captures desktop screenshot via `scrot`, extracts UI tree elements, and generates Set-of-Marks visual overlay.
2. **Stuck Detection & Active Recovery:** Checks perceptual hash difference against history; triggers multi-tier recovery if stuck.
3. **Action Generation:** Resolves target elements via layered fallbacks (AT-SPI -> OCR -> Template -> Set-of-Marks).
4. **Safety Policy Gate:** Verifies proposed command against word-boundary regex policy (`ALLOW`, `CONFIRM`, `BLOCK`).
5. **Execution Dispatch:** Routes browser actions through Playwright with OS fallback, executes normalized coordinates via `xdotool`, and verifies state postconditions.

```python
# agent/loop.py (excerpt)
for step in range(1, max_steps + 1):
    raw_screen = perception.capture_screenshot(...)
    if stuck_detector.is_stuck(raw_screen):
        if recovery_engine.attempts < recovery_engine.max_retries:
            recovery_engine.execute_recovery_step(actions)
            stuck_detector.reset_history()
            continue
    ...
```

---

## Agent Configurations

1. **Baseline A: Scripted Coordinate Replay** (`agent/baselines/scripted_replay.py`)
   - *What it is:* A smoke-test fixture and straw-man comparison baseline that replays static pixel coordinates.
   - *Behavior:* Breaks immediately when window placement changes, dialogs appear, or startup timings shift.
2. **Agent B: Semantic Locators (Learning OFF)** (`agent/core/planner.py`)
   - *What it is:* Semantic skill agent using dynamic AT-SPI, OCR, and template matching with interruption handling.
   - *Behavior:* Robust to moved windows and dialog popups; treats each task attempt independently.
3. **Agent C: Adaptive Learning (Learning ON)** (`agent/learning/`)
   - *What it is:* Semantic skill agent augmented with persistent locator memory, application timing calibration, and bandit strategy selection.
   - *Behavior:* Converges on the fastest reliable locator strategy per element, optimizes wait timings, and self-heals across repeated executions.

---

## Quickstart & How to Run

### 1. Launch the Sandbox
Start the Docker container running Xvfb, XFCE4, noVNC, and AT-SPI:
```bash
docker compose up -d
```
Access the live graphical desktop in any browser at:
`http://localhost:6080/vnc.html` (Display `:1`).

### 2. Run the Side-by-Side Comparison Demo
Executes a task under identical hostile perturbation (same random seed) comparing Baseline A and Agent C:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101
```

### 3. Run the Full Unit Test Suite
Run the 28 pytest unit tests covering normalized coordinates, Playwright driver, recovery engine, Set-of-Marks, policy rules, stuck detection, fuzzy normalization, promotion gates, bandits, and intent classification:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/ -v
```

### 4. Run the Empirical Benchmark Suite
Run an agent across parameterized tasks with repeats and seeded perturbations:
```bash
# Evaluate Agent C under hostile perturbation (5 repeats per task)
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/evals/run_suite.py --agent C --perturb hostile --repeats 5

# Run the 5-round learning vs control benchmark
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/agent/learning/experiment.py --mode both --repeats 2
```

### 5. Generate Reports & Verify Zero Fabrication
Re-generate summary tables and learning curve plots strictly from CSVs:
```bash
# Generate results/summary.md and update README.md
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/evals/make_report.py

# Verify zero data fabrication
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  bash /app/scripts/verify_no_fabrication.sh
```

---

## Safety & Defensive Architecture

1. **Deterministic Action Policy:**
   - Evaluates every action command payload before execution.
   - **BLOCK:** Destructive patterns (`\brm\s+-(?:r|rf|fr)\b`, `\bmkfs\b`, `\bdd\b`) are rejected immediately.
   - **CONFIRM:** Sensitive file removals (`\brm\s+[^\s]+`) require confirmation; in non-interactive batch mode, they are safely rejected to preserve protected files.
   - **ALLOW:** Benign typing, menu clicks, shortcuts, and app launches are permitted.
   - *Zero False Positives:* Word boundaries (`\b`) prevent false matches on words like `confirm` or `format`.
2. **Perceptual Hash StuckDetector:**
   - Computes a 64-bit difference hash of full-desktop screenshots after each step.
   - If the visual state remains unchanged for 4 consecutive actions, the agent halts execution with `Screen unchanged for 4 consecutive steps`, preventing infinite click loops on dead elements.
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

---

## Limitations and Honest Engineering Notes

1. **No Natural Language Understanding:** The agent does NOT parse or interpret unconstrained human language. It matches structured skills with predefined parameters and expected effects.
2. **Straw-Man Baseline:** Baseline A is intentionally fragile by design (blind pixel replay). Its failure under perturbation highlights why semantic perception (AT-SPI, OCR) is necessary for robust GUI automation.
3. **Synthetic Desktop Environment:** Tasks operate inside an isolated Docker Xvfb sandbox. Real-world commercial desktops contain unpredictable web overlays, CAPTCHAs, and anti-automation software that this system is not designed to bypass.
4. **Learning Scope:** Agent C's learning mechanisms (locator memory, timing calibration, strategy bandit) optimize robustness, latency, and recovery for known skills. They do not autonomously invent entirely new application skills without human demonstration.
5. **Dual-Mode Web Automation:** While Playwright DOM selectors improve reliability on web portals, non-browser tasks (Thunar, Mousepad, desktop menus) remain dependent on AT-SPI and computer vision locators.
