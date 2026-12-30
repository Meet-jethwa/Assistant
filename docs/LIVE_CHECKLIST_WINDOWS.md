# Live Windows 11 Verification Checklist (`NEEDS_HUMAN_LIVE`)

Run these quick checks (~5 minutes) in PowerShell from `C:\Users\meetj\Desktop\Assistant`:

```powershell
$PY = "C:\Users\meetj\AppData\Local\Programs\Python\Python312\python.exe"
```

1. **Vosk live voice & natural replies (already installed)**
   - Run: `& $PY scripts/win_assistant.py --voice --stt vosk`
   - Say: `"open notepad"`, `"open calculator"`, `"open cmd"` → say `"no"` (must cancel), then `"exit"`.
   - Confirm: no raw regex (`\bcmd`), no `pid=` spoken aloud, ambient noise maps to `[unk]`.
2. **Optional `faster-whisper` mic + Indian English accent test**
   - Only if approved: `& $PY -m pip install faster-whisper`
   - Run: `& $PY scripts/win_assistant.py --voice --stt whisper --whisper-model base`
   - Test full sentence (`"open calculator and do one plus two"`), short confirmation (`"yes"` / `"no"` — bypasses VAD), and silence (no `"thank you for watching"` hallucination).
3. **Live Windows 11 Calculator UIA check**
   - Confirm `pywinauto` is installed, then run:
     `& $PY scripts/win_assistant.py --once "open calculator and do 1+2"`
   - Confirm: Calculator opens/clears stale display, clicks Automation IDs (`num1Button`, `plusButton`, `num2Button`, `equalButton`), reads `CalculatorResults`, and outputs `"The answer is 3."`.
4. **Live Gmail Draft tab (draft-only, zero auto-send)**
   - Run:
     - `& $PY scripts/win_assistant.py --once "add contact test_friend friend@example.com"`
     - `& $PY scripts/win_assistant.py --once "open gmail and write mail to test_friend about tomorrow meeting"`
   - Confirm: default browser opens a pre-filled Gmail compose **draft** tab; nothing is sent automatically; clean up with `remove contact test_friend`.
5. **Security audit cleanup**
   - Delete local gitignored `AGENT_AUDIT.md` once satisfied (`Remove-Item AGENT_AUDIT.md`).
   - Optionally install real scanners (`pip install bandit pip-audit` and/or `gitleaks`) and re-run locally.
6. **Review flagged rows in `data/intent_dataset.jsonl` (never auto-deleted)**
   - Lines `1` (`open gmail -> open_cmd`), `3` (`open notepad and write hello -> open_calculator`), `4` (`q -> open_explorer`), `81` (`open gmail and write mail... -> open_calculator`), `82` (`let me jot a memo -> open_explorer`), `83` (`exist -> open_cmd`).
   - After editing, retrain: `& $PY scripts/train_intent_model.py` (saves safe JSON `models/win_intent_model.json`).
7. **Phase 6 decision (your choice)**
   - Keep **100% template-based emails** (zero LLM, simplest, fastest), **OR**
   - Add an optional local quantized 1.5B–3B GGUF model via `llama-cpp-python` strictly emitting schema-validated JSON `{subject, body}` passed through the same `taint.py` gate.
