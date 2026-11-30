# Future Work: Voice & Conversational Interface

This directory contains the voice/conversational front-end code that was moved out of the main project during Phase 1 cleanup.

## Why moved?

The core project is a **no-LLM desktop automation agent** evaluated on reproducible GUI tasks under hostile perturbation. Voice/conversational code was out of scope, introduced optional heavy dependencies (Whisper, pyttsx3, PyAudio), and conflated the evaluation with an unrelated capability.

## Contents

| Path | Description |
|------|-------------|
| `agent/core/voice.py` | Faster-Whisper STT + pyttsx3 TTS engine |
| `agent/core/conversation.py` | Multi-turn conversational agent |
| `agent/core/dialogue_manager.py` | Turn-taking and state machine |
| `agent/core/intent_parser.py` | Rule-based intent parsing |
| `agent/core/response_generator.py` | Natural language response templates |
| `agent/core/task_planner.py` | Conversational task decomposition |
| `agent/memory/conversation_memory.py` | Multi-turn entity and history tracking |
| `agent/memory/distill.py` | Memory distillation utilities |
| `agent/memory/promote.py` | Promote memory to long-term store |
| `agent/intent.py` | Scikit-learn TF-IDF + Logistic Regression skill classifier |
| `demo_conversational.py` | Interactive CLI demo with voice input |
| `demo_voice.py` | Standalone voice capture demo |
| `docker-compose.audio.yml` | Optional Linux PulseAudio pass-through compose overlay |
| `tests/` | Unit tests for voice/conversational stack |
| `evals/intent_data.csv` | Intent classification training data |

## Dependencies

Install from `future/voice/requirements.txt` (NOT the main requirements.txt):

```bash
pip install -r future/voice/requirements.txt
```

> [!WARNING]
> PyAudio requires system-level PortAudio. On Linux: `apt-get install portaudio19-dev`.
> faster-whisper downloads model weights (~40MB for tiny.en) on first use.

## Planned Integration (Phase 8)

- Host-side voice front-end for Windows (off `main` branch)
- End-to-end: voice input → intent → GUI agent execution → voice response
- Runs outside Docker (Windows host mic access)
