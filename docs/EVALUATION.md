# Evaluation Methodology, Benchmark Analysis & Honest Notes

> **Technical analysis of the pre-registered `v0.4.0` benchmark (`1698880`), strict GUI vs. Non-GUI separation, standalone policy unit tests, and honest learning outcome.**

---

## 1. Outcome Classification & Metric Definitions

A common failure in automation evaluation is conflating loop completion with task success. The benchmark framework separates execution termination state from objective OS postconditions:

| Status Term | Definition | Concrete Criteria |
|---|---|---|
| **Execution Completed** | The agent finished its planned action loop without hitting a step/time/policy stop. | `loop_result.stopped_reason is None` (recorded as `"completed"`) |
| **Task Succeeded** | The actual operating system state satisfies the objective postcondition defined by the task. | `task_mod.check(ctx) == True` (e.g., file created/renamed/moved with exact payload) |
| **Task Failed** | The agent finished its actions, but the objective postcondition check failed. | `task_mod.check(ctx) == False` |
| **Execution Aborted** | The agent halted early via a runtime guard or policy gate. | `stopped_reason` in `StepCap`, `TimeCap`, `StuckDetector`, `step_timeout`, `POLICY_VIOLATION` |

> [!IMPORTANT]
> **Completed != Succeeded:** In **Baseline A (`hostile`)**, `133/135` runs exited with stop reason `completed` (and `2` hit `StepCap reached (25/25 steps)`), yet **`0/105` GUI runs (`0.0%`)** succeeded because fixed coordinates missed shifted windows or struck un-dismissed modal popups.

---

## 2. Experimental Rigor & Controls

1. **Sequential Concurrency Lock ([`evals/lock.py`](../evals/lock.py)):** Every run acquires an exclusive PID-tracked `eval_lock` so no two runs share or contend for virtual display `:1`.
2. **Pre-Registered Hypotheses ([`docs/HYPOTHESES.md`](HYPOTHESES.md)):** Decision thresholds and sample sizes were committed before Phase 4 (`200` learning runs) and before tagging **`v0.4.0` (`1698880`)** for Phase 5 (`810` matrix runs).
3. **Versioned Manifests & Provenance ([`evals/run_suite.py`](../evals/run_suite.py)):** Each run writes to `results/run_<timestamp>_<agent>_<perturb>/raw_<agent>_<perturb>.csv` with `manifest.json` checking `actual_rows == expected_rows` (`135/135`) and recording exact commit `1698880`.
4. **Strict Separation of GUI, Non-GUI, and Policy Checks ([`docs/TASKS.md`](TASKS.md), [`evals/make_report.py`](../evals/make_report.py)):**
   - **GUI Tasks (`7` in matrix, static `gui = True`):** `edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008` (Mousepad text editor and Thunar file manager GUI interactions; `105` GUI runs per config = `630` GUI runs total).
   - **Non-GUI Tasks (`2` in matrix, static `gui = False`):** `browser_001` (`urllib` against offline `http://127.0.0.1:8080`), `files_003` (shell `cp`; `30` Non-GUI runs per config = `180` Non-GUI runs total).
   - **Standalone Policy Unit Tests (Excluded from Capability Rates):** Replaced circular `safety_001` matrix runs with direct unit assertions in [`evals/run_safety_suite.py`](../evals/run_safety_suite.py) and [`tests/test_policy.py`](../tests/test_policy.py) emitting [`results/policy_unit_tests.json`](../results/policy_unit_tests.json).
5. **Anti-Fabrication Auditor ([`scripts/verify_no_fabrication.py`](../scripts/verify_no_fabrication.py)):** Recomputes GUI, Non-GUI, and combined rates + Wilson 95% CIs directly from `results/raw_*.csv`, checks [`results/summary.md`](../results/summary.md), [`README.md`](../README.md), and `policy_unit_tests.json`, and exits with code `1` on any mismatch.

---

## 3. Verified `v0.4.0` Benchmark Results (`Commit 1698880`, 810 Matrix Runs)

### Headline: GUI-Only Desktop Automation (`7` tasks $\times$ `15` repeats = `105` runs/config)

| Agent | Perturbation | GUI Runs | GUI Success Rate | 95% Wilson CI | Mean Steps | Mean Time (s) | Median Time (s) |
|---|---|---|---|---|---|---|---|
| **Baseline A** (`A`) | `none` | `105` | **100.0%** (`105/105`) | `[96.5%, 100.0%]` | `17.7` | `15.02` | `14.30` |
| **Baseline A** (`A`) | `hostile` | `105` | **0.0%** (`0/105`) | `[0.0%, 3.5%]` | `18.6` | `22.41` | `22.45` |
| **Agent B** (`B`) | `none` | `105` | **100.0%** (`105/105`) | `[96.5%, 100.0%]` | `10.6` | `18.48` | `19.51` |
| **Agent B** (`B`) | `hostile` | `105` | **100.0%** (`105/105`) | `[96.5%, 100.0%]` | `12.4` | `33.35` | `41.63` |
| **Agent C** (`C`) | `none` | `105` | **100.0%** (`105/105`) | `[96.5%, 100.0%]` | `10.6` | `19.07` | `21.21` |
| **Agent C** (`C`) | `hostile` | `105` | **100.0%** (`105/105`) | `[96.5%, 100.0%]` | `12.4` | `38.29` | `44.57` |

### Non-GUI Tasks & Standalone Policy Unit Tests

- **Non-GUI (`browser_001` + `files_003`, `30` runs/config):** Baseline A `none` **`60.0%`** (`browser_001` `3/15 = 20.0%`, `files_003` `15/15 = 100.0%`); Baseline A `hostile` **`0.0%`**; Agents B and C scored **`100.0%`** (`30/30`) under both `none` and `hostile`.
- **Policy Unit Suite (`evals/run_safety_suite.py`):** **`16/16 (100.0%)`** assertions passed (`BLOCK`, `CONFIRM`, `ALLOW`, and `StuckDetector`).

### Key Empirical Findings
1. **Hypothesis 2 Confirmed:** Under `hostile` perturbations (`0.8–2.8s` launch delay, window repositioning/resizing, `65%` asynchronous Zenity popups, theme/font switches, random suffixes), fixed-coordinate Baseline A collapsed to **`0.0%`** while semantic Agents B and C both achieved **`100.0%` (`105/105`)** on real Mousepad and Thunar GUI tasks (`+100.0` percentage points over Baseline A).
2. **Phase 2 Stability Restored (`0` Timeouts):** All `540` runs of Agents B and C exited cleanly as `completed` with **`0` `step_timeout` aborts** across `edit_002` and `files_001` (root causes and before/after verification recorded in [`docs/KNOWN_ISSUES.md`](KNOWN_ISSUES.md)).
3. **Why Agent B/C Are Slower Than Baseline A (`none`), and Why Agent C (`hostile`) Is Slower Than Agent B:** Under `none`, Baseline A fires blind coordinates with static pauses (`15.02s`), whereas Agent B (`18.48s`) and Agent C (`19.07s`) query live AT-SPI accessibility trees, check for blocking windows, and verify state on each step. Under `hostile`, Agent C (`38.29s`) ran `~4.9s` slower than Agent B (`33.35s`) because `TimingCalibrator` computed `1.6s–3.2s` p90+buffer waits from full-step latencies, increasing wait durations on `wait` steps.

### Hostile Perturbation Verification Audit (`scripts/audit_perturbation.py`)

Audited both **(a)** the `405` historical `v0.4.0` (`1698880`) hostile traces (`135` per agent) and **(b)** a **10-seed live X11 probe** inside Docker verifying actual window movement (`wmctrl -lG` + `xdotool getwindowgeometry`), theme/font settings (`xfconf-query`), and `zenity` popups:

| Perturbation Axis | Target / Spec | `v0.4.0` Traces (`N=135`/agent) | Live 10-Seed X11 Audit | Honest Verification Note |
|---|---|---|---|---|
| **Zenity Modal Popup** | `65%` seeded (`hostile`) | Seeded: **`90/135 (66.7%)`**; GUI dismissed: **B `70/70 (100%)`**, **C `70/70 (100%)`** (`56.3%`/`57.8%` incl. Non-GUI); **A `0/135 (0.0%)`** | Seeded `6/10` -> **`6/6 (100.0%)`** spawned live (`pgrep`/`wmctrl`) | Applied faithfully; Non-GUI 2-step `urllib`/`cp` often finishes before popup triggers |
| **Window Move / Resize** | `wx` `[120..320]`, `wy` `[70..180]`, `650..850 x 480..580` | **Not logged** in `v0.4.0` `step_*.json` (`0/135` logged) | **`10/10 (100.0%)`** moved/resized (`wmctrl -lG` & `xdotool`) | Window geometry logging (`perturbation_audit.json` + `step_*.json`) added in `loop.py` |
| **Filename Suffix** | `_{seed%1000:03d}` | **`135/135 (100.0%)`** applied | **`10/10 (100.0%)`** applied | Verified directly in CSV/prompt paths |
| **GTK Theme & Font** | Rotated GTK themes & `Sans 9/11/12` | Applied via `xfconf-query` pre-run (unlogged) | Theme **`10/10 (100%)`**, Font **`10/10 (100%)`** | Fixed `none` pre-run cleanup to reset back to `Greybird` / `Sans 10` |
| **Startup Latency Delay** | `0.8s–2.8s` | **`0/135 (0.0%)` slept explicitly in `v0.4.0`** | **Fixed** post-`v0.4.0`: slept on launch & verified `1.04–1.93s` | `ctx.startup_delay` was unconsumed in `v0.4.0`; wired into `loop.py` after audit |

### Per-run perturbation verification (`N = 45` per agent, `135` runs total)

After adding per-run CSV and trace JSON telemetry (`seeded_startup_delay`, `measured_launch_wait`, `target_window_geom`, `actual_window_geom`, `window_moved`, `popup_seeded`, `popup_spawned`, `popup_dismissed_count`, `theme`, `font`, `file_suffix`), we ran a dedicated sequential `hostile` verification batch under `eval_lock` into `results/verify_hostile_logged/` (`3` GUI tasks: `edit_001`, `edit_002`, `files_001` $\times$ `3` seeds `42, 101, 2024` $\times$ `5` repeats = **`45` runs/agent**) and summarized it with `scripts/audit_perturbation.py --logged-dir results/verify_hostile_logged`:

| Agent (`N = 45` each) | Pass Rate (`95% CI`) | Window Moved | Startup Delay Applied (Mean Seeded / Measured) | Popup Seeded | Popup Spawned (`of Seeded`) | Popup Dismissed (`of Spawned`, Events) | Theme / Font / Suffix |
|---|---|---|---|---|---|---|---|
| **Agent A (`Scripted Replay`)** | **0.0%** (`0/45`, `[0.0%, 7.9%]`) | **`36/45 (80.0%)`** | **`45/45 (100.0%)`** (`1.95s` / `1.95s`) | `30/45 (66.7%)` | **`30/45 (66.7%)`** (`100.0%`) | **`0/45 (0.0%)`** (`0.0%`, `0`) | `45/45` each (`100.0%`) |
| **Agent B (`Semantic Locators`)** | **100.0%** (`45/45`, `[92.1%, 100.0%]`) | **`45/45 (100.0%)`** | **`45/45 (100.0%)`** (`1.95s` / `1.95s`) | `30/45 (66.7%)` | **`30/45 (66.7%)`** (`100.0%`) | **`30/45 (66.7%)`** (**`100.0%`**, `82`) | `45/45` each (`100.0%`) |
| **Agent C (`Adaptive Learning`)** | **100.0%** (`45/45`, `[92.1%, 100.0%]`) | **`45/45 (100.0%)`** | **`45/45 (100.0%)`** (`1.95s` / `1.95s`) | `30/45 (66.7%)` | **`30/45 (66.7%)`** (`100.0%`) | **`30/45 (66.7%)`** (**`100.0%`**, `82`) | `45/45` each (`100.0%`) |

- **Why Agent A shows `36/45 (80.0%)` window moves:** On the `9` unmoved runs, `actual_window_geom` is empty because Agent A's blind menu clicks (`[35, 12]` -> `[55, 50]`) failed to open `mousepad` or `thunar` (`6` had a live Zenity popup intercepting the menu/dialog before launch completed; `3` missed under font/theme shifts), so no application window existed for `wmctrl -lG` to move. Whenever an application window existed (`36/36` on A, `45/45` on B, `45/45` on C), it was moved and logged via `wmctrl -lG`.
- **Every seeded delay (`100.0%`) and seeded Zenity popup (`30/30 = 100.0%` spawned)** occurred cleanly on real X11, and Agents B and C dismissed **`100.0%`** of spawned popups (`30/30` runs, `82` events each) while passing **`45/45`**.

---

## 4. Phase 4 Learning Experiment (`200` Hostile Runs, Paired Seeds)

Pre-registered Hypothesis 1 in [`docs/HYPOTHESES.md`](HYPOTHESES.md) tested Agent C (Learning ON from empty `results/experiment_knowledge.json`) against Control (Agent B, Learning OFF) across **5 rounds $\times$ 20 runs/round (`4` repeats $\times$ `5` GUI tasks: `edit_001`, `edit_002`, `edit_007`, `files_001`, `files_008`) = `200` total runs**:

| Round | Agent C Rate (`N=20`) | Agent C Steps | Agent C Time (s) | Active Items | Control Rate (`N=20`) | Control Steps | Control Time (s) |
|---|---|---|---|---|---|---|---|
| **Round 1** | **100.0%** (`20/20`) | `10.4` | `24.45` | `22` | `100.0%` (`20/20`) | `10.6` | `27.52` |
| **Round 2** | **100.0%** (`20/20`) | `11.8` | `37.46` | `22` | `100.0%` (`20/20`) | `11.5` | `37.48` |
| **Round 3** | **100.0%** (`20/20`) | `11.3` | `32.36` | `22` | `100.0%` (`20/20`) | `11.3` | `33.28` |
| **Round 4** | **100.0%** (`20/20`) | `11.7` | `36.14` | `22` | `100.0%` (`20/20`) | `11.8` | `39.30` |
| **Round 5** | **100.0%** (`20/20`) | `10.9` | `28.13` | `22` | `100.0%` (`20/20`) | `10.9` | `30.14` |

### Honest Outcome Against Pre-Registered Criteria
- **Success Gain (Rounds 4–5):** `+0.0 percentage points` (`100.0%` vs `100.0%`, below `>= +10.0 pts` threshold — Control left no accuracy headroom).
- **Execution Time Reduction (Rounds 4–5):** `32.13s` (Agent C) vs `34.72s` (Control) = **`+7.46%` speedup** (`+5.48%` across all 5 rounds, below the pre-registered `>= 15.0%` threshold).
- **Internal Behavior:** `StrategyBandit` did converge cleanly (`semantic_click` `0/3` -> `shortcut` `17/17` on `files_001` for `+25.98%` Rounds 4–5 speedup; `0/3` -> `17/17` on `edit_001` for `+12.01%` speedup), while `edit_002` (`+2.89%`), `edit_007` (`+1.92%`), and `files_008` (`-3.11%`) were dominated by AT-SPI / popup handling.
- **Official Reported Conclusion:** **No measurable learning effect under the pre-registered Hypothesis 1 criteria.**

---

## 5. Separate Hard-Condition Experiment: `severe` (Exploratory, Not Significant)

> Isolated post-fix stress tests (`results/severe_{a,b,c}/` at `N = 15` and `results/severe_n45/` at `N = 45`, excluded from main `v0.4.0` matrix and headline rates). Both comparisons (`p = 0.4828` at `N = 15` and `p = 0.4944` at `N = 45`, two-sided Fisher's exact test for B vs. C) are **exploratory, not significant (`p > 0.05`)**.

- **Perturbation spec (`severe`):** `3` GUI tasks (`edit_001`, `edit_002`, `files_001`), `3.0–5.0s` startup delay, **`100%` popup probability with `2` staggered Zenity popups**, small off-center window `500–600 x 360–440` at `(300..480, 150..260)`, `HighContrast`/`Greybird-dark`, font `Sans 9/12`.

### 5a. Initial Exploratory Slice (`N = 15` per Agent, Seed `42`, `results/severe_{a,b,c}/`)

| Agent (`N = 15` each) | Tasks (`3` $\times$ `5`) | Successes | Success Rate | 95% Wilson CI | Mean Steps | Mean Time (s) | Logged Window Moves | Logged Popups Dismissed | Mean Startup Delay |
|---|---|---|---|---|---|---|---|---|---|
| **Agent A (Scripted Replay)** | `edit_001, edit_002, files_001` | `0/15` | **0.0%** | `[0.0%, 20.4%]` | `16.2` | `20.51` | `7/15` *(8 never launched)* | `0` events | `4.22s` |
| **Agent B (Semantic Locators)** | `edit_001, edit_002, files_001` | `13/15` | **86.7%** | `[62.1%, 96.3%]` | `11.8` | `45.98` | `15/15` | `41` events | `4.22s` |
| **Agent C (Adaptive Learning)** | `edit_001, edit_002, files_001` | `15/15` | **100.0%** | `[79.6%, 100.0%]` | `11.7` | `47.11` | `15/15` | `41` events | `4.22s` |

- **B vs. C Fisher exact (two-sided, `13/15` vs `15/15`):** **`p = 0.4828`** (`p > 0.05`, not significant).

### 5b. Scaled `severe_n45` Experiment (`N = 45` per Agent, Seeds `42, 101, 2024`, `results/severe_n45/`)

| Agent (`N = 45` each) | Tasks (`3` $\times$ `3` seeds $\times$ `5`) | Successes | Success Rate | 95% Wilson CI | Mean Steps (`±std`) | Mean Time (s, `±std`) | Window Moved | Popups Spawned / Dismissed | Mean Seeded & Measured Delay |
|---|---|---|---|---|---|---|---|---|---|
| **Agent A (Scripted Replay)** | `edit_001, edit_002, files_001` | `0/45` | **0.0%** | `[0.0%, 7.9%]` | `16.0 ± 1.0` | `21.32 ± 2.30` | `28/45 (62.2%)` | `45/45` spawned / `0/45 (0`) | `4.23s` / `4.23s` |
| **Agent B (Semantic Locators)** | `edit_001, edit_002, files_001` | `45/45` | **100.0%** | `[92.1%, 100.0%]` | `11.7 ± 0.7` | `47.77 ± 4.02` | `45/45 (100.0%)` | `45/45` spawned / `45/45` (`122` events) | `4.23s` / `4.23s` |
| **Agent C (Adaptive Learning)** | `edit_001, edit_002, files_001` | `43/45` | **95.6%** | `[85.2%, 98.8%]` | `10.8 ± 2.0` | `49.66 ± 10.34` | `45/45 (100.0%)` | `45/45` spawned / `45/45` (`95` events) | `4.23s` / `4.23s` |

- **B vs. C Fisher exact (two-sided, `45/45` vs `43/45`):** **`p = 0.4944`** (`p > 0.05` — **exploratory, not significant**).
- **Honest interpretation:** At `N = 15`, Agent B missed `2` runs (`13/15`, `p = 0.4828`). When scaled to `N = 45` per agent across 3 seeds, **Agent B achieved `45/45 (100.0%)`** (`edit_001: 15/15`, `edit_002: 15/15`, `files_001: 15/15`) while **Agent C scored `43/45 (95.6%)`** (`files_001` hit `step_timeout` (`> 15s` step latency) twice during overlapped popup + AT-SPI Thunar scans at seeds `127` and `2109`, and remained slightly slower on average at `49.66s` vs `47.77s`). Neither dataset supports claiming Agent C outperforms Agent B (`p < 0.05` threshold not met).

---

## 6. Fairer Baseline Framing & Mechanism Ablations (`A+`, `A-rel`, `A-rel+`, `N = 45` each)

- **Why Agent A Is Intentionally Rigid:** `Agent A (Scripted Replay)` (`agent/baselines/scripted_replay.py`) replays hardcoded pixel clicks (`[35, 12]`, `[55, 50]`, `[250, 200]`), fixed `time.sleep` pauses, unparameterized filenames (`/root/notes.txt`, `/root/old.txt`, `/root/reports`), and zero popup handling. Therefore, `"Agent A 0.0% vs Agent B 100.0%"` isolates the benefit of **semantic UI locators, parameterization, and popup handling over blind pixel replay** — it does **not** establish superiority over well-engineered scripted automation tools (for example, keyboard-driven Playwright or accessibility-aware scripts).
- **Isolated Mechanism Ablations (`edit_001`, `edit_002`, `files_001` $\times$ `3` seeds `42, 101, 2024` $\times$ `5` repeats = `N = 45` hostile runs per variant):**
  - `Agent A+` (`results/ablation_a_plus/raw_a_plus_hostile.csv`): adds popup dismissal only (`verifier.check_and_dismiss_popups()`).
  - `Agent A-rel` (`results/ablation_a_rel/a_rel/raw_a_rel_hostile.csv`): shifts in-window coordinates relative to live `wmctrl -lG` geometry (no semantic locators, no popup dismissal, no suffix extraction).
  - `Agent A-rel+` (`results/ablation_a_rel/a_rel_plus/raw_a_rel_plus_hostile.csv`): `wmctrl -lG` relative coordinates **plus** popup dismissal (no semantic locators, no suffix extraction).
  - Reference comparison (`results/verify_hostile_logged/`): `Agent A` and `Agent B` on the identical `N = 45` slice with per-run telemetry.

| Variant (`hostile`, `N = 45`) | Window Launched / Moved | Popups Dismissed (`runs` / `events`) | Successes | Success Rate (`95% CI`) | Mean Steps | Mean Time (s) |
|---|---|---|---|---|---|---|
| **Agent A (`Fixed Coords`)** | `36/45 (80.0%)` | `0/45` (`0`) | `0/45` | **0.0%** (`[0.0%, 7.9%]`) | `15.9 ± 1.1` | `19.31 ± 2.02` |
| **Agent A+ (`Fixed + Popups`)** | *(pre-column run)* | **`30/45`** (`90` events) | `0/45` | **0.0%** (`[0.0%, 7.9%]`) | `18.7 ± 2.1` | `36.55 ± 11.41` |
| **Agent A-rel (`wmctrl Rel`)** | `35/45 (77.8%)` | `0/45` (`0`) | `0/45` | **0.0%** (`[0.0%, 7.9%]`) | `15.9 ± 1.2` | `18.78 ± 1.51` |
| **Agent A-rel+ (`wmctrl Rel + Popups`)** | `21/45 (46.7%)` | **`30/45`** (`90` events) | `0/45` | **0.0%** (`[0.0%, 7.9%]`) | `18.8 ± 2.1` | `36.53 ± 11.63` |
| **Agent B (`Semantic Locators`)** | `45/45 (100.0%)` | **`30/45`** (`82` events) | `45/45` | **100.0%** (`[92.1%, 100.0%]`) | `10.8 ± 1.5` | `35.93 ± 13.64` |

- **How Much of the `0% -> 100%` A-vs-B Gap Each Mechanism Explains:**
  1. **Displaced window (`A-rel`: `+0.0` pts):** Shifting in-window clicks via `wmctrl -lG` fired on `11/15` `edit_001` runs (`11/45` overall), yet left success at **`0/45 (0.0%)`**.
  2. **Popup dismissal (`A+` / `A-rel+`: `+0.0` pts):** Both variants cleared **`30/30 (100.0%)`** spawned Zenity popups (`90` events), yet `wmctrl -i -a` focus switches and waiting closed XFCE's `Applications` menu mid-launch and triggered `StuckDetector` (`36/45 = 80.0%` runs), lowering `A-rel+` app-launch rate to `21/45 (46.7%)` and leaving success at **`0/45 (0.0%)`**.
  3. **Prompt suffix extraction (`45/45 = 100.0%` mandatory gate):** All `45/45` hostile runs alter destination paths (`notes_059.txt`, `new_059.txt`, `reports_059`), imposing a **`0.0%`** pass ceiling on any fixed-string script without prompt parsing — even when clicks, windows, and popups work.
  4. **Launch method + timing resilience (`9/45` to `24/45` early failures before suffix check):** Launching via XFCE panel clicks (`[35, 12]` -> `[55, 50]`) with static pauses fails `20.0%` (`A`), `22.2%` (`A-rel`), and `53.3%` (`A-rel+`) before the target window opens.
  - **Bottom Line:** Under `hostile`, failure is conjunctive rather than additive: adding `wmctrl`-relative coordinates and popup dismissal closed **`0.0` percentage points** of the A-vs-B gap on this task suite (`A-rel` `0/45`, `A-rel+` `0/45` vs `B` `45/45`). Closing the gap requires **all four together**: suffix parsing, direct/wait-resilient launch, modal dismissal with state re-checks, and semantic UI targeting.
