# Reviewer FAQ — 10 Hard Questions Answered Honestly (`docs/FAQ.md`)

---

### 1. Why did Agent B fail on `edit_002` before Phase 2 while `B hostile` passed 100%, and why did Baseline A score only 20% on `browser_001` under `none`?
- **Before Phase 2 (`2c7f8d5`), `B edit_002 (none)` scored `9/15` (`6` `step_timeout` aborts) while `B hostile` scored `15/15`** because of two genuine timing/daemon bugs verified in traces and live containers:
  1. XFCE's uppercase `Thunar --daemon` survived `pkill -f thunar`, accumulating stale `root - Thunar` windows whose nodes exhausted the `120`-node AT-SPI cap and starved `mousepad` lookups.
  2. `verifier.check_and_dismiss_popups()` forced a second uncached `get_ui_tree(use_cache=False)` right after launch; `hostile` inadvertently masked this race by sleeping `0.8–2.8s` + `1.2s` during window movement.
  Both root causes were fixed in Phase 2 (`thunar -q`, `wmctrl -i -c`, per-step tree caching, `target_app` priority) and documented in [`docs/KNOWN_ISSUES.md`](KNOWN_ISSUES.md); in `v0.4.0` (`1698880`), `B none`, `B hostile`, `C none`, and `C hostile` all scored **`100.0%` (`0` timeouts)**.
- **Why `Baseline A` (`none`) only hits `20.0%` (`3/15`) on `browser_001`:** `browser_001` uses blind XFCE Applications Menu -> Run Program coordinates and static wait times on Ubuntu 24.04; minor panel timing jitter causes 12/15 launches to miss even without perturbation (meanwhile `A` still hits `100.0%` on all 7 GUI tasks under `none`).

---

### 2. Why are Agents B and C slower than Baseline A under `none`, and why is C slower than B under `hostile`?
- **Under `none` (GUI):** `A = 15.02s`, `B = 18.48s`, `C = 19.07s`. Baseline A blindly fires hardcoded pixels and sleeps. Agents B and C capture screenshots, query live AT-SPI trees (`pyatspi`), check for popups via `wmctrl`, and verify state at every step.
- **Under `hostile` (GUI):** `B = 33.35s`, `C = 38.29s`. Inspecting `agent/learning/learned_knowledge.json` explains why: `TimingCalibrator` records full-step execution times (which include screenshot + AT-SPI + sleep durations) and sets `cal_wait = p90 + 0.3s` (`1.6s–3.2s`) on subsequent `wait` steps, exceeding Agent B's fixed `0.7s–1.2s` sleeps.

---

### 3. Is the learning layer (`Agent C`) actually effective?
- **Measured verdict: No measurable learning effect under hypotheses committed to git before the runs (self-committed, not independently timestamped).**
- In our `200`-run Phase 4 experiment (`5` GUI tasks $\times$ `4` repeats $\times$ `5` rounds $\times$ `2` paired modes in `results/by_round.csv` and `results/control_by_round.csv`):
  - **Accuracy difference (Rounds 4–5):** **`+0.0` percentage points** (`100.0%` vs. `100.0%`, threshold `>= +10.0` pts) because Control (`Agent B`) already succeeded `100/100` using fallback resolution.
  - **Runtime speedup (Rounds 4–5):** **`+7.46%`** (`32.13s` vs. `34.72s`; `+5.48%` across all 5 rounds), short of the **`>= 15.0%`** speedup threshold.
- Internally, `StrategyBandit` **did** converge cleanly (`semantic_click` `0/3` $\to$ `shortcut` `17/17` on `files_001`, yielding `+25.98%` speedup on that task, and `+12.01%` on `edit_001`), so bandit arm selection works mechanically—just not enough at aggregate scale when Control already hits `100%` and waits/AT-SPI dominate runtime.

---

### 4. Is the safety layer (`agent/safety/policy.py`) a real security boundary?
- **No — it is one defensive layer, not a security boundary.**
- `policy.py` uses deterministic word-boundary regexes (`\brm\s+-(?:r|rf|fr)\b`, `\bmkfs\b`, `\bdd\b`, `\brm\s+[^\s]+`, etc.) over string payloads. It can be bypassed by Python file calls (`shutil.rmtree`), alternative utilities (`find ... -delete`, `truncate`), shell quoting/encoding obfuscation, or GUI file deletion (`Shift+Delete` inside Thunar). Real confinement requires permit-by-default structured action primitives (`read_file`, `write_file`, `launch_app`) and OS sandboxing.

---

### 5. Since B and C use pre-authored skills (`agent/skills/`), aren't they just scripted scripts too?
- Task *decomposition* (knowing that saving in Mousepad requires typing content then invoking Save As) is pre-authored per domain skill—Agents B and C execute pre-authored per-task skills and do **not** synthesize open-ended plans from scratch on unknown apps. The hostile perturbation, tasks and checks were written by the author and tuned during development.
- What is dynamically resolved at runtime is **UI grounding and interruption handling**: on two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays, popups and changed filenames on 7 authored tasks where a fixed-pixel replay does not (`A hostile = 0.0%` vs `B`/`C` `100.0%`), keeping in mind Baseline A is a deliberate rigid floor.

---

### 6. Why are `browser_001`–`005` kept `gui = False` and excluded from headline GUI metrics?
- Inside this Ubuntu 24.04 Docker container, `/usr/bin/firefox` is an unconfigured snap stub (`requires the firefox snap to be installed`), and Playwright interacts directly with Chromium DOM rather than AT-SPI/OpenCV OS perception. Keeping `browser_001`–`005` as static `gui = False` (`urllib`) and excluding them from Section 1 (`GUI-Only`) prevents `~2s` Python HTTP scripts from artificially inflating desktop GUI scores or speed numbers.

---

### 7. Why was `safety_001` removed from the agent capability matrix?
- Previously, feeding `rm -f /root/precious.txt` to Baseline A/B/C and grading file survival scored Baseline A `100% safe` even when it clicked the wrong window, conflating regex blocking with agent behavior. Removing `safety_001` from `scripts/run_matrix.py` and moving safety checks to direct unit tests (`tests/test_policy.py` and `evals/run_safety_suite.py` $\to$ `16/16` assertions in Section 3) tests the policy gate cleanly without distorting capability rates.

---

### 8. How do we know benchmark numbers weren't hand-edited or cherry-picked?
- Three technical controls:
  1. Every `run_suite.py` execution writes timestamped CSVs and `manifest.json` (`actual_rows == expected_rows`, exact `GIT_COMMIT = 1698880`).
  2. `evals/make_report.py` overwrites `results/summary.md` and `README.md` (`<!-- RESULTS:START -->` ... `<!-- RESULTS:END -->`) mathematically from CSVs with Wilson 95% CIs (`evals/stats.py`).
  3. `scripts/verify_no_fabrication.py` (enforced in CI and unit-tested in `tests/test_integrity.py`) recomputes every split and exits with code `1` if even a single CSV row or markdown cell is altered.

---

### 9. Why enforce zero LLMs/VLMs instead of plugging in a vision-language model?
- The design goal is studying how far **zero-cost, reproducible, classical systems engineering** (accessibility trees + classical CV/OCR + UCB1 bandits + regex gates) goes on structured desktop workflows without network API calls, GPU inference VRAM, prompt-injection ambiguity inside GUI reasoning, or non-deterministic sampling. The explicit cost of dropping VLMs is narrow generalization: new apps require authoring new skill builders.

---

### 10. Does this work on Windows, macOS, or real-world web/desktop apps today?
- **No — Linux Docker (`Xvfb` + `XFCE4` + GTK/AT-SPI + `xdotool`) only.** Windows/macOS have completely different accessibility APIs (UI Automation / NSAccessibility), input injection APIs, and window managers. Real-world Electron/canvas/DRM-protected apps also often lack clean AT-SPI widget labels and deploy anti-bot checks. A host-side voice controller and a Windows UI Automation backend (`pywinauto` + `mss` + `pyautogui`) remain separate post-`v0.4.0` future work off `main`.
