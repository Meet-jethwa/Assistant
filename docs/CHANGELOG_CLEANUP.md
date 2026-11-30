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

## Phase 4 — Honest learning experiment
*(Pending)*

---

## Phase 5 — Pre-register, tag, clean rerun
*(Pending)*

---

## Phase 6 — README and docs honesty pass
*(Pending)*

---

## Phase 7 — Packaging
*(Pending)*
