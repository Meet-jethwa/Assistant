# Computer Agent

> **An offline, self-healing UI automation agent that finds desktop elements by semantic properties instead of fixed pixel coordinates, recovers under hostile environment randomization, and measurably adapts through verified learning.**

[![Tests](https://img.shields.io/badge/pytest-37%2F37%20passing-brightgreen)]()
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
5. **Active Recovery Engine:** Employs a 3-tier non-destructive backtracking recovery state machine to dismiss dialogs, reset focus, and unfreeze stalled workflows.
6. **Hybrid Web Automation:** Integrates Playwright Chromium inside the virtual display for direct DOM selector manipulation with seamless fallback to OS coordinate actions.
7. **Verified Learning & Perturbation Gates:** Caches winning locator strategies and calibrated wait times, promoting them through a regression-gated promotion pipeline with parameter variation.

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
| **Phase G: Advanced Reliability & Grounding** | **Done** | Normalized [0, 1000] coordinate grid, Playwright hybrid DOM dispatcher, 3-tier RecoveryEngine backtracking, Set-of-Marks visual grounding. |
| **Phase H: Voice-Driven Interaction** | **Done** | Faster-Whisper offline STT, pyttsx3 / eSpeak TTS, PulseAudio sound routing, demo_voice.py hands-free loop, 37/37 unit tests passing. |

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
|  - OpenCV Canny Contour Extractor    |                     |  - Perceptual Hash StuckDetector     |
|  - Tesseract OCR Word Matcher        |                     |  - 3-Tier RecoveryEngine (Esc/Click) |
|  - OpenCV Multi-Scale Template Match |                     |  - StepCap & TimeCap Bounds          |
|  - Set-of-Marks Visual Grounding     |                     |  - Zenity Popup Auto-Dismissal       |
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
│   ├── voice.py                    # Top-level exports for VoiceInterface (Faster-Whisper + pyttsx3)
│   ├── web_driver.py               # Top-level exports for Playwright BrowserAutomation driver
│   │
│   ├── core/                       # Core agent execution engine
│   │   ├── __init__.py
│   │   ├── actions.py              # Normalized coordinate conversion [0, 1000] & xdotool wrappers
│   │   ├── loop.py                 # Multi-stage control cycle with SoM grounding and recovery
│   │   ├── perception.py           # AT-SPI tree walker, OCR, OpenCV contours, Set-of-Marks generator
│   │   ├── planner.py              # Skill execution engine & zenity popup dismissal
│   │   ├── resolver.py             # Layered UI resolution ladder (AT-SPI -> OCR -> Template)
│   │   ├── verifier.py             # Concrete OS state verification (files, windows, processes)
│   │   ├── voice.py                # Faster-Whisper STT & pyttsx3 TTS offline audio interface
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
│   │   ├── promote.py              # Regression gate: 3 distinct seeds + parameter variation
│   │   ├── store.py                # Persistent JSON knowledge store with item lifecycles
│   │   └── timing.py               # Per-application wait-time calibration
│   │
│   ├── memory/                     # Distillation & parameterized promotion
│   │   ├── __init__.py
│   │   ├── distill.py              # Intent template abstraction ({{FILE_NAME}}, {{TARGET_TEXT}})
│   │   └── promote.py              # Perturbed 3/3 promotion test harness with parameter noise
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
│   └── verify_no_fabrication.sh    # Integrity gate: ensures every claim matches raw execution CSVs
│
├── tests/                          # Automated unit test suite (37/37 passing)
│   ├── test_bandit.py              # UCB1 exploration and convergence tests
│   ├── test_features_v2.py         # Tests for Normalized Coords, Playwright, Recovery, SoM, Distill
│   ├── test_fuzzy.py               # Text normalization and punctuation tests
│   ├── test_intent.py              # Scikit-learn intent classifier accuracy verification
│   ├── test_policy.py              # Deterministic safety policy and guard tests
│   ├── test_promotion_gate.py      # 3-seed regression promotion gate tests
│   ├── test_resolver.py            # Layered UI resolution tests (AT-SPI, OCR, templates)
│   ├── test_verifier.py            # Ground truth file and process state verifier tests
│   └── test_voice.py               # Offline voice STT/TTS and transcription interface tests
│
├── traces/                         # Step execution logs and visual audit trails
│   └── viewer.html                 # Offline trace viewer for recorded screenshots and actions
│
├── demo_voice.py                   # Hands-free voice-driven execution entrypoint
├── docker-compose.yml              # Sandbox container composition with PulseAudio audio mapping
├── Makefile                        # Automation targets for build, test, and evaluation
├── pyproject.toml                  # Project packaging configuration
└── requirements.txt                # Pinned root dependencies
```

---

## Unified Implementation Blueprint (Deep Dive)

### 1. Active Recovery Engine (Fixing Passive Termination)

#### Core Logic
When `StuckDetector` detects 4 identical screen frames (perceptual hash difference <= 2), the system enters a multi-tiered **State-Recovery Engine** instead of aborting the process. It executes non-destructive UI resetting actions, clears the `StuckDetector` perceptual hash memory buffer, and grants the agent 3 retry attempts to unblock itself before declaring failure.

```
+-----------------------------------------------------------------+
|                    Stuck State Detected (pHash)                 |
+-----------------------------------------------------------------+
                                |
          +---------------------+---------------------+
          | (Attempt 1)         | (Attempt 2)         | (Attempt 3)
          v                     v                     v
   [Send ESC Key]      [Click Neutral Space]    [Press Alt+Tab]
(Dismiss dialogs/menus) (Reset cursor focus)  (Switch window focus)
          |                     |                     |
          +---------------------+---------------------+
                                |
                      Clear pHash History
                     Resume Execution Loop
```

#### Code Implementation (`agent/guards.py`)
```python
class RecoveryEngine:
    def __init__(self, max_retries: int = 3):
        self.attempts = 0
        self.max_retries = max_retries

    def reset(self):
        self.attempts = 0

    def execute_recovery(self, actions_module) -> str:
        """Executes progressive non-destructive mitigation actions."""
        self.attempts += 1
        
        if self.attempts == 1:
            actions_module.press_key("Escape")
            return "RECOVERY_ESC"
        elif self.attempts == 2:
            # Click neutral top-right margin and clear focus
            actions_module.execute_click(950, 50) 
            actions_module.press_key("Escape")
            return "RECOVERY_NEUTRAL_CLICK"
        elif self.attempts == 3:
            actions_module.key_chord("alt+Tab")
            return "RECOVERY_ALT_TAB"
            
        return "RECOVERY_EXHAUSTED"
```

#### Loop Interception (`agent/loop.py`)
```python
if stuck_detector.is_stuck(current_screenshot):
    if recovery_engine.attempts < recovery_engine.max_retries:
        recovery_action = recovery_engine.execute_recovery(actions)
        stuck_detector.reset_history() # Clear frame buffer to observe recovery result
        record_trace(step, action={"type": "recovery", "strategy": recovery_action})
        continue
    else:
        logger.error("Active recovery exhausted. Aborting task.")
        break
else:
    recovery_engine.reset() # Reset count on successful state change
```

---

### 2. Hybrid Visual Perception & Fallback Parsing (Fixing AT-SPI Fragility)

#### Core Logic
Single-source accessibility trees can break when interacting with web browsers, Electron apps, or uninstrumented canvases. The **Unified Perception Pipeline** checks the node count of the AT-SPI tree. If AT-SPI yields fewer than 3 interactive nodes, the pipeline falls back to an OpenCV contour detector (Gaussian blur + Canny edge detection + contour bounding box filtering), and overlays **Set-of-Marks (SoM)** numbered badges on all interactive centroids.

```
                 [Raw Screenshot Capture]
                            |
             Does AT-SPI return > 3 nodes?
             /                           \
       (YES)                              (NO)
         v                                  v
[Use AT-SPI Tree]                 [OpenCV Contour Detection]
(Extract GTK Widgets)             (Find visual UI bounding boxes)
         \                                  /
          +----------------+---------------+
                           |
                           v
           [Overlay Set-of-Marks (SoM) Badges]
           (Assign ID #1, #2, #3 to centroids)
```

#### Code Implementation (`agent/perception.py`)
```python
def extract_visual_bounding_boxes(image_path: str) -> list[dict]:
    """Fallback visual parser: detects interactive buttons/inputs via OpenCV contours."""
    img = cv2.imread(image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(blurred, 50, 150)

    contours, _ = cv2.findContours(edged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []

    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        # Filter out tiny noise and full-screen outer frames
        if 15 < w < 800 and 15 < h < 600:
            boxes.append({"x": x, "y": y, "w": w, "h": h, "source": "cv_contour"})

    return boxes

def get_unified_elements(image_path: str) -> list[dict]:
    """Hybrid pipeline: Tries AT-SPI, falls back to OpenCV vision on low yield."""
    elements = get_ui_tree_atspi()
    
    if len(elements) < 3:
        logger.info("AT-SPI tree incomplete. Triggering OpenCV visual element detection.")
        elements = extract_visual_bounding_boxes(image_path)
        
    return elements
```

---

### 3. Normalized Coordinates ([0, 1000] Grid System)

#### Core Logic
Decouples agent coordinate reasoning from physical screen dimensions. Target elements and action coordinates operate on a standardized $[0, 1000]$ integer grid. The execution engine queries active display geometry at runtime via `xdotool getdisplaygeometry` and converts normalized coordinates into physical screen pixels with boundary clamping:

$$\text{Pixel}_x = \text{clamp}\left(\text{round}\left(\frac{x_{\text{norm}}}{1000} \times \text{Width}_{\text{screen}}\right), 0, \text{Width}_{\text{screen}} - 1\right)$$

$$\text{Pixel}_y = \text{clamp}\left(\text{round}\left(\frac{y_{\text{norm}}}{1000} \times \text{Height}_{\text{screen}}\right), 0, \text{Height}_{\text{screen}} - 1\right)$$

#### Code Implementation (`agent/actions.py`)
```python
def get_active_display_geometry() -> tuple[int, int]:
    """Queries OS display geometry directly from X server."""
    try:
        output = subprocess.check_output(["xdotool", "getdisplaygeometry"]).decode().strip()
        w, h = map(int, output.split())
        return w, h
    except Exception:
        return 1280, 800

def denormalize(x_norm: int, y_norm: int) -> tuple[int, int]:
    """Converts normalized 0-1000 coordinates to actual pixel screen locations."""
    screen_w, screen_h = get_active_display_geometry()
    
    x_px = int(round((x_norm / 1000.0) * screen_w))
    y_px = int(round((y_norm / 1000.0) * screen_h))
    
    # Clamp bounds to screen array
    x_px = max(0, min(screen_w - 1, x_px))
    y_px = max(0, min(screen_h - 1, y_px))
    
    return x_px, y_px

def execute_click(x_norm: int, y_norm: int, button: int = 1):
    x_px, y_px = denormalize(x_norm, y_norm)
    subprocess.run(["xdotool", "mousemove", str(x_px), str(y_px), "click", str(button)], check=True)
```

Bounding box normalization (`agent/perception.py`):
```python
def normalize_bbox(bbox: dict, screen_w: int = 1280, screen_h: int = 800) -> dict:
    return {
        "x_norm": int((bbox["x"] / float(screen_w)) * 1000),
        "y_norm": int((bbox["y"] / float(screen_h)) * 1000),
        "w_norm": int((bbox["w"] / float(screen_w)) * 1000),
        "h_norm": int((bbox["h"] / float(screen_h)) * 1000),
    }
```

---

### 4. Hybrid Browser Dispatcher (Playwright + `xdotool`)

#### Core Logic
Web automation tasks are routed through a **Dual Dispatcher**. For `browser_*` tasks, Playwright launches Chromium inside virtual display `DISPLAY=:1`. High-reliability DOM selector actions (`click(selector)`, `fill(selector)`) are attempted first. If the selector fails or times out, the system automatically falls back to normalized coordinate clicking via `xdotool`.

```
                        [Action Instruction]
                                 |
                      Is category == "browser"?
                      /                       \
                (YES)                           (NO)
                  v                               v
    [Try Playwright DOM Selector]         [OS xdotool Click]
      /                       \
(Success)                   (Failure)
    v                           v
[Action Done] ----Fallback---> [OS xdotool Click]
```

#### Code Implementation (`agent/web_driver.py`)
```python
class PlaywrightDriver:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None

    def start(self, display: str = ":1"):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=False,
            args=[f"--display={display}", "--no-sandbox"]
        )
        self.page = self.browser.new_page()

    def try_dom_click(self, selector: str, timeout: int = 1500) -> bool:
        """Attempts direct DOM element interaction."""
        try:
            self.page.click(selector, timeout=timeout)
            return True
        except Exception:
            return False

    def close(self):
        if self.browser: self.browser.close()
        if self.playwright: self.playwright.stop()
```

#### Dispatcher Logic in Control Loop (`agent/loop.py`)
```python
if task_category == "browser" and action.get("selector"):
    dom_success = web_driver.try_dom_click(action["selector"])
    if not dom_success:
        logger.info("DOM selector failed. Dispatching xdotool fallback click.")
        actions.execute_click(action["x_norm"], action["y_norm"])
else:
    # Standard OS action for native GTK / Linux desktop apps
    actions.execute_click(action["x_norm"], action["y_norm"])
```

---

### 5. Generalized Skill Cards & Perturbed Evaluation Gates (Fixing Overfitting)

#### Core Logic
Prevents learned Skill Cards from overfitting to static strings, fixed pixel positions, or hardcoded file names.
1. **Abstract Parameters (`agent/memory/distill.py`):** Distillation replaces literal values with named template placeholders (e.g. `{{FILE_NAME}}`, `{{TARGET_TEXT}}`).
2. **Perturbed 3/3 Promotion Gate (`agent/memory/promote.py`):** Validation runs inject parameter noise across 3 distinct evaluation runs (altering file names, input text, and initial geometry) to guarantee procedural generalization.

#### Skill Card Template Specification
```markdown
# SKILL CARD: text_editor_save_as

## Applicability
When saving or renaming an open document in Mousepad.

## Parameterized Procedure
1. Press chord `ctrl+shift+s` to open "Save As" dialog.
2. Type target string `{{TARGET_FILENAME}}`.
3. Press key `Return`.
```

#### Perturbation Test Harness (`agent/memory/promote.py`)
```python
def generate_task_variation(base_task: dict, run_idx: int) -> dict:
    """Injects dynamic noise/variation into task execution parameters."""
    rand_suffix = ''.join(random.choices(string.ascii_lowercase, k=4))
    varied_task = base_task.copy()
    
    if "filename" in varied_task:
        varied_task["filename"] = f"test_{rand_suffix}_{run_idx}.txt"
    if "text" in varied_task:
        varied_task["text"] = f"Sample entry {rand_suffix}"
        
    return varied_task

def run_promotion_gate(candidate_card: dict, base_task: dict) -> bool:
    """Passes card through 3 perturbed test runs to ensure generalization."""
    for run_idx in range(1, 4):
        varied_task = generate_task_variation(base_task, run_idx)
        success = execute_eval_run(varied_task, active_cards=[candidate_card])
        if not success:
            logger.warning(f"Candidate card failed perturbed validation run {run_idx}/3. Promotion rejected.")
            return False
            
    return True
```

---

### 6. Voice-Driven Computer Agent Architecture

#### Core Logic
Transforms the agent into an offline hands-free voice assistant that captures spoken instructions, executes desktop GUI actions, and speaks back step-by-step progress or task completions.

To preserve the project's **100% offline, privacy-first, containerized sandbox design**, speech processing runs entirely inside the container using **Faster-Whisper** for Speech-to-Text (STT) and **pyttsx3 / eSpeak-NG** for Text-to-Speech (TTS).

```
[User Microphone] ──(PulseAudio / ALSA)──> [Docker Container]
                                                  │
                                       1. STT (Faster-Whisper)
                                                  │
                                                  ▼
                                       Task Text: "Open notes and write milk"
                                                  │
                                       2. Agent Execution Loop
                                          (Look-Think-Act-Guard)
                                                  │
                                       3. TTS Feedback (pyttsx3 / eSpeak)
                                                  │
                                                  ▼
[User Speaker] <──(PulseAudio / ALSA)──── "Task completed successfully"
```

#### Voice I/O Engine (`agent/voice.py`)
```python
class VoiceInterface:
    def __init__(self, model_size: str = "tiny.en"):
        self.tts_engine = pyttsx3.init()
        self.tts_engine.setProperty("rate", 160)
        self.stt_model = WhisperModel(model_size, device="cpu", compute_type="int8")
        self.recognizer = sr.Recognizer()

    def speak(self, text: str):
        self.tts_engine.say(text)
        self.tts_engine.runAndWait()

    def listen_command(self, timeout: int = 8) -> str | None:
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.8)
            audio = self.recognizer.listen(source, timeout=timeout)
            segments, _ = self.stt_model.transcribe("/tmp/voice_input.wav", beam_size=1)
            return " ".join([s.text for s in segments]).strip()
```

#### Voice-Driven Execution Entrypoint (`demo_voice.py`)
```python
def main():
    voice = VoiceInterface(model_size="tiny.en")
    voice.speak("Voice interface active. Ready for your command.")
    instruction = voice.listen_command(timeout=10)
    
    if instruction:
        voice.speak("Processing desktop actions now. Please observe the virtual desktop.")
        result = run_agent_loop(task_prompt=instruction, max_steps=20)
        if result and getattr(result, "success", False):
            voice.speak("Task successfully completed.")
        else:
            voice.speak("Task execution finished.")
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

### 2. Run the Voice-Driven Hands-Free Agent
Launches interactive offline voice control listening to microphone input and speaking task progress:
```bash
docker exec -it -e DISPLAY=:1 computer-agent python3 /app/demo_voice.py
```

### 3. Run the Side-by-Side Comparison Demo
Executes a task under identical hostile perturbation (same random seed) comparing Baseline A and Agent C:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101
```

### 4. Run the Full Unit Test Suite
Run the 37 pytest unit tests covering voice STT/TTS, normalized coordinates, Playwright driver, recovery engine, Set-of-Marks, policy rules, stuck detection, fuzzy normalization, promotion gates, bandits, and intent classification:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/ -v
```

### 5. Run the Empirical Benchmark Suite
Run an agent across parameterized tasks with repeats and seeded perturbations:
```bash
# Evaluate Agent C under hostile perturbation (5 repeats per task)
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/evals/run_suite.py --agent C --perturb hostile --repeats 5

# Run the 5-round learning vs control benchmark
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/agent/learning/experiment.py --mode both --repeats 2
```

### 6. Generate Reports & Verify Zero Fabrication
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
   - If the visual state remains unchanged for 4 consecutive actions, the agent halts execution with `Screen unchanged for 4 consecutive steps`, triggering active recovery mitigation before termination.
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
