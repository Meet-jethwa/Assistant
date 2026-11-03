# Computer Agent: Architectural Deep Dive & Specification

> **Comprehensive engineering blueprint and technical reference for all core agent subsystems.**

---

## 1. Normalized Coordinate Grid ($[0, 1000]$ System)

### Location
`agent/core/actions.py` (re-exported via `agent/actions.py`)

### Rationale & Math
Physical monitor resolutions vary dynamically across developer machines and virtual displays (e.g., $1024 \times 768$, $1280 \times 800$, $1920 \times 1080$). The agent outputs actions on a fixed, resolution-independent integer grid from $0$ to $1000$.

At runtime, the OS execution engine queries active display dimensions via `xdotool getdisplaygeometry` and dynamically denormalizes target coordinates to physical pixels:

$$\text{Pixel}_x = \text{clamp}\left(\text{round}\left(\frac{x_{\text{norm}}}{1000} \times \text{Width}_{\text{screen}}\right), 0, \text{Width}_{\text{screen}} - 1\right)$$

$$\text{Pixel}_y = \text{clamp}\left(\text{round}\left(\frac{y_{\text{norm}}}{1000} \times \text{Height}_{\text{screen}}\right), 0, \text{Height}_{\text{screen}} - 1\right)$$

### Implementation Excerpt
```python
def get_active_display_geometry() -> tuple[int, int]:
    try:
        output = subprocess.check_output(["xdotool", "getdisplaygeometry"]).decode().strip()
        w, h = map(int, output.split())
        return w, h
    except Exception:
        return 1280, 800

def denormalize(x_norm: int, y_norm: int) -> tuple[int, int]:
    screen_w, screen_h = get_active_display_geometry()
    x_px = int(round((x_norm / 1000.0) * screen_w))
    y_px = int(round((y_norm / 1000.0) * screen_h))
    return max(0, min(screen_w - 1, x_px)), max(0, min(screen_h - 1, y_px))
```

---

## 2. Hybrid Visual Perception & Set-of-Marks Grounding

### Location
`agent/core/perception.py` (re-exported via `agent/perception.py`)

### Pipeline Logic
1. **AT-SPI Accessibility Extraction:** Queries D-Bus accessibility tree for native GTK applications.
2. **OpenCV Fallback Contour Detection:** If AT-SPI yields $< 3$ interactive nodes (e.g., Chromium, Electron apps), the system runs Gaussian blur + Canny edge detection (`cv2.Canny(50, 150)`) and filters external contour bounding boxes ($15 < w < 800$ and $15 < h < 600$).
3. **Set-of-Marks (SoM) Badging:** Overlays numbered high-contrast badges on interactive element centroids:
   $$\text{center}_x = x + \left\lfloor\frac{w}{2}\right\rfloor, \quad \text{center}_y = y + \left\lfloor\frac{h}{2}\right\rfloor$$
4. **Mark-to-Coordinate Mapping:** Generates `{mark_id: (center_x, center_y)}` so actions can reference badge IDs directly.

---

## 3. Active 3-Tier Backtracking Recovery Engine

### Location
`agent/safety/guards.py` (re-exported via `agent/guards.py`)

### Problem
Traditional automation scripts hang or terminate passively when an unprompted modal dialog or frozen menu blocks the workflow.

### Multi-Tier Escalation
When `StuckDetector` detects identical screen states across 4 consecutive steps (perceptual hash diff $\le 2$):
- **Attempt 1 (`RECOVERY_ESC`):** Presses `Escape` to close context menus or dialogs.
- **Attempt 2 (`RECOVERY_NEUTRAL_CLICK`):** Clicks neutral top-right margin $(950, 50)$ and presses `Escape` to reset focus.
- **Attempt 3 (`RECOVERY_ALT_TAB`):** Emits `alt+Tab` chord to cycle window manager focus and force a repaint.
- **Attempt 4 (`RECOVERY_EXHAUSTED`):** Halts safely with diagnostic logs.

---

## 4. Hybrid Web Automation Layer (Playwright + xdotool)

### Location
`agent/core/web_driver.py` (re-exported via `agent/web_driver.py`)

### Dispatcher Architecture
For `browser_*` evaluation tasks:
- Chromium runs inside virtual display `DISPLAY=:1` (`headless=False`).
- The agent attempts direct DOM actions (`try_dom_click(selector)`, `fill_input(selector, text)`).
- If the DOM selector fails or times out, the dispatcher falls back to normalized coordinate clicking via `xdotool`.

---

## 5. Generalized Skill Cards & Perturbation Promotion Gates

### Location
`agent/memory/distill.py` and `agent/memory/promote.py`

### Mechanism
- **Distillation Abstraction:** Replaces raw execution literals with procedural variables (e.g., `{{TARGET_FILENAME}}`, `{{SAMPLE_TEXT}}`).
- **3/3 Perturbed Promotion Gate:** Candidate cards must pass 3 consecutive runs under randomized environment noise (different target filenames, altered text, and jittered window geometry) without statistical regression.

---

## 6. Voice-Driven Interaction Engine

### Location
`agent/core/voice.py` (re-exported via `agent/voice.py`) and `demo_voice.py`

### Subsystems
- **Speech-to-Text (STT):** `Faster-Whisper` running quantized offline models (`tiny.en` on CPU `int8`).
- **Text-to-Speech (TTS):** `pyttsx3` / `eSpeak-NG` generating spoken feedback.
- **Container Audio Routing:** PulseAudio client socket mapped to host audio streams.
