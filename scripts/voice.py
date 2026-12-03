#!/usr/bin/env python3
"""
scripts/voice.py — Host-side /voice CLI entry point (Phase 8 experiment, off main).

Pipeline:
  1. Host-side input (Vosk offline WAV STT or --text UTTERANCE)
  2. Fixed 5-command intent classifier (TF-IDF + LogisticRegression + regex slots; zero LLM)
  3. Explicit spoken confirmation via pyttsx3 / SAPI5 ("I'll create folder X, shall I proceed?")
  4. Validated JSON command dispatched to the Docker container over stdin

Explicitly rejects utterances outside the fixed command set.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from voice_frontend.bridge import VoiceContainerBridge, build_json_command
from voice_frontend.intent_classifier import SUPPORTED_COMMANDS, FixedIntentClassifier
from voice_frontend.speech import OfflineSTTEngine, SpokenConfirmer


def run_voice_session(
    utterance: Optional[str] = None,
    wav_path: Optional[str] = None,
    vosk_model_dir: Optional[str] = None,
    agent: str = "B",
    auto_confirm: Optional[str] = None,
    dry_run: bool = False,
    enable_tts: bool = True,
) -> dict:
    """Runs the complete host /voice flow from audio/text to JSON dispatch result."""
    confirmer = SpokenConfirmer(enable_tts=enable_tts)

    if utterance is None and wav_path is not None:
        stt = OfflineSTTEngine(model_dir=vosk_model_dir)
        if not stt.is_ready:
            msg = "Offline Vosk acoustic model directory not found. Set VOSK_MODEL_PATH or pass --text."
            confirmer.speak(msg)
            return {"ok": False, "stage": "stt", "error": msg}
        utterance = stt.transcribe_wav(wav_path)

    if not utterance:
        msg = "No speech utterance recognized. Nothing executed."
        confirmer.speak(msg)
        return {"ok": False, "stage": "stt", "error": msg}

    classifier = FixedIntentClassifier()
    res = classifier.classify(utterance)

    if not res.supported:
        confirmer.speak(res.confirmation_prompt)
        return {
            "ok": False,
            "stage": "classify",
            "command": res.command,
            "confidence": res.confidence,
            "error": res.rejection_reason,
            "supported_commands": list(SUPPORTED_COMMANDS),
        }

    if auto_confirm is not None:
        confirmed = confirmer.request_confirmation(
            res.confirmation_prompt,
            response_fn=lambda: auto_confirm,
        )
    else:
        confirmed = confirmer.request_confirmation(res.confirmation_prompt)

    if not confirmed:
        confirmer.speak("Cancelled. Command was not sent.")
        return {
            "ok": False,
            "stage": "confirm",
            "command": res.command,
            "confirmed": False,
            "confirmation_prompt": res.confirmation_prompt,
        }

    payload = build_json_command(res, confirmed=True, agent=agent, dry_run=dry_run)
    bridge = VoiceContainerBridge()
    dispatch_res = bridge.dispatch(payload)
    return {
        "ok": bool(dispatch_res.get("ok")),
        "stage": "dispatch",
        "command": res.command,
        "confidence": res.confidence,
        "confirmation_prompt": res.confirmation_prompt,
        "payload": payload,
        "result": dispatch_res,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Host-side offline /voice controller (fixed command set, no LLM)")
    parser.add_argument("--text", type=str, default=None, help="Simulated host transcript (skips audio capture)")
    parser.add_argument("--wav", type=str, default=None, help="Path to 16kHz mono PCM WAV file for Vosk STT")
    parser.add_argument("--vosk-model", type=str, default=None, help="Path to local Vosk model directory")
    parser.add_argument("--agent", choices=["A", "B", "C"], default="B", help="Container agent tier")
    parser.add_argument("--confirm", type=str, default=None, help="Preset confirmation answer (e.g. yes or no)")
    parser.add_argument("--dry-run", action="store_true", help="Build JSON command without invoking docker exec")
    parser.add_argument("--no-tts", action="store_true", help="Disable audio playback while printing confirmation text")
    parser.add_argument("--eval-classifier", action="store_true", help="Print 5-fold CV & fixed-command accuracy")
    args = parser.parse_args()

    if args.eval_classifier:
        clf = FixedIntentClassifier()
        print(f"Supported fixed commands: {SUPPORTED_COMMANDS}")
        print(f"5-fold stratified CV accuracy: {clf.cv_accuracy}%")
        return 0

    out = run_voice_session(
        utterance=args.text,
        wav_path=args.wav,
        vosk_model_dir=args.vosk_model,
        agent=args.agent,
        auto_confirm=args.confirm,
        dry_run=args.dry_run,
        enable_tts=not args.no_tts,
    )
    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
