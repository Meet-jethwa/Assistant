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
*(Pending)*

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
