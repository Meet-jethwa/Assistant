# CHANGELOG_CLEANUP.md

Plain-language record of what changed and why, by phase.

---

## Phase 1 — Remove off-scope and contradictory code
**Date:** 2026-12-01  
**Commit:** *(Phase 1 cleanup)*

### What changed

| Action | File(s) | Reason |
|--------|---------|--------|
| **Deleted** | local LLM client wrapper (`agent/core/`) + its imports/tests | Violates the strict no-LLM constraint |
| **Deleted** | Duplicate wrapper shims (`agent/voice.py`, `agent/conversation.py`) | Duplicate re-exports causing redundant import paths |
| **Moved** | Voice, dialogue, intent parser, response generator, task planner, conversation memory/distill/promote, voice demos, voice/conversational/intent tests, `evals/intent_data.csv`, and `docker-compose.audio.yml` → `future/voice/` | Voice/conversational work is outside the core desktop-automation evaluation and introduced optional audio/neural-ASR dependencies |
| **Edited** | `requirements.txt`, `docker/requirements.txt` | Removed audio and speech-recognition/synthesis dependencies (placed them into `future/voice/requirements.txt` with pinned versions) |
| **Edited** | `docker/Dockerfile`, `docker-compose.yml`, `.github/workflows/test.yml` | Removed system audio packages (`pulseaudio`, `alsa-utils`, `portaudio19-dev`, `espeak-ng`, `ffmpeg`) and audio compose reference from the core desktop image |
| **Edited** | `docs/SAFETY.md`, `docs/ARCHITECTURE.md`, `README.md` | Marked audio hardware mounts as removed / future work and removed references to moved voice modules and deleted local-LLM integration |
| **Edited** | `agent/core/planner.py` | Replaced silent `except Exception` fallback on learning imports with a direct hard import |
| **Edited** | `tests/test_features_v2.py`, created `future/voice/tests/test_memory_distill.py` | Moved distillation test out of core tests cleanly |

### Why

The core project evaluates deterministic GUI perception and adaptive execution without LLMs or audio subsystems. Keeping the voice interface and local LLM wrapper inside `agent/core/` polluted dependencies, tests, and scope. Moving voice exploration to `future/voice/` and deleting the local LLM module isolates the core desktop agent while preserving git history on the experimental voice stack.

---

## Phase 2 — Root-cause known failures
**Date:** 2026-12-01  
**Commit:** *(Phase 2 commit)*

### What changed

| Action | File(s) | Reason |
|--------|---------|--------|
| **Created** | `tests/test_phase2_fixes.py` | Test-first regression suite (21 tests failed pre-fix; 45/45 passed post-fix) covering all 20 tasks for Baseline A routing, `task_id` precedence, `verifier.py` popup pre-check, `perception.py` target-app bounding, `clean_process` safety, and lint checks |
| **Created** | `docs/KNOWN_ISSUES.md` | Documented exact root causes (backed by trace logs/screenshots) for `A files_002` (0/15), `B edit_002` (9/15 none vs 15/15 hostile), `C files_001` (1/15 `step_timeout`), and open limitations (`A browser_001`, collapsed GTK menu items) |
| **Edited** | `agent/baselines/scripted_replay.py` | Routed by explicit `task_id` first before prompt substring matching; reordered `files_002` before `files_001` (and `files_005` before `files_004`) so `"folder"`/`"reports"` keywords don't hijack `files_002`; added Baseline A scripts across all 20 tasks |
| **Edited** | `agent/core/planner.py` | Separated explicit `_select_skill_by_id()` ahead of prompt regex heuristics so explicit `task_id` cannot be overridden by incidental prompt substrings |
| **Edited** | `agent/core/perception.py`, `agent/core/resolver.py` | Keyed `_STEP_TREE_CACHE` per `target_app`, prioritized target app nodes with per-app caps, and added a 4.0s wall-clock traversal budget so stray background windows cannot exhaust the 120-node cap or trigger `step_timeout` |
| **Edited** | `agent/core/verifier.py` | Added fast `wmctrl -l` window scan before calling uncached AT-SPI, eliminating redundant double D-Bus tree walks on every step when no popup exists |
| **Edited** | `evals/tasks/common.py`, `evals/run_suite.py` | Replaced unsafe `pkill -9 -f` (which missed capitalized `Thunar --daemon` and could kill caller scripts) with `thunar -q`, `wmctrl -i -c`, `~/.cache/sessions` cleanup, and `pkill -9 -i -x`; prevented `--output` diagnostics from clobbering `results/raw_*.csv`; failed loudly if local HTTP fixture server fails for browser tasks |
| **Edited** | `agent/core/loop.py` | Deduplicated `_dispatch(...)` call path in `run_agent_loop()`, passed `target_app=app` to `get_ui_tree()`, and scoped `apply_window_geometry` to relevant app windows |

### Verification Results (15x Docker re-run under `none` perturbation, seeds `42,101,2024` x 5)

- **A `files_002`:** 0/15 (0.0%) → **15/15 (100.0%, mean 11.87s)**
- **B `edit_002`:** 9/15 (60.0%, 6 `step_timeout`s, mean 62.01s) → **15/15 (100.0%, 0 timeouts, mean 15.36s)**
- **C `files_001`:** 14/15 (93.3%, 1 `step_timeout`, mean 32.80s) → **15/15 (100.0%, 0 timeouts, mean 13.50s)**

---

## Phase 3 — Real GUI evaluation tasks
*(Pending)*

---

## Phase 3 — Real GUI evaluation tasks
**Date:** 2026-12-01  
**Commit:** *(Phase 3 commit)*

### What changed

| Action | File(s) | Reason |
|--------|---------|--------|
| **Edited** | `agent/skills/files.py`, `evals/tasks/files_002.py`, `evals/tasks/files_005.py`, `agent/baselines/scripted_replay.py` | Replaced `mv` shell shortcut in `build_move_file_skill` with genuine Thunar GUI cut-and-paste (`page tab list` locator + type-ahead selection + `ctrl+x` + `ctrl+l` + `ctrl+v`); upgraded `files_002` and `files_005` to static `gui = True` (also fixed nested `files_004` parent folder creation in GUI) |
| **Created** | `evals/tasks/edit_007.py`, `evals/tasks/files_007.py`, `evals/tasks/files_008.py` (+ skill builders in `editor.py`, `files.py`, `planner.py`, `scripted_replay.py`) | Added 3 new GUI tasks with objective OS `check()` functions: untitled Mousepad Save As `.md` (`edit_007`), Thunar `F2` rename (`files_007`), and pure AT-SPI `File` -> `Create Folder...` menu click (`files_008`) |
| **Edited** | `tests/test_policy.py`, `evals/run_safety_suite.py`, `evals/tasks/safety_001.py`, `scripts/run_matrix.py`, `evals/make_report.py`, `scripts/verify_no_fabrication.py` | Replaced circular `safety_001` matrix runs with direct policy unit tests (feeding destructive/sensitive/benign payloads to `check_action` and `request_human_confirmation`); updated `make_report.py` & `verify_no_fabrication.py` to support standalone `results/policy_unit_tests.json`; expanded canonical matrix to 7 real GUI tasks + 2 non-GUI tasks |
| **Created** | `docs/TASKS.md`, `tests/test_phase3_tasks.py` | Documented all 23 benchmark tasks (13 GUI, 7 Non-GUI capability, 3 safety fixtures) with static `gui` AST enforcement test and checks |
| **Edited** | `tests/test_routing.py`, `tests/test_phase2_fixes.py` | Extended routing & baseline assertions across all 23 tasks |

---

## Phase 4 — Honest learning experiment
- Designed and pre-registered Hypothesis 1 in `docs/HYPOTHESES.md` before running: 5 GUI tasks (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_008`) x 4 repeats = 20 runs/round x 5 rounds x 2 modes (`200` runs total, paired seeds `1000*r + 42 + rep*17`, cold-start `results/experiment_knowledge.json`), requiring either `>= +10.0 pts` success gain or `>= 15.0%` runtime speedup in Rounds 4–5.
- Exposed `--skip-click-shortcut` / multi-arm choices in `agent/skills/editor.py` and `agent/skills/files.py` (`Save`, `Save As...`, `Create Folder...`) + `agent/learning/experiment.py` incremental per-round flushing and full per-run CSV logging (`results/experiment_learning_runs.csv`, `results/experiment_control_runs.csv`).
- Executed all `200` Docker runs sequentially (`b8a86c6`). Outcome: both Agent C (Learning ON) and Control (Agent B, Learning OFF) scored `20/20 (100.0%)` in all 5 rounds (`+0.0` pts gain). Rounds 4–5 mean execution time was `32.13s` (Agent C) vs `34.72s` (Control) — a `+7.46%` speedup (`+5.48%` across all 5 rounds), below the pre-registered `15.0%` threshold despite `StrategyBandit` converging on `shortcut` over `semantic_click` (`files_001` `+25.98%`, `edit_001` `+12.01%`). Recorded honestly as **no measurable learning effect under the pre-registered criteria**.

---

## Phase 5 — Pre-register, tag, clean rerun
- Pre-registered Hypothesis 2 in `docs/HYPOTHESES.md`, reset `agent/learning/learned_knowledge.json` to cold-start `{}`, verified clean tree (`git status`), and tagged **`v0.4.0`** at commit `1698880`.
- Ran all 6 benchmark configurations sequentially under `eval_lock` in `computer-agent` (`DISPLAY=:1`, `GIT_COMMIT=1698880`): `9` canonical tasks (`7` GUI + `2` Non-GUI) x `3` base seeds (`42,101,2024`) x `5` repeats = `135` runs/config = **`810` runs total**, plus `evals/run_safety_suite.py` (`16/16` policy unit assertions).
- Removed obsolete `results/run_20261129_*` run directories (`2c7f8d5`), regenerated `results/summary.md` & `README.md` via `evals/make_report.py`, verified `scripts/verify_no_fabrication.py` passes cleanly (`[PASS]`), and proved it fails (`exit 1`) on a throwaway tampered copy of `raw_b_hostile.csv`.
- Headline GUI result (`630` GUI runs): `A none = 100.0%`, **`A hostile = 0.0%`**, `B none = 100.0%`, **`B hostile = 100.0%`**, `C none = 100.0%`, **`C hostile = 100.0%`** (0 `step_timeout` stops across all 810 runs).

---

## Phase 6 — README and docs honesty pass
- Rewrote `README.md` (strictly preserving `<!-- RESULTS:START -->` ... `<!-- RESULTS:END -->`): updated counts to `23` total tasks (`13` GUI, `7` Non-GUI, `3` safety fixtures), `810` canonical matrix runs (`9` tasks x `135` runs/config), `16/16` standalone policy assertions, `200`-run Phase 4 learning experiment, and `172` passing pytest tests.
- Removed the `"all phases Done"` milestone table and `"reset commit log"` text; replaced with an accurate `Status` section reflecting `v0.4.0` (`1698880`).
- Recorded the Phase 4 outcome honestly (`no measurable learning effect under pre-registered criteria`, `+0.0` pts accuracy, `+7.46%` Rounds 4–5 speedup < `15.0%`), plus Agent B vs Agent C `hostile` wall-clock difference (`33.35s` vs `38.29s`).
- Added explicit `Limitations` and `Future Work` sections (`future/voice/` offline host voice pipeline with zero LLM, Windows port via UI Automation, structured-action allowlists) and updated stale specs in `docs/ARCHITECTURE.md`, `docs/SAFETY.md`, and `docs/EVALUATION.md`.

---

## Phase 7 — Packaging
- Created `evals/plot_results.py` to generate `results/gui_success_chart.png` (A/B/C x none/hostile GUI success rates + Wilson 95% CIs directly from `results/raw_*.csv`, verified visually).
- Created company/reviewer packaging docs: `docs/ONE_PAGE.md`, `docs/DEMO.md` (+ `scripts/demo.sh` and `--agent2` option on `run_demo.py`), `docs/EXPLAIN.md`, `docs/FAQ.md` (10 tough reviewer questions), and `docs/QUICKSTART.md` (Windows Docker Desktop + WSL2).
- Added `Makefile` (`test`, `eval`, `report`, `demo`, `chart`, `verify`) and `.gitattributes` (enforcing LF endings on `*.sh` and `Makefile`), verified `.github/workflows/test.yml`, `.gitignore`, `LICENSE`, and pinned requirements.
