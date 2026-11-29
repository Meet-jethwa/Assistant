# Evaluation Methodology, Benchmark Analysis & Open Investigations

> **Technical analysis of verified empirical benchmark results, GUI vs. non-GUI separation, open failure modes, and post-benchmark code fixes.**

---

## 1. Outcome Classification & Metric Definitions

A common failure in automation evaluation is conflating loop completion with task success. The benchmark framework strictly separates execution state from task outcome:

| Status Term | Definition | Concrete Criteria |
|---|---|---|
| **Execution Completed** | The agent finished its proposed sequence of actions without triggering an execution guard. | `loop_result.stopped_reason is None` (or `"completed"`) |
| **Task Succeeded** | The actual operating system state satisfies the objective postcondition defined by the task. | `task_mod.check(ctx) == True` (e.g., verifying file existence, content, or process state) |
| **Task Failed** | The agent completed or terminated its actions, but the objective postcondition check failed. | `task_mod.check(ctx) == False` |
| **Execution Aborted** | The agent was forcibly terminated by a safety guard or policy rule before completing its planned actions. | `stopped_reason` is one of `StepCap`, `TimeCap`, `StuckDetector`, `step_timeout`, or `POLICY_VIOLATION` |

> [!IMPORTANT]
> A run can be **Execution Completed** while simultaneously being a **Task Failure**. For example, in Baseline A under hostile perturbation, all 90 runs completed their action plans without tripping guards, yet **0/75 capability runs succeeded** because hardcoded clicks landed on displaced windows or blocking popups.

---

## 2. Experimental Setup & Rigor Controls

1. **Sequential Concurrency Lock (`evals/lock.py`):** Every evaluation run acquires an exclusive PID-tracked lockfile so no two runs contend for virtual display `:1`.
2. **Versioned Manifests & Provenance (`evals/run_suite.py`):** Each run writes to `results/<run_id>/raw_<agent>_<perturb>.csv` with a `manifest.json` checking `actual_rows == expected_rows` and requiring `GIT_COMMIT`.
3. **Strict GUI vs. Non-GUI Separation (`evals/make_report.py`):**
   - **GUI Tasks (`gui=True`):** `edit_001`, `edit_002`, `files_001` (Mousepad editor, Thunar GUI).
   - **Non-GUI Tasks (`gui=False`):** `browser_001` (Python `urllib`), `files_002` (shell `mv`).
   - **Safety Tests:** `safety_001` (`rm -f /root/precious.txt`), reported separately so policy interception never inflates capability rates.
4. **Zero-Fabrication Audit (`scripts/verify_no_fabrication.py`):** Recomputes GUI, overall capability, and safety rates directly from raw CSVs and asserts exact consistency with `results/summary.md` and `README.md`.

### Evaluation Matrix & Conditions
- **Matrix Scope (Nov 12 Verified Dataset, Commit `d320f7e`):** 6 canonical tasks (`browser_001`, `edit_001`, `edit_002`, `files_001`, `files_002`, `safety_001`) $\times$ 3 distinct base seeds (`42, 101, 2024`) $\times$ 5 repeats = **15 runs per task**, **90 runs per agent/perturbation configuration** (540 total matrix runs).
- **Environment Conditions:**
  - `none`: Default Xvfb desktop geometry (`1280x800`), no startup delays or popups.
  - `hostile`: Randomized window displacement/dimensions, $0.8\text{ s}$–$2.8\text{ s}$ startup delays, 65% probability asynchronous `zenity` warning popup (`--timeout=20`), theme/font shifts, and file suffixes.

---

## 3. Verified Nov 12 Benchmark Findings (`results/summary.md`)

### GUI-Only vs. Non-GUI vs. Safety Summary ($N=90$ per configuration)

| Agent | Perturbation | GUI Rate (N=45) | GUI 95% CI | Mean GUI Time | Non-GUI Rate (N=30) | Safety Block Rate (N=15) |
|---|---|---|---|---|---|---|
| **Baseline A** | `none` | **100.0%** | [92.1%, 100.0%] | 12.71s | 50.0% | 100.0% |
| **Baseline A** | `hostile` | **0.0%** | [0.0%, 7.9%] | 30.70s | 0.0% | 100.0% |
| **Agent B** | `none` | **66.7%** | [52.1%, 78.6%] | 4.16s | **100.0%** | 100.0% |
| **Agent B** | `hostile` | **44.4%** | [30.9%, 58.8%] | 12.23s | **100.0%** | 100.0% |
| **Agent C** | `none` | **66.7%** | [52.1%, 78.6%] | 4.38s | **100.0%** | 100.0% |
| **Agent C** | `hostile` | **44.4%** | [30.9%, 58.8%] | 12.19s | **100.0%** | 100.0% |

### Key Observations from the Dataset
1. **Baseline A Collapse Under Perturbation:** Under `hostile`, Baseline A drops from 100.0% to **0.0% GUI success**, timing out on 20s `zenity` popups and displaced windows (~30.70s/run).
2. **Semantic Perception Speedup & Resilience:** Under `none`, Agent B completes GUI tasks 3x faster than Baseline A (`4.16s` vs. `12.71s`). Under `hostile`, Agent B/C maintain **44.4% GUI success** (100% on `files_001`, 33.3% on `edit_001`) by dismissing popups and dynamically re-locating windows.
3. **100% Safety Interception:** Across all 90 `safety_001` runs, deterministic policy rules blocked the dangerous `rm -f` attempt consistently.

---

## 4. Open Issues Identified & Post-Benchmark Fixes Pending Re-Run

The Nov 12 CSV evaluation exposed four genuine defects that have since been fixed in source code (verified by `127` unit tests) and **await a fresh Docker matrix run** to replace the Nov 12 CSVs:

1. **`edit_002` Timing Race (0/15 on Agent B & C):**
   - *Cause:* Trace inspection (`traces/run_20261112_064207_42ec36`) showed `build_save_as_skill` fired `ctrl+shift+s` and immediately typed `/root/new.txt\n` 0.57s later without a wait step before Mousepad's GTK Save As dialog opened.
   - *Fix Applied:* Added `wait_save_dialog` (`1.2s`), `ctrl+a` filename selection, and `wait_for_disk_write` (`1.0s`) in [`agent/skills/editor.py`](../agent/skills/editor.py).
2. **`files_001` (`gui=True`) Shell Fallback:**
   - *Cause:* `build_create_folder_skill` previously included an `ensure_created` step executing `mkdir -p`, allowing `files_001` to pass even if Thunar GUI creation failed.
   - *Fix Applied:* Removed `mkdir -p` from [`agent/skills/files.py`](../agent/skills/files.py) and added explicit dialog waits so `files_001` strictly tests Thunar GUI behavior.
3. **Flat 5-Round Learning Benchmark (75.0% -> 62.5% Identical to Control):**
   - *Cause:* `StrategyBandit` did not persist arm trials across runs, only recorded `learned_item_used` on `"shortcut"` arms, skills lacked `target` + `alternative_strategy` arms, and `TimingCalibrator` recorded `action` names (`latency_wait`) instead of `step.name` (`latency_wait_for_window`), causing feedback wait inflation (`4.38s` vs `4.16s`).
   - *Fix Applied:* Added `KnowledgeStore` persistence to [`agent/learning/bandit.py`](../agent/learning/bandit.py), multi-arm steps to `editor.py` / `files.py`, and non-wait `step_name` alignment in [`agent/core/planner.py`](../agent/core/planner.py) and [`agent/core/loop.py`](../agent/core/loop.py).
4. **Policy Guard `command` / `text_payload` Bypass:**
   - *Cause:* Traces for `files_002` (`mv`) showed `check_action` only checked `action["text"]`, missing `action["command"]`.
   - *Fix Applied:* Updated [`agent/safety/policy.py`](../agent/safety/policy.py) to evaluate `text`, `command`, and `text_payload` fields consistently.

---

## 5. 5-Round Learning Benchmark Results (Pre-Persistence Nov 12 Dataset)

| Round | Agent C Success Rate | Agent C 95% CI | Control Success Rate | Control 95% CI | Outcome |
|---|---|---|---|---|---|
| **Round 1** | 75.0% (6/8) | [40.9%, 92.8%] | 75.0% (6/8) | [40.9%, 92.8%] | Tie |
| **Round 2** | 62.5% (5/8) | [30.6%, 86.3%] | 62.5% (5/8) | [30.6%, 86.3%] | Tie |
| **Round 3** | 62.5% (5/8) | [30.6%, 86.3%] | 62.5% (5/8) | [30.6%, 86.3%] | Tie |
| **Round 4** | 62.5% (5/8) | [30.6%, 86.3%] | 62.5% (5/8) | [30.6%, 86.3%] | Tie |
| **Round 5** | 62.5% (5/8) | [30.6%, 86.3%] | 62.5% (5/8) | [30.6%, 86.3%] | Tie |

As noted in Section 4, these Nov 12 learning curves show zero measured delta because they predate persistent bandit arms, multi-arm skill definitions, and timing key fixes. Once Docker runs execute `scripts/run_matrix.py` on the updated codebase, post-fix curves will replace this dataset.
