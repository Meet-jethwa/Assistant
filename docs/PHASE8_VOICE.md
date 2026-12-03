# Phase 8 Experiment: Host-Side Offline `/voice` Front End (`feat/phase8-voice`)

> Experimental branch off `main`. Kept intentionally separate from `main` until acoustic hardware/container end-to-end testing completes.

---

## 1. Architecture (Zero LLM)
The `/voice` pipeline splits host audio/intent handling cleanly from the sandboxed Linux container:

```
Host Microphone / WAV (16kHz PCM)
   -> OfflineSTTEngine (Vosk local acoustic model; VOSK_MODEL_PATH / ~/.cache/vosk)
   -> FixedIntentClassifier (scikit-learn TF-IDF + LogisticRegression + regex slots)
   -> SpokenConfirmer (`pyttsx3` SAPI5): "I'll create folder <X>, shall I proceed?"
   -> VoiceContainerBridge (`docker exec -i ... python3 -m voice_frontend.container_runner`)
   -> Container executes parameterized skill ONLY (zero arbitrary shell execution)
```

## 2. Explicit Scope Limit — Fixed 5-Command Set
This interface **does not accept arbitrary open-ended commands** and uses **no LLM**. Only these 5 commands execute:

| Command | Container Task | Extracted Slots | Confirmation Spoken Prompt |
|---|---|---|---|
| `create_folder` | `files_001` | `folder` | `"I'll create folder {folder}, shall I proceed?"` |
| `move_file` | `files_002` | `filename`, `dest_folder` | `"I'll move file {filename} into folder {dest_folder}, shall I proceed?"` |
| `write_note` | `edit_001` | `text`, `filename` | `"I'll write '{text}' into {filename}, shall I proceed?"` |
| `save_as` | `edit_002` | `src_file`, `dest_file` | `"I'll save {src_file} as {dest_file}, shall I proceed?"` |
| `rename_file` | `files_007` | `src_file`, `dest_file` | `"I'll rename {src_file} to {dest_file}, shall I proceed?"` |

Any utterance classified as `unsupported`, scoring `< 0.50` confidence, or containing unsafe characters (`..`, `/etc/`, `rm`, `;`, `&&`, etc.) is rejected before confirmation and never reaches the container.

## 3. Honest Verification & Limits (`feat/phase8-voice`)
- **Fixed-command classifier 5-fold stratified CV accuracy:** **`86.92%`** across `76` curated utterances (`6` classes: `5` commands + `unsupported`) measured via `python scripts/voice.py --eval-classifier`.
- **Unit & Integration Tests:** Tested all `5` command builders, slot extraction, rejection of out-of-scope/unsafe inputs, spoken confirmation gating (`no` cancels cleanly), mocked Vosk WAV transcription, mocked `pyttsx3` TTS, and JSON stdin bridge in `tests/test_phase8_voice.py`.
- **What Was Tested Live vs. Mocked / Untested:**
  - Tested live on Windows Python: `FixedIntentClassifier` training/CV, `scripts/voice.py --text ... --confirm yes --dry-run`, JSON payload generation (`computer-agent.voice.v1`), and `pyttsx3` TTS instantiation (`SAPI5`).
  - Mocked / not tested with live hardware in this pass: live Vosk acoustic WAV decoding (no multi-megabyte Vosk model weights committed to git) and live `docker exec` invocation into `computer-agent` (Docker Desktop Linux engine was stopped during this host pass).
