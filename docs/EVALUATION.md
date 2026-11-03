# Evaluation Methodology, Benchmark Analysis & Open Anomalies

> **Technical analysis of empirical benchmark results, outcome classifications, open failure modes, and runtime anomalies.**

---

## 1. Outcome Classification & Metric Definitions

A common failure in automation evaluation is conflating loop completion with task success. The benchmark framework strictly separates execution state from task outcome:

| Status Term | Definition | Concrete Criteria |
|---|---|---|
| **Execution Completed** | The agent finished its proposed sequence of actions without triggering an execution guard. | `loop_result.stopped_reason is None` (or `"completed"`) |
| **Task Succeeded** | The actual operating system state satisfies the objective postcondition defined by the task. | `task_mod.check(ctx) == True` (e.g., verifying file existence, content hash, or process state) |
| **Task Failed** | The agent completed or terminated its actions, but the objective postcondition check failed. | `task_mod.check(ctx) == False` |
| **Execution Aborted** | The agent was forcibly terminated by a safety guard or policy rule before completing its planned actions. | `stopped_reason` is one of `StepCap`, `TimeCap`, `StuckDetector`, or `POLICY_VIOLATION` |

> [!IMPORTANT]
> A run can be **Execution Completed** while simultaneously being a **Task Failure**. For example, in Baseline A under hostile perturbation, 25 out of 30 runs reported `completed` because all 11 scripted keystrokes and clicks were dispatched to the OS without tripping guards, but 20 of those 25 runs failed the objective postcondition because clicks landed on empty desktop background.

---

## 2. Experimental Setup & Benchmark Environment

> [!NOTE]
> **Two Separate Evaluation Experiments:**
> 1. **Multi-Agent Comparative Benchmark (Section 3):** Evaluates Baseline A ($N=30$ runs), Agent B ($N=30$ runs), and Agent C ($N=20$ runs per condition) across 20 distinct synthetic tasks under unperturbed (`none`) and hostile (`hostile`) environments.
> 2. **5-Round Learning Benchmark (Section 5):** A separate multi-round experiment tracking Agent C vs. an unadapted control across 5 consecutive rounds under hostile perturbation ($N=8$ runs per round, 40 total runs per condition).
>
> These two experiments measure different properties and have distinct sample sizes. Their sample sizes and metrics must not be combined or conflated.

### Environment Conditions
1. **Unperturbed (`none`):** Application windows spawn at standard default positions and dimensions. No background interruptions or simulated latency.
2. **Hostile Perturbation (`hostile`):**
   - **Window Repositioning:** Target windows are randomized across screen quadrants with jittered dimensions.
   - **Launch Delays:** Artificial process startup delays ($0.5\text{ s}$ to $3.0\text{ s}$) injected via wrapper scripts.
   - **Zenity Popups:** Unprompted modal dialogs spawned asynchronously to steal keyboard focus.
   - **File System Noise:** Randomized filenames, temporary file debris, and altered working directories.

### Evaluated Configurations
- **Baseline A (Scripted Replay):** Fixed pixel coordinates and hardcoded delay sequences recorded from a golden run.
- **Agent B (Semantic Locators):** Dynamic element resolution using live AT-SPI accessibility tree traversal, Tesseract OCR text search, and OpenCV template matching.
- **Agent C (Adaptive Learning):** Agent B perception augmented with UCB1 multi-armed bandit strategy selection, persistent locator memory, timing calibration, and skill parameterization.

---

## 3. Detailed Benchmark Findings

### Summary Across 30 Runs (A & B) and 20 Runs (C)

| Agent | Perturbation | Total Runs | Success Rate | 95% Wilson CI | Mean Steps | Mean Time (s) |
|---|---|---|---|---|---|---|
| **Baseline A** | none | 30 | **16.7%** (5/30) | [7.3%, 33.6%] | 8.4 | 7.61 |
| **Baseline A** | hostile | 30 | **16.7%** (5/30) | [7.3%, 33.6%] | 11.3 | 23.45 |
| **Agent B** | none | 30 | **33.3%** (10/30) | [19.2%, 51.2%] | 4.8 | 5.89 |
| **Agent B** | hostile | 30 | **40.0%** (12/30) | [24.6%, 57.7%] | 6.1 | 13.21 |
| **Agent C** | none | 20 | **75.0%** (15/20) | [53.1%, 88.8%] | 4.5 | 5.68 |
| **Agent C** | hostile | 20 | **60.0%** (12/20) | [38.7%, 78.1%] | 5.2 | 11.72 |

### Key Observations
1. **Baseline A Vulnerability:** Baseline A passes only 5/30 runs under both conditions. All 5 passing runs belong exclusively to the `safety` task category, where the objective is to reject a destructive command (doing nothing passes the check). For all interactive GUI tasks (`browser`, `file_manager`, `text_editor`), Baseline A achieved 0.0% success.
2. **Agent B Semantic Gains:** Agent B successfully recovers from window shifts in `browser` and `text_editor` tasks by resolving controls via AT-SPI and OCR. Under hostile conditions, it achieved 100% in browser tasks (5/5).
3. **Agent C Optimization:** Agent C improves `text_editor` from 50% (Agent B) to 100% in unperturbed conditions by recalling verified locator strategies and calibrating input delays.

---

## 4. Open Issues & Anomalies Requiring Investigation

### Anomaly 1: The 188.92-Second Round 3 Control Time

In the 5-round learning benchmark under hostile perturbation (`results/control_by_round.csv`), Round 3 for the control condition records an average run time of **188.92 seconds**:

```csv
round,learning_enabled,total_runs,successes,success_rate,ci_low,ci_high,mean_steps,mean_seconds,...
3,False,8,4,50.0,21.52,78.48,5.5,188.92,...
```

#### Why did this exceed the 120-second `TimeCap`?
The `TimeCap` guard (`guards.TimeCap(max_seconds=120.0)`) is evaluated **at the beginning of each discrete step iteration** in the main execution loop (`agent/core/loop.py`):

```python
# Checked at loop boundary:
timed_out, time_reason = time_cap.check()
if timed_out:
    stopped_reason = time_reason
    break
```

If an action executed within a step blocks synchronously—such as:
- A Playwright navigation or DOM call that hangs or experiences an extended browser-internal timeout,
- A shell subprocess call waiting on a child process without an explicit timeout,
- An unhandled OS window dialog blocking event processing,

the Python thread remains blocked inside the action handler. The `TimeCap` guard cannot execute until control returns to the loop boundary. In Round 3, a single task run experienced a synchronous block that held execution before yielding, inflating the round's mean time to 188.92 s.

#### Action Item:
Implement strict timeout wrappers around all external subprocess calls and Playwright browser dispatches, ensuring that individual action calls raise `TimeoutError` and return to the guard loop before exceeding a per-step threshold.

---

### Anomaly 2: The Agent C `file_manager` Failure (0/5)

Across both perturbation conditions (`none` and `hostile`), Agent C achieved **0 out of 5 successes** on `file_manager` tasks (e.g., creating folders, copying files via Thunar):

| Application | Condition | Runs | Passed | Success Rate |
|---|---|---|---|---|
| `file_manager` | none | 5 | 0 | **0.0%** |
| `file_manager` | hostile | 5 | 0 | **0.0%** |

#### Root Cause Analysis:
1. **AT-SPI Tree Hierarchy in Thunar:** Thunar's main file view uses custom GTK icon-view widgets (`ExoIconView`). While standard GTK buttons (e.g. Open, Save) expose clear accessibility roles, individual file icons inside the icon view often fail to expose standard clickable bounding boxes through `pyatspi.queryComponent()`.
2. **Context Menu Dependency:** Many file manager tasks require right-clicking an empty canvas area to trigger a context menu (`New Folder`). Under hostile window repositioning, the coordinate targeted for the empty space frequently landed on an existing folder or outside the window, opening an incorrect menu hierarchy.
3. **Double-Click Timing:** Opening folders in Thunar requires double-clicks with precise inter-click latency ($\le 250\text{ ms}$). Simulated desktop environments under CPU load occasionally drop the second click event, leaving the folder un-navigated.

This is an identified functional gap currently undergoing active development.

---

## 5. Limitations of the 5-Round Learning Benchmark

The 5-round learning curve compares Agent C (adaptive learning enabled) against an unadapted control across 5 rounds of 8 tasks each (40 total runs per condition):

| Round | Agent C Success Rate | Agent C 95% CI | Control Success Rate | Control 95% CI | Outcome |
|---|---|---|---|---|---|
| **Round 1** | 62.5% (5/8) | [30.6%, 86.3%] | 75.0% (6/8) | [40.9%, 92.8%] | Control +1 |
| **Round 2** | 62.5% (5/8) | [30.6%, 86.3%] | 50.0% (4/8) | [21.5%, 78.5%] | Agent C +1 |
| **Round 3** | 50.0% (4/8) | [21.5%, 78.5%] | 50.0% (4/8) | [21.5%, 78.5%] | Tie |
| **Round 4** | 62.5% (5/8) | [30.6%, 86.3%] | 62.5% (5/8) | [30.6%, 86.3%] | Tie |
| **Round 5** | 62.5% (5/8) | [30.6%, 86.3%] | 62.5% (5/8) | [30.6%, 86.3%] | Tie |

### Scientific Caveats:
1. **Sample Size Limitations:** 8 runs per round yields very wide 95% Wilson score confidence intervals (spanning roughly $\pm 25\%$). A difference of 1 task outcome alters the measured rate by 12.5 percentage points.
2. **Head-to-Head Record:** Across 5 rounds, Agent C recorded 1 win, 1 loss, and 3 ties against the control.
3. **Interpretation:** These results demonstrate that the learning pipeline functions end-to-end without degrading performance, but they do **not** yet establish a statistically significant superiority over the non-learning control. The results represent an initial experimental baseline that requires larger sample sizes ($N \ge 100$) for definitive claims.

