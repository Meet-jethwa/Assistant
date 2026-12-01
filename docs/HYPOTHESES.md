# Pre-Registered Empirical Hypotheses (`docs/HYPOTHESES.md`)

> Written and committed to git **before** executing the Phase 4 learning experiment and Phase 5 `v0.4.0` full matrix rerun.
> Results will be reported verbatim against these thresholds without post-hoc modification.

---

## Hypothesis 1 — Phase 4 Learning Experiment (Cold-Start Adaptation)

**Pre-registered prior to running `agent/learning/experiment.py`:**

- **Design:** 5 consecutive rounds under **`hostile`** perturbation, starting from an empty cold-start `KnowledgeStore` (`results/experiment_knowledge.json` unlinked before Round 1).
- **Tasks (`5` GUI tasks with semantic multi-arm or AT-SPI menu locators):** `edit_001`, `edit_002`, `edit_007`, `files_001`, `files_008`
- **Sample Size:** `4` repeats per task per round = **`20` runs per round** per condition (`100` Learning ON runs + `100` Control OFF runs = **`200` total runs**).
- **Seeds:** Deterministic paired seeds (`base_seed = 1000 * r + 42`, `actual_seed = base_seed + rep * 17` for `r in 1..5`, `rep in 1..4`) shared identically between Agent C (Learning ON) and Control (Agent B, Learning OFF).
- **Why multi-arm choices matter here:** In `edit_001`, `edit_002`, `edit_007`, and `files_001`, the resolver's first arm (`"semantic_click"`) searches AT-SPI/OCR for menu items inside collapsed GTK `File` menus, while `"shortcut"` executes a direct keyboard chord (`ctrl+s`, `ctrl+shift+s`, `ctrl+shift+n`). `files_008` has no shortcut fallback and exercises AT-SPI `LocatorMemory` directly (`File` -> `Create Folder...`).
- **Pre-registered Decision Threshold:**
  Learning demonstrates a measurable positive effect if **either**:
  1. Agent C (Learning ON) success rate exceeds Control (Learning OFF) by **at least +10.0 percentage points** averaged across **Rounds 4–5**, **OR**
  2. Agent C mean execution time drops by **at least 15.0%** relative to Control averaged across **Rounds 4–5** without lowering success rate.
- **Null / Negative Criterion:** If neither threshold is met (or Control performs as well or better), the experiment must be reported honestly in `README.md` and `results/summary.md` as showing **no measurable learning effect** under the pre-registered criteria.

### Hypothesis 1 — Measured Outcome (`b8a86c6`, 200 Runs)

- **Raw CSVs:** `results/by_round.csv`, `results/control_by_round.csv`, `results/experiment_learning_runs.csv`, `results/experiment_control_runs.csv`, `results/experiment_knowledge.json`
- **Success Rate (Rounds 1–5):**
  - Agent C (Learning ON): `20/20 (100.0%)` in all 5 rounds (`100/100` total; 95% CI `[83.89%, 100.0%]` per round).
  - Control (Agent B, Learning OFF): `20/20 (100.0%)` in all 5 rounds (`100/100` total; 95% CI `[83.89%, 100.0%]` per round).
  - **Accuracy difference in Rounds 4–5:** `+0.0 percentage points` (threshold `>= +10.0 pts`: **not met**, because Control already achieved `100.0%` via fallback resolvers).
- **Execution Time (Rounds 4–5 combined):**
  - Agent C mean time: `32.13s` (`36.14s` R4, `28.13s` R5; `11.28` mean steps).
  - Control mean time: `34.72s` (`39.30s` R4, `30.14s` R5; `11.35` mean steps).
  - **Runtime speedup in Rounds 4–5:** `+7.46%` (`+5.48%` across all 5 rounds: `31.71s` vs `33.55s`) (threshold `>= 15.0%` reduction: **not met**).
- **Internal Mechanism Observation:** `StrategyBandit` did converge cleanly (`semantic_click` failed `0/3`, `0/4`, `0/3` on collapsed GTK menus so `shortcut` won `17/17`, `36/36`, `17/17`), speeding up `files_001` by `+25.98%` (`22.15s` vs `29.92s`) and `edit_001` by `+12.01%` (`30.34s` vs `34.49s`) in Rounds 4–5, while `edit_002` (`+2.89%`), `edit_007` (`+1.92%`), and `files_008` (`-3.11%`) were dominated by AT-SPI / popup waits.
- **Verdict:** **No measurable learning effect under the pre-registered Hypothesis 1 criteria** (`+0.0` pts accuracy gain; `+7.46%` Rounds 4–5 speedup < `15.0%`). Reported verbatim in `README.md` and `results/summary.md`.

---

## Hypothesis 2 — Phase 5 Main Hostile-Perturbation Benchmark (`v0.4.0`)

**Pre-registered prior to tagging `v0.4.0` and running `scripts/run_matrix.py`:**

- **Statement:** Under **`hostile`** environment perturbation (randomized window movement/resizing, `0.8–2.8s` launch delay, `65%` asynchronous Zenity popups, theme/font changes, file suffixes), semantic agents **B** and **C** will substantially outperform fixed-coordinate **Baseline A** on real desktop GUI tasks (`gui = True`), where Baseline A collapses due to displaced window coordinates and un-dismissed modal popups.
- **Tasks (`9` canonical matrix tasks):**
  - **GUI Headline (`7` tasks, `gui = True`):** `edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008`
  - **Non-GUI Separate (`2` tasks, `gui = False`):** `browser_001`, `files_003`
  - **Policy Unit Tests (separate from matrix):** `evals/run_safety_suite.py` (`16` assertions) + `tests/test_policy.py`
- **Sample Size & Seeds:** `3` base seeds (`42, 101, 2024`) $\times$ `5` repeats = **`15` runs per task** (`105` GUI runs + `30` Non-GUI runs = **`135` runs per configuration** across `6` sequential configurations `A/B/C x none/hostile` = **`810` matrix runs** under `eval_lock`).
- **Pre-registered Success Criteria:**
  1. Under `hostile`, Agent B and Agent C achieve **>= 85.0% GUI success rate** while Baseline A falls **<= 20.0% GUI success rate**.
  2. Under `none`, all agents avoid `step_timeout` races on `edit_002` and `files_001` (>= 95% pass rate after Phase 2 fixes).

### Hypothesis 2 — Measured Outcome (`v0.4.0`, Commit `1698880`, 810 Matrix Runs)

- **GUI-Only Headline (`7` GUI tasks $\times$ `15` repeats = `105` runs per config = `630` GUI runs):**
  - `Baseline A (none)`: **`100.0%` (`105/105`)**, 95% CI `[96.5%, 100.0%]`, mean steps `17.7`, mean time `15.02s`
  - `Baseline A (hostile)`: **`0.0%` (`0/105`)**, 95% CI `[0.0%, 3.5%]`, mean steps `18.6`, mean time `22.41s` (**<= 20.0% criterion met**)
  - `Agent B (none)`: **`100.0%` (`105/105`)**, 95% CI `[96.5%, 100.0%]`, mean steps `10.6`, mean time `18.48s`
  - `Agent B (hostile)`: **`100.0%` (`105/105`)**, 95% CI `[96.5%, 100.0%]`, mean steps `12.4`, mean time `33.35s` (**>= 85.0% criterion met**)
  - `Agent C (none)`: **`100.0%` (`105/105`)**, 95% CI `[96.5%, 100.0%]`, mean steps `10.6`, mean time `19.07s`
  - `Agent C (hostile)`: **`100.0%` (`105/105`)**, 95% CI `[96.5%, 100.0%]`, mean steps `12.4`, mean time `38.29s` (**>= 85.0% criterion met**)
- **Non-GUI Separate (`2` tasks $\times$ `15` = `30` runs/config):** `A (none)` `60.0%` (`browser_001` `3/15`, `files_003` `15/15`), `A (hostile)` `0.0%`, `B (none/hostile)` and `C (none/hostile)` `100.0%`.
- **Policy Unit Tests (Separate):** `16/16 (100.0%)` assertions passed (`results/policy_unit_tests.json`).
- **Step-Timeout Criterion:** `0` `step_timeout` stops across all `810` runs (`edit_002` and `files_001` passed `15/15` under `none` and `hostile` for B and C). Note that `Agent C (hostile)` averaged `38.29s` vs `Agent B (hostile)` `33.35s` because `TimingCalibrator` computed `1.6s–3.2s` p90+buffer wait ceilings from full-step wall times, increasing wait durations on `wait` steps.
- **Verdict:** **Hypothesis 2 confirmed cleanly** (`+100.0` percentage-point GUI advantage under hostile perturbation, `100.0%` vs `0.0%`), with zero `step_timeout` failures.
