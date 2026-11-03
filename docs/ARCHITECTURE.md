# Computer Agent: Architectural Specification

> **Engineering blueprint, subsystem implementations, and technical analysis for the offline-oriented desktop automation prototype.**

---

## System Overview & Framing

`computer-agent` is an offline-oriented Linux desktop automation system experimenting with semantic perception, bounded recovery, and adaptive locator learning. It runs inside a containerized sandbox (`Xvfb`, `XFCE4`, `pyatspi`, `xdotool`, and `noVNC`).

Throughout this document and codebase, architectural claims strictly distinguish between three categories:
1. **What the implementation does:** Concrete code paths, algorithmic mechanisms, and data structures.
2. **What the benchmarks have demonstrated:** Quantified empirical findings from reproducible test suites under specific synthetic conditions.
3. **What is intended but not yet demonstrated:** Planned architectural capabilities, design goals, or open engineering investigations.

The system does **not** employ Large Language Models (LLMs) or Vision-Language Models (VLMs) for desktop reasoning or visual grounding. Instead, it pairs deterministic accessibility tree inspection and classical computer vision with procedural skill routines, bounded state recovery, and local neural speech recognition.

```
                                  +-----------------------+
                                  |     User Request      |
                                  | (CLI, Script, Voice)  |
                                  +-----------------------+
                                              │
                                              ▼
+-------------------------------------------------------------------------------------------+
| Perception Subsystem (`agent/core/perception.py`)                                         |
| 1. AT-SPI Tree Walk (pyatspi native accessibility DOM)                                    |
| 2. OCR Text Extraction (Tesseract bounding boxes)                                         |
| 3. Multi-Scale Template Match (OpenCV cv2.matchTemplate)                                  |
| 4. Fallback Contour Detection (OpenCV Canny edges + external contours)                    |
| 5. Numbered Region Indexing (Set-of-Marks visual coordinate badges)                       |
+-------------------------------------------------------------------------------------------+
                                              │
                                              ▼
+-------------------------------------------------------------------------------------------+
| Safety Policy & Execution Guards (`agent/safety/policy.py`, `agent/safety/guards.py`)     |
| - Action Policy: ALLOW / CONFIRM / BLOCK (Word-boundary regex filter layer)               |
| - Execution Guards: StepCap (<=25), TimeCap (<=120s), StuckDetector (256-bit dHash)       |
| - Bounded Recovery: 3-Tier RecoveryEngine (Esc -> Neutral Click -> Alt+Tab)               |
+-------------------------------------------------------------------------------------------+
                                              │
                                              ▼
+-------------------------------------------------------------------------------------------+
| Hybrid Action Dispatcher (`agent/core/actions.py`, `agent/core/web_driver.py`)            |
| - Playwright DOM Dispatch (Web tasks: high-fidelity selector click/fill)                  |
| - Normalized [0, 1000] Scaling (Scaled to live display geometry via xdotool)              |
| - OS Input Synthesis (xdotool mousemove, click, type, key, key_chord)                     |
+-------------------------------------------------------------------------------------------+
                                              │
                                              ▼
+-------------------------------------------------------------------------------------------+
| Adaptive Memory & Promotion Gate (`agent/learning/`, `agent/memory/`)                     |
| - Strategy Selection: UCB1 Multi-Armed Bandit                                             |
| - Locator Memory: Success-rate weighted caching per widget                               |
| - Skill Distillation: Parameterized template abstraction ({{PARAM}})                     |
| - Smoke-Test Promotion Gate: 3-seed perturbed smoke-test validation                       |
+-------------------------------------------------------------------------------------------+
```

---

## 1. Normalized Coordinate Grid ($[0, 1000]$ System)

### Location
`agent/core/actions.py` (re-exported via `agent/actions.py`)

### Problem
Hardcoded absolute pixel coordinates (e.g., `(640, 400)`) break across different virtual display setups (such as $1024 \times 768$, $1280 \times 800$, or $1920 \times 1080$), monitor scalings, or container configurations.

### Mathematical Definition
The system adopts an integer coordinate grid normalized to $[0, 1000] \times [0, 1000]$. An action specifies target points $(x_{\text{norm}}, y_{\text{norm}}) \in [0, 1000]^2$.

At execution time, the OS execution engine queries active display dimensions $(W, H)$ and transforms normalized values into concrete device pixels $(x_{\text{px}}, y_{\text{px}})$:

$$x_{\text{px}} = \text{clamp}\left(\left\lfloor\frac{x_{\text{norm}}}{1000} \cdot W + 0.5\right\rfloor, 0, W - 1\right)$$

$$y_{\text{px}} = \text{clamp}\left(\left\lfloor\frac{y_{\text{norm}}}{1000} \cdot H + 0.5\right\rfloor, 0, H - 1\right)$$

Conversely, perceived bounding boxes or pixel positions are normalized via:

$$x_{\text{norm}} = \text{clamp}\left(\left\lfloor\frac{x_{\text{px}}}{W} \cdot 1000 + 0.5\right\rfloor, 0, 1000\right)$$

$$y_{\text{norm}} = \text{clamp}\left(\left\lfloor\frac{y_{\text{px}}}{H} \cdot 1000 + 0.5\right\rfloor, 0, 1000\right)$$

### Implementation Details
```python
def get_screen_resolution() -> tuple[int, int]:
    """Queries xdotool for active display dimensions.
    
    Raises RuntimeError if xdotool cannot determine geometry, ensuring callers
    do not silently compute corrupted coordinates.
    """
    env = os.environ.copy()
    env["DISPLAY"] = DEFAULT_DISPLAY
    try:
        output = subprocess.check_output(
            ["xdotool", "getdisplaygeometry"],
            env=env,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).decode().strip()
        width, height = map(int, output.split())
        return width, height
    except Exception as e:
        raise RuntimeError(
            f"Cannot determine display geometry from xdotool: {e}. "
            "Ensure DISPLAY is set correctly and xdotool is installed."
        ) from e
```

### Honest Technical Analysis
- **What it does:** Removes the requirement for hardcoded pixel coordinates in skill definitions and action outputs.
- **What it does not do:** It does **not** recognize or locate elements semantically. Scaling a normalized coordinate $(500, 500)$ guarantees landing at the screen center, but provides no assurance that a button, textbox, or menu resides at that location if window layout or geometry changes.

---

## 2. Hybrid Visual Perception & Numbered Region Indexing

### Location
`agent/core/perception.py` (re-exported via `agent/perception.py`)

### Perception Modalities
The perception subsystem combines three complementary modalities in a tiered hierarchy:

1. **AT-SPI Tree Traversal (`get_ui_tree`):**
   - Queries the Linux D-Bus accessibility bus (`pyatspi.Registry.getDesktop(0)`).
   - Extracts structured application nodes with roles (`push button`, `text`, `menu item`), labels, states (`VISIBLE`, `SHOWING`), and bounding boxes $[x, y, w, h]$.
   - Fallback to `wmctrl -lG` window geometries if AT-SPI returns no elements.

2. **Optical Character Recognition (`ocr_find`):**
   - Utilizes Tesseract OCR (`pytesseract.image_to_data`) on raw screenshot PNG bytes.
   - Filters recognized word tokens by confidence ($> 0$) and returns bounding boxes $[x, y, w, h]$ with normalized scores.

3. **Multi-Scale Template Matching (`template_find`):**
   - Evaluates multi-scale normalized cross-correlation (`cv2.matchTemplate` with `TM_CCOEFF_NORMED`) across scale factors $[0.9, 1.0, 1.1]$.

4. **Visual Contour Candidate Extraction (`extract_visual_bounding_boxes`):**
   - Used when accessibility yields $< 3$ interactive elements (e.g., non-accessible Chromium or Electron frames).
   - Processes grayscale screenshots through Gaussian blur and Canny edge detection (`cv2.Canny(50, 150)`).
   - Extracts external contours (`cv2.findContours`) and filters bounding rectangles matching typical button/field dimensions ($15 < w < 800$ and $15 < h < 600$).

5. **Numbered Visual Region Indexing (`generate_set_of_marks`):**
   - Annotates candidate element centroids with high-contrast numbered badges.
   - Calculates centroids:
     $$\text{center}_x = x + \left\lfloor\frac{w}{2}\right\rfloor, \quad \text{center}_y = y + \left\lfloor\frac{h}{2}\right\rfloor$$
   - Emits an annotated PNG and a dictionary `{mark_id: (center_x, center_y)}` providing a deterministic numeric index over detected candidate boxes.

### Honest Technical Analysis
- **Candidate detection vs. semantic understanding:** OpenCV Canny contours detect raw pixel contrast boundaries, not semantic UI controls. Background containers, borders, and decorations may produce spurious boxes, while low-contrast buttons may be omitted.
- **Index resolution without a VLM:** In vision-language agents (e.g., SoM with GPT-4V), an LLM selects mark IDs visually. In this project (where no VLM is used), numbered marks provide a coordinate indexing mechanism; the caller/skill resolver must use programmatic heuristics (AT-SPI roles, text proximity, spatial ordering) to resolve which badge corresponds to the desired action.

---

## 3. Bounded 3-Tier Recovery Engine

### Location
`agent/safety/guards.py` (re-exported via `agent/guards.py`)

### Stuck Detection Mechanism
The `StuckDetector` computes a 256-bit difference hash (dHash) from a $16 \times 16$ downscaled grayscale thumbnail of the screenshot:

$$I_{16 \times 16} = \text{downscale}(\text{grayscale}(I), 16, 16)$$

$$\mu = \frac{1}{256} \sum_{i=1}^{256} p_i, \quad b_i = \begin{cases} 1 & \text{if } p_i > \mu \\ 0 & \text{otherwise} \end{cases}$$

When the exact same 256-bit hash persists across $N = 4$ consecutive steps, the screen is classified as near-identical (frozen or unprogressing), triggering the recovery state machine.

### Escalation Tiers
Rather than terminating immediately, the `RecoveryEngine` executes bounded recovery actions across three escalating tiers:

```
[Screen Near-Identical for 4 Steps]
                 │
                 ├──> Tier 1: Press 'Escape' (Dismiss transient menus / modals)
                 │
                 ├──> Tier 2: Click Neutral Area (950, 50) + Press 'Escape' (Reset input focus)
                 │
                 ├──> Tier 3: Send 'Alt+Tab' (Cycle window focus / force redraw)
                 │
                 └──> Exhausted: Halt loop with RECOVERY_EXHAUSTED
```

### Honest Technical Analysis
- **Why recovery is "bounded best-effort", NOT "non-destructive":**
  1. **Escape:** Pressing Escape can dismiss unsaved dialogs or abandon in-progress input forms.
  2. **Neutral click (950, 50):** The coordinate $(950, 50)$ normalized assumes a clear margin in the top-right desktop. On some window managers or resolutions, this may strike a window close button, a panel icon, or a browser tab.
  3. **Alt+Tab:** Changing window focus can redirect subsequent keyboard input to an arbitrary background window if the active window is not properly refocused.
- **Buffer management:** Callers must explicitly call `stuck_detector.reset_history()` after executing a recovery action; otherwise, the unchanged frame count will immediately re-trigger recovery on the subsequent step before the environment has responded.

---

## 4. Hybrid Web Automation Layer (Playwright + xdotool)

### Location
`agent/core/web_driver.py` (re-exported via `agent/web_driver.py`)

### Dispatcher Logic
For web tasks (`browser_*`), the system coordinates between high-level browser DOM control and low-level OS input:

```
                      +-----------------------------+
                      |       Web Action Target     |
                      +-----------------------------+
                                     │
                    Try Playwright DOM Selector
                                     │
                     ┌───────────────┴───────────────┐
                     ▼                               ▼
                 [Success]                       [Failure]
             DOM Click / Fill                        │
                                          Take Fresh Screenshot
                                                     │
                                          Extract Visual Bounding Box
                                                     │
                                          Denormalize Coordinates
                                                     │
                                          Execute xdotool Click
```

1. **Primary Route:** Direct DOM interaction via Playwright (`page.click(selector, timeout=3000)`, `page.fill(selector, text)`).
2. **Fallback Route:** If selector matching fails, times out, or the element is masked by an overlay, the dispatcher captures a **fresh** screenshot, computes visual coordinates, and falls back to `xdotool` pixel input.

### Honest Technical Analysis
- **Stale coordinate prevention:** The driver explicitly captures a new screenshot immediately after a DOM failure before computing fallback coordinates. Reusing stale coordinates from earlier steps is prohibited.
- **Container security note:** Playwright launches Chromium with `--no-sandbox` inside Docker. This flag is required for standard container execution without specialized seccomp/apparmor profiles, but reduces isolation between the browser process and the container user.

---

## 5. Generalized Skill Distillation & Smoke-Test Promotion Gates

### Location
`agent/learning/store.py`, `agent/memory/distill.py`, `agent/memory/promote.py`

### Distillation Mechanism
Successful step traces are distilled into reusable procedural skill cards. Fixed runtime literals (e.g., concrete filenames or entered text) are replaced with parameterized variables:
- `"mousepad notes_101.txt"` $\to$ `"mousepad {{FILE_NAME}}"`
- `"hello world"` $\to$ `"{{TEXT_CONTENT}}"`

### Promotion Gate (3-Seed Smoke Test)
Before a new distilled skill card is promoted into the active `KnowledgeStore`, it must pass validation runs across $K = 3$ distinct seeds:
- Each seed introduces parameter perturbations: altered file paths, modified text payloads, and jittered window geometries.
- If any run fails, promotion is rejected.

### Honest Technical Analysis
- **Smoke test vs. statistical generalization:** Passing 3 randomized parameter runs constitutes a basic regression smoke test. It demonstrates that the skill does not depend on a single hardcoded literal, but it does **not** establish statistical generalization across unseen application states or arbitrary desktop layouts.

---

## 6. Voice-Driven Interaction Engine

### Location
`agent/core/voice.py` (re-exported via `agent/voice.py`) and `demo_voice.py`

### Pipeline Flow
```
[User Speech] ──> [Microphone] ──> [PulseAudio Client Socket]
                                           │
                                           ▼
                             [Faster-Whisper Neural ASR]
                             (tiny.en, int8 CPU quantization)
                                           │
                                           ▼
                                 [Transcribed Prompt]
                                           │
                                           ▼
                              [Agent Execution Loop]
                                           │
                                           ▼
                           [pyttsx3 / eSpeak-NG Local TTS]
                                           │
                                           ▼
                                [Audio Spoken Feedback]
```

### Subsystem Properties
- **Speech-to-Text (STT):** Powered by `Faster-Whisper` running the quantized `tiny.en` Transformer model on CPU (`int8`).
- **Text-to-Speech (TTS):** Uses `pyttsx3` backed by `eSpeak-NG` for local, zero-network speech synthesis.
- **Headless Fallback:** If audio hardware or PulseAudio is unavailable, `VoiceInterface` falls back to standard text I/O (`input()` / `print()`).

### Honest Technical Analysis
- **Clarification on model class:** `Faster-Whisper` is a neural model (pretrained encoder-decoder Transformer for automatic speech recognition). Its use is strictly restricted to transcribing audio to text; it does **not** perform GUI reasoning, visual grounding, or desktop planning.
- **Host dependency:** PulseAudio audio pass-through requires mounting `/tmp/pulseaudio.socket` from the host OS into the Docker container. This is a host resource mount and constitutes an exception to strict container isolation.
- **Offline provisioning:** On initial execution, `faster-whisper` attempts to download model weights from Hugging Face unless the model directory is pre-provisioned in the container image or mounted locally.

---

## 7. Conversational Computer Agent & Explain-While-Working Mode

### Location
- `agent/core/conversation.py`: High-level conversational agent orchestrator
- `agent/core/dialogue_manager.py`: Multi-turn state machine and confirmation gating
- `agent/core/intent_parser.py`: Natural language intent classification and entity slot filling
- `agent/core/task_planner.py`: Multi-step plan decomposition with precondition/postcondition specifications
- `agent/core/response_generator.py`: Natural spoken explanations, pre/post action statements, and guidance
- `agent/memory/conversation_memory.py`: Multi-turn context tracking and entity/pronoun resolution
- `agent/core/local_llm.py`: Optional local Ollama LLM integration with deterministic fallback

### The Four Modes of Interaction
1. **Listen:** Listens for natural spoken speech (Faster-Whisper) or typed text input without demanding rigid syntax.
2. **Talk:** Responds with natural spoken language explanations and conversational roadmaps.
3. **Explain:** Articulates intent *before* taking actions ("I am now going to open VS Code...") and reports outcomes and verification *after* execution.
4. **Execute:** Decomposes user goals into structured multi-step plans and pauses for user confirmation before executing milestone or potentially risky steps ("Would you like me to do that?").

### Architecture & Data Flow
```
             [User Microphone / Stdin]
                        │
                        ▼
           [Faster-Whisper Local STT]
                        │
                        ▼
      [IntentParser (Rule + Pattern + Classifier)]
                        │
                        ▼
         [TaskPlanner (Multi-Step Plan)]
                        │
                        ▼
      +───────────────────────────────────────+
      │      DialogueManager State Machine    │
      │  (IDLE ──> EXECUTING ──> WAITING)     │
      +───────────────────────────────────────+
           │                             │
   [Requires Confirmation?]        [Action Step]
           │                             │
     Yes: Ask User                 Execute Action
   ("Would you like me           (Playwright / xdotool)
    to do that?")                        │
           │                             ▼
           │                      Verify Outcome
           │                             │
           └──────────────┬──────────────┘
                          ▼
             [ResponseGenerator]
           (Pre/Post Explanations + Guidance)
                          │
                          ▼
            [Local TTS (pyttsx3 / eSpeak)]
                          │
                          ▼
             [Audio Spoken Feedback]
```

### Honest Technical Analysis
- **What it does:** Enables natural, interactive guidance and turn-taking where the user can speak or type ("Open VS Code and explain how I can run my project"), hear the agent's plan upfront, confirm next steps ("Yes, do it"), and receive step-by-step progress and postcondition verification reports.
- **What it does not do:** It does not use unconstrained cloud LLM hallucinations to guess arbitrary shell scripts. Actions are dispatched through safe, verified deterministic skills and policy guards.
- **Optional Local LLM:** A local Ollama daemon can optionally be attached to assist in free-form paraphrasing, but the system is fully functional offline without it.
