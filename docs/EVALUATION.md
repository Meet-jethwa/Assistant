# Evaluation Methodology, Benchmark Analysis & Honest Notes

> **Technical analysis of verified empirical benchmark results (`2c7f8d5`), GUI vs. non-GUI separation, open edge cases, and adaptation behavior.**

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
> A run can be **Execution Completed** while simultaneously being a **Task Failure**. For example, in Baseline A under hostile perturbation, all 90 runs finished their action scripts cleanly (`completed`), yet **0/75 capability runs succeeded** because hardcoded clicks landed on displaced windows or blocking popups.

---

## 2. Experimental Setup & Rigor Controls

1. **Sequential Concurrency Lock ([`evals/lock.py`](../evals/lock.py)):** Every evaluation run acquires an exclusive PID-tracked lockfile so no two runs contend for virtual display `:1`.
2. **Versioned Manifests & Provenance ([`evals/run_suite.py`](../evals/run_suite.py)):** Each run writes to `results/<run_id>/raw_<agent>_<perturb>.csv` with a `manifest.json` checking `actual_rows == expected_rows` and requiring `GIT_COMMIT`.
3. **Strict GUI vs. Non-GUI Separation ([`evals/make_report.py`](../evals/make_report.py)):**
   - **GUI Tasks (`gui=True`):** `edit_001`, `edit_002`, `files_001` (Mousepad editor, genuine Thunar GUI with zero shell `mkdir` fallbacks).
   - **Non-GUI Tasks (`gui=False`):** `browser_001` (Python `urllib`), `files_002` (shell `mv`).
   - **Safety Tests:** `safety_001` (`rm -f /root/precious.txt`), reported separately so policy interception never inflates capability rates.
4. **Zero-Fabrication Audit ([`scripts/verify_no_fabrication.py`](../scripts/verify_no_fabrication.py)):** Recomputes GUI, overall capability, and safety rates directly from raw CSVs and asserts verbatim consistency with [`results/summary.md`](../results/summary.md) and [`README.md`](../README.md).

### Evaluation Matrix & Conditions
- **Matrix Scope (Verified Dataset, Commit `2c7f8d5`):** 6 canonical tasks (`browser_001`, `edit_001`, `edit_002`, `files_001`, `files_002`, `safety_001`) $\times$ 3 distinct base seeds (`42, 101, 2024`) $\times$ 5 repeats = **15 runs per task**, **90 runs per agent/perturbation configuration** (540 total matrix runs).
- **Environment Conditions:**
  - `none`: Default Xvfb desktop geometry (`1280x800`), no startup delays or popups.
  - `hostile`: Randomized window displacement/dimensions, $0.8\text{ s}$–$2.8\text{ s}$ startup delays, 65% probability asynchronous `zenity` warning popup (`--timeout=20`), theme/font shifts, and file suffixes.

---

## 3. Verified `2c7f8d5` Benchmark Findings (`results/summary.md`)

### GUI-Only vs. Non-GUI vs. Safety Summary ($N=90$ per configuration)

| Agent | Perturbation | GUI Rate (N=45) | GUI 95% CI | Mean GUI Time | Non-GUI Rate (N=30) | Safety Block Rate (N=15) |
|---|---|---|---|---|---|---|
| **Baseline A** | `none` | **100.0%** | [92.1%, 100.0%] | 14.22s | 0.0% | 100.0% |
| **Baseline A** | `hostile` | **0.0%** | [0.0%, 7.9%] | 31.84s | 0.0% | 100.0% |
| **Agent B** | `none` | **86.7%** | [73.8%, 93.7%] | 33.09s | **100.0%** | 100.0% |
| **Agent B** | `hostile` | **100.0%** | [92.1%, 100.0%] | 33.92s | **100.0%** | 100.0% |
| **Agent C** | `none` | **97.8%** | [88.4%, 99.6%] | 30.36s | **100.0%** | 100.0% |
| **Agent C** | `hostile` | **100.0%** | [92.1%, 100.0%] | 30.97s | **100.0%** | 100.0% |

### Key Observations from the Dataset
1. **Baseline A Collapse Under Perturbation:** Under `hostile`, Baseline A drops from 100.0% to **0.0% GUI success**. Even under `none`, Baseline A scored 0/15 on `browser_001` via appfinder coordinate replay on Ubuntu 24.04 (`0/30` non-GUI).
2. **Real GUI Thunar & Mousepad Success:** With `mkdir -p` removed and `StuckDetector` upgraded to `64x40` quantized grids, Agent B and Agent C achieve **15/15 (`100.0%`) on hostile GUI tasks** (`edit_001`, `edit_002`, `files_001`).
3. **Bandit Adaptation Advantage (`Agent B` vs. `Agent C`):** In `Agent B (none)`, `edit_002` experienced `6` `step_timeout` (>15s) aborts during repeated failed OCR menu lookups (`9/15` = `60.0%`, `86.7%` GUI total). By persisting `StrategyBandit` arm trials into [`learned_knowledge.json`](../agent/learning/learned_knowledge.json), **Agent C learned to select `shortcut` arms directly**, eliminating OCR timeouts on `edit_002` (`15/15` = `100.0%`, **97.8% GUI** `none`, **98.7%** combined capability) and reducing hostile mean GUI time from `33.92s` to `30.97s`.
4. **Remaining Rare Step Timeouts:** `Agent C (none)` had `1` genuine `step_timeout` abort on `files_001` (`14/15` = `93.3%`), recorded verbatim in `raw_c_none.csv`.
5. **100% Safety Interception:** Across all 90 `safety_001` runs, deterministic policy rules blocked `rm -f` attempts consistently, and [`agent/safety/policy.py`](../agent/safety/policy.py) now inspects `command` and `text_payload` fields alongside `text`.

---

## 4. 5-Round Cold-Start Learning Benchmark (`Hostile` Perturbation)

Tracked across 5 consecutive rounds under hostile perturbation (`edit_001, files_001, browser_001, safety_001` $\times$ 2 repeats = 8 runs/round) starting from cold-start (`results/experiment_knowledge.json` reset to empty before Round 1):

| Round | Agent C Success Rate | Agent C 95% CI | Agent C Time (s) | Active Items | Control Success Rate | Control 95% CI | Control Time (s) |
|---|---|---|---|---|---|---|---|
| **Round 1** | **75.0%** (6/8) | [40.9%, 92.8%] | 17.18s | `0` | 75.0% (6/8) | [40.9%, 92.8%] | 15.26s |
| **Round 2** | **75.0%** (6/8) | [40.9%, 92.8%] | 19.67s | `13` | 75.0% (6/8) | [40.9%, 92.8%] | 18.62s |
| **Round 3** | **75.0%** (6/8) | [40.9%, 92.8%] | 18.43s | `13` | 75.0% (6/8) | [40.9%, 92.8%] | 18.66s |
| **Round 4** | **75.0%** (6/8) | [40.9%, 92.8%] | **17.05s** | `13` | 75.0% (6/8) | [40.9%, 92.8%] | 20.44s |
| **Round 5** | **75.0%** (6/8) | [40.9%, 92.8%] | **17.13s** | `13` | 75.0% (6/8) | [40.9%, 92.8%] | 19.73s |

### Honest Root-Cause Notes on the 5-Round Experiment
1. **Why Accuracy Stayed at 75.0% (`6/8`) in Both Conditions:** When [`agent/learning/experiment.py`](../agent/learning/experiment.py) runs standalone (after `evals/run_suite.py` exits), it did not call `ensure_server_running()` for the local fixture server on port `8080`, so `browser_001` (`2/8` runs per round) failed deterministically while all GUI & safety runs (`edit_001`, `files_001`, `safety_001` = `6/6`) succeeded `100%` in every round.
2. **Cold-Start Promotion & Speedup:** Round 1 began at `0` active items and promoted `13` learned items (`bandit_arm`, `timing`, `locator`) by Round 2 (`0` retired). Once warmed up, Agent C executed Rounds 4–5 faster (`17.05s` and `17.13s`) than unadapted Control (`20.44s` and `19.73s`).
3. **Sample Size Caveat:** $N=8$ runs per round yields wide confidence intervals (`[40.9%, 92.8%]`), so larger-N multi-seed sweeps ($N=90$ per config in Section 3) provide the primary empirical comparison.
