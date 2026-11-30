# CHANGELOG_CLEANUP.md

Plain-language record of what changed and why, by phase.

---

## Phase 1 — Remove off-scope and contradictory code
**Date:** 2026-12-01  
**Commit:** (phase1 commit)

### What changed

| Action | File(s) | Reason |
|--------|---------|--------|
| **Moved** | `agent/core/local_llm.py` → `future/voice/agent/core/` | Ollama dependency violates no-LLM constraint |
| **Moved** | `agent/core/voice.py` → `future/voice/agent/core/` | Faster-Whisper + pyttsx3 are out-of-scope packages |
| **Moved** | `agent/voice.py` → `future/voice/agent/` | Top-level re-export of voice.py |
| **Moved** | `agent/core/conversation.py` → `future/voice/agent/core/` | Conversational agent not part of core eval |
| **Moved** | `agent/core/dialogue_manager.py` → `future/voice/agent/core/` | Same reason |
| **Moved** | `agent/core/intent_parser.py` → `future/voice/agent/core/` | Optional LLM back-end violates constraint |
| **Moved** | `agent/core/response_generator.py` → `future/voice/agent/core/` | Voice-only feature |
| **Moved** | `agent/core/task_planner.py` → `future/voice/agent/core/` | Conversational task decomposition |
| **Moved** | `agent/conversation.py` → `future/voice/agent/` | Top-level re-export |
| **Moved** | `agent/memory/conversation_memory.py` → `future/voice/agent/memory/` | Dialogue-context memory, not used by eval agents |
| **Moved** | `agent/memory/distill.py` → `future/voice/agent/memory/` | Companion to conversation_memory |
| **Moved** | `agent/memory/promote.py` → `future/voice/agent/memory/` | Companion to conversation_memory |
| **Moved** | `demo_conversational.py` → `future/voice/` | Demo for voice stack, not for GUI eval |
| **Moved** | `demo_voice.py` → `future/voice/` | Same |
| **Moved** | `tests/test_conversational_agent.py` → `future/voice/tests/` | Tests voice/LLM stack; causes pytest noise in core suite |
| **Moved** | `tests/test_voice.py` → `future/voice/tests/` | Same |
| **Moved** | `evals/intent_data.csv` → `future/voice/evals/` | Intent classification training data for voice |
| **Edited** | `requirements.txt` | Removed PyAudio, SpeechRecognition, faster-whisper, pyttsx3 |
| **Edited** | `docker/requirements.txt` | Same |
| **Created** | `future/voice/requirements.txt` | Contains removed voice packages with pinned versions |
| **Created** | `future/voice/README.md` | Explains why code was moved and how to use it |
| **Edited** | `agent/core/planner.py` | Changed silent `except Exception` fallback for learning imports to hard import (no more silent failure) |

### Why

The MASTER PROMPT gate for Phase 1 is: `grep` outside `future/` returns nothing for `ollama|local_llm|openai|anthropic|whisper|pyttsx3`. Keeping voice code in `agent/core/` made every phase gate fail and created misleading test results (voice tests for a no-voice agent).

### What was deliberately NOT moved

- `agent/learning/demo_learner.py` — references only AT-SPI/skills, no voice/LLM code
- `agent/memory/__init__.py` — empty; no voice imports
- All eval harness code — clean

---

## Phase 2 — Root-cause known failures
**Date:** (pending)  
**Commit:** (phase2 commit)

(To be filled in after Phase 2 completes.)

---

## Phase 3 — Real GUI evaluation tasks
**Date:** (pending)

---

## Phase 4 — Honest learning experiment
**Date:** (pending)

---

## Phase 5 — Pre-register, tag, clean rerun
**Date:** (pending)

---

## Phase 6 — README and docs honesty pass
**Date:** (pending)

---

## Phase 7 — Packaging
**Date:** (pending)
