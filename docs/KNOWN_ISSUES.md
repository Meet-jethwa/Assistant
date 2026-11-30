# Known Issues & Root-Cause Investigations

Verified root causes for failures observed in prior benchmarks and remaining architectural limitations.

---

## 1. Baseline A `files_002` — 0/15 under `none` perturbation (`2c7f8d5`, **Fixed in Phase 2**)

- **Symptom:** Baseline A scored **0/15 (0.0%)** on `files_002` (`Move /root/a.txt into the folder /root/reports/.`) even under `none` perturbation.
- **Root Cause:** Inspecting `traces/run_20261129_171450_800a63` (`step_5.json` .. `step_14.json`) confirmed that `ScriptedReplayAgent.decide_next_action()` checked `files_001` (`"reports" in task_lower and "folder" in task_lower`) *before* `files_002`, and evaluated prompt keywords in the same `elif` condition as `t_id.startswith(...)`. Because the `files_002` prompt contains both `"reports"` and `"folder"`, every `A files_002` run launched `thunar /root` and tried to create a `reports` folder instead of running `mv /root/a.txt /root/reports/a.txt`.
- **Fix Applied:** Refactored `agent/baselines/scripted_replay.py` so explicit `task_id` matching (`_build_script_by_id`) runs *before* any prompt keyword inference, reordered `_infer_task_id_from_prompt()` so specific `move` patterns execute before folder creation, and added a full 20-task routing test suite in `tests/test_phase2_fixes.py`.

---

## 2. Agent B `edit_002` — 9/15 under `none` vs 15/15 under `hostile` (`2c7f8d5`, **Fixed in Phase 2**)

- **Symptom:** In the `2c7f8d5` matrix (`results/raw_b_none.csv`), Agent B passed **9/15 (60.0%)** on `edit_002` with **6 `step_timeout` (>15s) aborts** at steps 2–3 under `none`, yet passed **15/15 (100.0%)** under `hostile` (`33–40s` total).
- **Root Cause (Two Competing Desktop/Harness Bugs):**
  1. **Zombie `Thunar --daemon` windows survived between runs:** Inspecting `traces/run_20261129_181013_8c5795/step_2_som.png` and `traces/run_20261129_180714_ce7b7d/step_6_som.png` showed multiple lingering `root - Thunar` windows on screen during `B edit_002`. In XFCE4, `Thunar --daemon` runs with an uppercase `T`, so `pkill -9 -f thunar` (case-sensitive) left the daemon alive while killing lowercase processes (or risking killing test runners whose argv contained `"thunar"`). Those stale `Thunar` windows filled all **120 nodes** of `get_ui_tree()`'s global element cap, completely starving `Mousepad` (`0` Mousepad elements captured in `step_6_som.png`).
  2. **Uncached double AT-SPI walks right after app launch:** `verifier.check_and_dismiss_popups()` called `perception.get_ui_tree(use_cache=False)` unconditionally on *every* step (including plain `wait` steps like `step_2`), forcing a second full synchronous D-Bus walk right after `mousepad` launched (`0.3s` sleep under `none` vs `1.5s` accidental delay from 4x `wmctrl` geometry calls under `hostile`). Together with Tesseract OCR fallbacks on `trigger_save_as`, step wall-clock durations spiked to `15.9s–30.8s` and hit the `15.0s` `step_timeout`.
- **Fix Applied:**
  - `evals/tasks/common.py` (`clean_process`) and `evals/run_suite.py` (`reset_fake_computer_state`): shut down Thunar cleanly via `thunar -q`, close app windows via `wmctrl -i -c`, clear `~/.cache/sessions`, and use case-insensitive exact process matching (`pkill -9 -i -x`), never `pkill -f`.
  - `agent/core/verifier.py`: perform a fast `wmctrl -l` window check before touching uncached AT-SPI.
  - `agent/core/perception.py`, `resolver.py`, `loop.py`: key `_STEP_TREE_CACHE` per `target_app`, prioritize and cap per-app node traversal so background windows cannot starve foreground target apps, and bound AT-SPI traversal with a `4.0s` wall-clock budget.

---

## 3. Agent C `files_001` — 1/15 failure under `none` (`2c7f8d5`, **Root-Caused**)

- **Symptom:** In `results/raw_c_none.csv` (row 47, seed `59`), Agent C failed **1/15** on `files_001` at step 2 (`wait_for_window`) with `step_timeout` (`21.03s`).
- **Root Cause:** Direct inspection of `traces/run_20261129_191837_05e37e/step_1.json`, `step_2.json`, and `step_2_som.png` reveals the exact same bug as #2 above: two leftover `root - Thunar` windows were already open before `launch_thunar` ran, and `wait_for_window` (`step_2`) spent **`16.42s`** (`1795979922.24` -> `1795979938.66`) doing redundant uncached AT-SPI D-Bus traversal across 120 `Thunar` icon nodes (all `old_*.txt` / `reports_*` items in `/root`), tripping the `15.0s` `step_timeout`.
- **Resolution:** Fixed by the same Phase 2 process cleanup (`thunar -q` + `pkill -9 -i -x`), `wmctrl` popup pre-check, and bounded `get_ui_tree()` traversal fixes above.

---

## 4. Open / Remaining Limitations

- **Baseline A `browser_001` (0/15 even under `none`):** Baseline A tries to launch a Python `urllib` one-liner via `Applications -> Run Program` (`xfce4-appfinder`) at fixed screen pixels `(35, 12)` -> `(55, 50)` (`traces/run_20261129_170017_760219`). This blind coordinate launcher sequence fails to execute long quoted Python commands cleanly in the Ubuntu 24.04 desktop container; documented as an expected weakness of the blind coordinate baseline fixture (and `browser_001` itself is non-GUI).
- **GtkMenuItem discovery for Mousepad `Save As...` and Thunar `Create Folder...`:** Because GTK menu items inside collapsed top-level menus (`File`) are omitted from AT-SPI until the menu opens, `SemanticSkillAgent` still falls back to `alternative_strategy` keyboard chords (`ctrl+shift+s`, `ctrl+shift+n`) on those steps.
