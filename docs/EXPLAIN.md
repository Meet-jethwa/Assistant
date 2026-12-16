# Plain-Language Walkthrough Script (`docs/EXPLAIN.md`)

> A spoken 5-minute architecture & methodology walkthrough covering every subsystem from first principles.

---

## 1. The 6-Step Execution Loop (`agent/core/loop.py`) — ~60s
Every task runs inside a capped loop (`StepCap(25)`, `TimeCap(120s)`, and a `15s` per-step timeout) so no run can hang forever:

1. **Look:** Capture a live screenshot via `scrot` and read live desktop widgets from the Linux accessibility bus (**AT-SPI**) for the target application (`mousepad` or `thunar`).
2. **Guard:** Check step/time caps and run `StuckDetector` (compares quantized `64x40` grayscale frames across `4` consecutive steps, tolerating `<= 3` blinking-cursor cells). If the screen is frozen, `RecoveryEngine` escalates through `Escape` $\to$ neutral click `(950, 50)` $\to$ `Alt+Tab` up to `3` times.
3. **Think:** `SemanticSkillAgent` first checks `wmctrl` and AT-SPI for blocking modal popups (`check_and_dismiss_popups`). Then, for the active skill step, it either queries `StrategyBandit` (`semantic_click` vs keyboard `shortcut`), calls `Resolver.resolve()` to locate the UI element dynamically, or performs a calibrated `wait`.
4. **Policy Gate:** Before anything touches the OS, `policy.check_action()` matches `text`, `command`, and `text_payload` against deterministic word-boundary regexes (`ALLOW` safe GUI actions, `CONFIRM` single-file `rm`/`mv -f`, `BLOCK` `rm -rf`/`mkfs`/`dd`/fork bombs). Notice this is **one defensive layer, not a hard security boundary**.
5. **Act:** Scale normalized `[0, 1000]` coordinates to real display geometry (`xdotool getdisplaygeometry`) and dispatch input via `xdotool` (or Playwright Chromium DOM selectors for web tasks).
6. **Record (and Learn if Agent C):** Save the screenshot, Canny region overlay (`step_*_som.png`), policy decision, and timing to `traces/run_*`. If `use_learning=True` (`Agent C`), record step latency in `TimingCalibrator` and update `StrategyBandit` / `LocatorMemory` in `KnowledgeStore`.

---

## 2. The Layered Semantic Resolver (`agent/core/resolver.py`) — ~45s
Why doesn't Agent B/C break when windows move or fonts change?
- It filters the AT-SPI widget tree to the target app (`TargetSpec.parent_app`), ignoring background XFCE panels/daemons and stale windows.
- If `LocatorMemory` promoted a working strategy earlier (e.g. `atspi_exact` after 3 straight passes), it tries that first.
- Otherwise it walks down a fixed fallback chain until one succeeds:
  1. **`atspi_exact`** — exact accessibility name/role match from D-Bus widget coordinates.
  2. **`atspi_fuzzy`** — `SequenceMatcher >= 0.70` match for slightly altered labels.
  3. **`atspi_role_label`** — match by widget role (for example `text` or `page tab list`) with largest-area tie-breaking.
  4. **`ocr`** — Tesseract bounding-box word search directly on pixels when accessibility metadata is missing.
  5. **`template`** — multi-scale OpenCV normalized cross-correlation (`[0.9, 1.0, 1.1]`) for icon-only targets.

---

## 3. Why Baseline A Is Weak on Purpose — ~45s
- `Baseline A` (`agent/baselines/scripted_replay.py`) is **not** a strawman meant to represent modern Playwright/accessibility tools — it is a **deliberate floor** implementing blind pixel replay, unparameterized filenames, and static `time.sleep` waits.
- Under clean, static `(50, 50)` geometry (`none`), Baseline A succeeds **`100.0%` (`105/105`)** on GUI tasks because fixed coordinates still line up.
- Under `hostile`, those exact pixel coordinates miss the moved window, get caught by modal Zenity popups, and write wrong filenames (`0.0%`, `0/105`) while Agents B and C both score **`100.0%` (`105/105`)** across 7 authored GTK tasks on Mousepad and Thunar.
- Note that the hostile perturbation, tasks and checks were written by the author and tuned during development, and B/C execute pre-authored per-task skills rather than open-ended planning; all evaluation hypotheses were committed to git before the runs (self-committed, not independently timestamped). On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays, popups and changed filenames on 7 authored tasks where a fixed-pixel replay does not.

---

## 4. How Seeded Perturbation Works (`evals/perturb.py`) — ~45s
For base seed `s` and repeat `r`, `actual_seed = s + 17 * r` deterministically drives:
- **`none`:** Fixed `(50, 50, 800, 600)`, `0.0s` delay, no popups, `Greybird`, `Sans 10`, suffix `""`.
- **`hostile`:** Random geometry `[120..320, 70..180, 650..850, 480..580]`, `0.8–2.8s` launch delay, `65%` chance of an asynchronous Zenity warning popup (`0.6–2.0s` delayed), GTK theme rotation (`Adwaita`, `Greybird-dark`, `HighContrast`, `Greybird`), font resize (`Sans 9/11/12`), and unique filename suffixes `_{S%1000:03d}`.

---

## 5. How Results Are Generated and Verified — ~45s
- Every evaluation run acquires `eval_lock` (`evals/lock.py`) so only one agent ever touches Xvfb display `:1` at a time.
- Each suite writes immutable CSV rows + a `manifest.json` checking `actual_rows == expected_rows` and exact `GIT_COMMIT` (`1698880` for `v0.4.0`).
- `evals/tasks/*.py` separates **GUI** (`gui = True`), **Non-GUI** (`gui = False`, reported separately), and **Policy Unit Tests** (`evals/run_safety_suite.py` -> `results/policy_unit_tests.json`).
- `evals/make_report.py` compiles `results/summary.md`, `results/learning_curve.png`, and the `<!-- RESULTS -->` block in `README.md` strictly from CSVs; `evals/plot_results.py` generates `results/gui_success_chart.png`.
- Finally, CI and local gates run `scripts/verify_no_fabrication.py`, which recomputes every rate and 95% Wilson CI from `results/raw_*.csv` and exits with code `1` if even a single CSV cell or markdown number is altered.
