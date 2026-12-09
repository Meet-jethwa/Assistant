# Five-Minute Spoken Walkthrough & Reviewer Q&A (`docs/WALKTHROUGH_5MIN.md`)

> Spoken presentation script plus the 10 hardest reviewer questions and honest answers.

---

## Part A — 5-Minute Spoken Walkthrough

### 1. The 6-Step Execution Loop (~60s)
Every run executes inside a hard-capped loop (`StepCap = 25`, `TimeCap = 120s`, `step_timeout = 15.0s`) in `agent/core/loop.py`:

1. **Look:** Capture a live PNG screenshot with `scrot` and read live application widgets from Linux AT-SPI (`pyatspi`, filtered to `parent_app` so background desktop panels are ignored).
2. **Guard:** Check step/time caps and run `StuckDetector` (compares quantized `64x40` grayscale frames across `4` consecutive steps, tolerating `<= 3` blinking-cursor cells). When stuck, `RecoveryEngine` escalates through `Escape` $\to$ neutral click $\to$ `Alt+Tab` up to `3` retries.
3. **Think:** `SemanticSkillAgent` first checks `wmctrl` and AT-SPI for blocking modal popups (`check_and_dismiss_popups`). Then, for the current skill step, it chooses a strategy (`StrategyBandit` if learning is enabled), calls `Resolver.resolve()` to locate the control dynamically, or performs a wait.
4. **Policy Gate:** Before anything touches the OS, `policy.check_action()` matches `text`, `command`, and `text_payload` against deterministic word-boundary regexes (`ALLOW`, `CONFIRM`, `BLOCK`).
5. **Act:** Scale normalized `[0, 1000]` coordinates via `xdotool getdisplaygeometry` and dispatch clicks/keys via `xdotool` (or Playwright Chromium DOM selectors when configured).
6. **Record:** Save step screenshots (`step_<n>.png`), Set-of-Marks contour overlays (`step_<n>_som.png`), policy decisions, and `perturbation_audit.json` inside `traces/run_*`. If `Agent C` (`use_learning=True`) is active, record step latency into `TimingCalibrator` and reward outcomes into `StrategyBandit`.

---

### 2. The Five-Tier Semantic Resolver (~45s)
Why do Agents B and C survive moved windows, theme switches, and font resizes where fixed coordinates fail? Because `Resolver.resolve()` (`agent/core/resolver.py`) walks down five ordered fallback strategies on the active `parent_app` window until one locates a target:

1. **`atspi_exact`** — exact AT-SPI accessible name and role match over D-Bus.
2. **`atspi_fuzzy`** — `SequenceMatcher >= 0.70` similarity match when labels change slightly.
3. **`atspi_role_label`** — matches control role (`text`, `page tab list`, `push button`) with largest bounding-box tie-breaking.
4. **`ocr`** — Tesseract bounding-box word search directly over screenshots when AT-SPI labels are absent.
5. **`template`** — multi-scale OpenCV normalized cross-correlation (`[0.9, 1.0, 1.1]`) for icon-only targets.

---

### 3. Why Baseline A Is a Deliberate Floor (and What Ablations Show) (~45s)
- **`Baseline A`** (`agent/baselines/scripted_replay.py`) is intentionally a **deliberate floor**: blind fixed coordinates (`[35, 12]`, `[55, 50]`, `[250, 200]`), static `time.sleep` waits, unparameterized filenames (`/root/notes.txt`), and zero popup handling. Under clean `none` conditions on `(50, 50)`, Baseline A gets `100.0% (105/105)` on GUI tasks. Under `hostile`, it collapses to **`0.0% (0/105)`** while Agents **B** and **C** hit **`100.0% (105/105)`**.
- We ran `45`-run hostile ablations (`edit_001`, `edit_002`, `files_001`) isolating single fixes: adding popup dismissal (`A+`: `0/45`), adding `wmctrl` window-relative coordinates (`A-rel`: `0/45`), or combining both (`A-rel+`: `0/45`) all closed **`0.0` percentage points** of the gap. Why? Because `hostile` failure is conjunctive — filename suffixes change on `100%` (`45/45`) of hostile runs, and desktop-menu launches (`Applications -> Run Program`) fail `20%–53%` of runs before the window even opens when theme shifts and popups collide with menu focus.

---

### 4. How Perturbation Works & Per-Run Verification (~45s)
- In `evals/perturb.py`, deterministic seeds (`actual_seed = base_seed + 17 * repeat`) control:
  - **`none`:** fixed `(50, 50, 800, 600)`, `0.0s` delay, no popups, `Greybird` theme, `Sans 10`, empty suffix.
  - **`hostile`:** random geometry `[120..320, 70..180, 650..850, 480..580]`, `0.8–2.8s` launch delay, `65%` chance of a Zenity warning modal (`0.6–2.0s` delayed), GTK themes (`Adwaita`, `Greybird-dark`, `HighContrast`, `Greybird`), fonts `Sans 9/11/12`, and file suffixes `_{S%1000:03d}`.
  - **`severe` (exploratory):** `3.0–5.0s` launch delay, `100%` popup probability with `2` staggered Zenity popups, small off-center window `500–600 x 360–440`.
- Because historical `v0.4.0` traces did not log window geometry or startup delays per run, we added per-run CSV and `perturbation_audit.json` telemetry and ran a fresh `135`-run `hostile` batch (`results/verify_hostile_logged/`, `N=45/agent`): startup delays executed **`45/45 (100%)`**, seeded popups spawned **`30/30 (100%)`**, B/C moved windows **`45/45 (100%)`** and dismissed **`30/30 (100%)`** spawned popups (`A` moved `36/45 = 80%` because `9/45` failed to open an app window).

---

### 5. How Results Are Verified (~30s)
- Every run holds exclusive `eval_lock` (`evals/lock.py`) on `DISPLAY=:1` and writes immutable CSV + `manifest.json` records with exact `GIT_COMMIT`.
- `evals/make_report.py` regenerates `results/summary.md` and `README.md` strictly from raw CSVs (lead: GUI-only hostile -> ablations -> exploratory `severe`), keeping Non-GUI (`urllib`, `cp`) and Policy Unit Tests (`16/16`) strictly separate.
- `scripts/verify_no_fabrication.py` recomputes every rate, Wilson 95% CI, and manifest commit hash, exiting non-zero if any number diverges. All evaluation hypotheses were committed to git before the runs in `docs/HYPOTHESES.md` (self-committed, not independently timestamped).

---

### 6. What Is NOT Proven (~35s)
Say this explicitly:
- **Adaptive learning (`Agent C`) is NOT proven effective:** In the `200`-run Phase 4 test, accuracy was identical (`100%` vs `100%`) and Rounds 4–5 speedup was `+7.46%`, below the `>= 15.0%` decision threshold — **no measurable learning effect**.
- **Agent C is NOT better than Agent B on `severe`:** At `N=15`, Fisher `p = 0.4828`; scaled to `N=45` (`results/severe_n45/`), Agent B scored `45/45 (100.0%)` vs Agent C `43/45 (95.6%)`, two-sided Fisher exact **`p = 0.4944 > 0.05`** (exploratory, not significant).
- **General-world desktop competence is NOT proven:** Evidence covers **only two GTK apps (Mousepad, Thunar) across 7 authored GUI tasks** inside an Ubuntu X11 Docker container, using author-written tasks/checks and pre-authored domain skills.
- **Hard security confinement is NOT proven:** Regex policy (`agent/safety/policy.py`) is **not** a security boundary. And `198` unit tests mock OS/display calls; the container benchmark runs and `3` live `@pytest.mark.e2e` tests are the real OS evidence.

---

## Part B — 10 Hard Reviewer Questions & Honest Answers

### 1. Why didn't Agent A's `"0/105"` vs Agent B's `"105/105"` shrink when you gave A window-relative coordinates and popup dismissal (`A-rel+`)?
Because failure under `hostile` is conjunctive across 4 mechanisms (`results/ablation_a_rel/`): even though `A-rel` used `wmctrl`-relative coordinates (`11/15` on `edit_001`) and `A+`/`A-rel+` dismissed `90` popups (`30/45` runs), `100%` of hostile prompts require dynamic `_{seed%1000:03d}` filenames that Baseline A doesn't parse, and `20%–53%` of runs failed during XFCE panel launching (`[35, 12] -> [55, 50]`) when popup dismissal stole focus or closed the Applications menu.

### 2. Wait — if `v0.4.0` traces lacked per-run window geometry and startup-delay logs, how do we know those perturbations really ran?
For historical `v0.4.0` (`1698880`), `window_moved` (`0/135` logged) and `ctx.startup_delay` (`0/135` slept explicitly) were genuine logging/wiring gaps uncovered by our trace audit. We fixed both in `evals/perturb.py` and `agent/core/loop.py`, verified a 10-seed live X11 audit (`10/10` moves, `6/6` popups), and ran a new `135`-run per-run logged `hostile` batch (`results/verify_hostile_logged/`, `45/45` measured launch waits matching `1.95s` seeded delay, `45/45` B/C window moves, `30/30` spawned popups).

### 3. Does `Agent C` actually outperform `Agent B` under harder `severe` conditions?
**No.** The small `N=15` slice (`15/15` vs `13/15`) was not significant (`p = 0.4828`). When scaled to `N=45` (`results/severe_n45/`), Agent B scored **`45/45 (100.0%)`** (`47.77s`) while Agent C scored **`43/45 (95.6%)`** (`49.66s`, `2` `step_timeout` aborts on `files_001` during overlapped popup + AT-SPI scans; two-sided Fisher exact **`p = 0.4944 > 0.05`**).

### 4. Why are Agents B and C slower than Baseline A (`none`), and why is C slower than B (`hostile`)?
Under `none`, A blindly fires pixels (`15.02s`), whereas B (`18.48s`) and C (`19.07s`) query live AT-SPI trees and verify state each step. Under `hostile`, `TimingCalibrator` in Agent C computes `p90 + 0.3s` (`1.6s–3.2s`) wait ceilings from full-step latencies, elongating subsequent wait steps (`38.29s` vs B's `33.35s`).

### 5. Since `B` and `C` use pre-authored per-task skills (`agent/skills/`), aren't they basically scripted too?
Skill *plans* (steps like open -> type -> Save As) are authored per domain — B and C do **not** invent plans on unseen apps. What is dynamic at runtime is UI widget grounding (`AT-SPI`/`OCR`/`OpenCV` without fixed pixel coords), dynamic prompt argument extraction, and modal popup interruption handling.

### 6. Why call the learning experiment `"no measurable effect"` if `StrategyBandit` picked faster shortcuts?
On `files_001` and `edit_001`, `StrategyBandit` shifted from `semantic_click` (`0/3`) to `shortcut` (`17/17`). Yet aggregate outcomes failed both criteria committed before the runs in `docs/HYPOTHESES.md`: Control already scored `100%` (`+0.0` pts accuracy headroom), and overall Rounds 4–5 runtime dropped only `+7.46%` (`< 15.0%` required).

### 7. Is `agent/safety/policy.py` a real security boundary against rogue scripts or prompt injection?
**No.** It is a regex check over action text/command fields (`ALLOW`/`CONFIRM`/`BLOCK`). It blocks `rm -rf`, `mkfs`, and `dd` strings (`16/16` unit tests), but can be bypassed by Python stdlib calls (`shutil.rmtree`), shell encoding tricks, `find -delete`, or GUI `Shift+Delete`. That is why the agent runs strictly inside a Docker sandbox and must not be run on a host desktop.

### 8. Why do `browser_001`–`005` use headless `urllib` instead of a visible GUI browser?
Inside this Ubuntu 24.04 container, `/usr/bin/firefox` is an unconfigured snap stub (`requires the firefox snap to be installed`), and Playwright Chromium uses direct DOM selectors rather than OS AT-SPI/OpenCV perception. We mark browser tasks statically as `gui = False` and keep them out of headline GUI numbers.

### 9. Wait — you say "commit before the runs", was there an external timestamp authority or OSF registration?
**No.** Hypotheses were committed to git (`301702b` in `docs/HYPOTHESES.md`) before running `agent/learning/experiment.py` and `v0.4.0` (`1698880`), verified in `docs/PROVENANCE.md` — they were **self-committed, not independently timestamped**.

### 10. If most of `pytest` mocks OS calls, how do we know the real GTK desktop loop actually works?
The real proof comes from: (a) the sequential Ubuntu 24.04 X11 Docker benchmark matrices (`results/run_20261201_*`, `results/verify_hostile_logged/`, `results/ablation_a_rel/`, `results/severe_n45/`) with step PNG screenshots + `perturbation_audit.json`, plus (b) the `3` live `@pytest.mark.e2e` container tests (`tests/test_e2e.py`) that actually launch Mousepad and Thunar on `DISPLAY=:1` and verify created files on disk.
