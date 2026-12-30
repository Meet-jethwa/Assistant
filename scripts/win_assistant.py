"""
scripts/win_assistant.py — Local-first Windows assistant CLI (no LLM).

Usage:
  python scripts/win_assistant.py
  python scripts/win_assistant.py --once "open notepad" --dry-run
  python scripts/win_assistant.py --once "open cmd"
"""

import argparse
from pathlib import Path
import sys
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import (
    DEFAULT_DOCS_DB_PATH,
    DEFAULT_DOCS_WORKSPACE,
    DEFAULT_MEMORY_DB_PATH,
    DEFAULT_MIN_CONFIDENCE,
    DEFAULT_MODEL_PATH,
    DEFAULT_UNKNOWN_LOG_PATH,
    format_help_text,
    handle_command,
    load_optional_classifier,
    voice_layer,
)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Windows allowlisted assistant CLI (no LLM)")
    parser.add_argument("--once", type=str, default=None, help="Run a single command string and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Check intent/safety/logging without launching apps.")
    parser.add_argument("--non-interactive", action="store_true", help="Auto-deny actions that require confirmation.")
    parser.add_argument(
        "--log-path",
        type=Path,
        default=DEFAULT_UNKNOWN_LOG_PATH,
        help=f"JSONL path for unknown commands (default: {DEFAULT_UNKNOWN_LOG_PATH}).",
    )
    parser.add_argument(
        "--model-path",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help=f"Optional trained offline joblib model path (default: {DEFAULT_MODEL_PATH}).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_MIN_CONFIDENCE,
        help=f"Minimum model confidence threshold (default: {DEFAULT_MIN_CONFIDENCE}).",
    )
    parser.add_argument(
        "--memory-path",
        type=Path,
        default=DEFAULT_MEMORY_DB_PATH,
        help=f"SQLite memory DB path (default: {DEFAULT_MEMORY_DB_PATH}).",
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=DEFAULT_DOCS_WORKSPACE,
        help=f"Workspace folder locked for local doc search (default: {DEFAULT_DOCS_WORKSPACE}).",
    )
    parser.add_argument(
        "--docs-db",
        type=Path,
        default=DEFAULT_DOCS_DB_PATH,
        help=f"SQLite FTS5 doc search DB path (default: {DEFAULT_DOCS_DB_PATH}).",
    )
    parser.add_argument("--speak", action="store_true", help="Speak assistant answers offline via Windows SAPI5 / pyttsx3.")
    parser.add_argument("--voice", action="store_true", help="Full voice-first mode: listen on mic, speak answers, and echo commands/replies in terminal.")
    parser.add_argument("--show-text", action="store_true", help="Echo spoken prompts/transcripts in terminal during --voice mode (now on by default).")
    parser.add_argument("--quiet-terminal", action="store_true", help="Hide terminal echo during --voice mode.")
    parser.add_argument("--wav", type=Path, default=None, help="Transcribe a 16kHz mono WAV file offline via Vosk and run it.")
    parser.add_argument("--vosk-model", type=Path, default=None, help="Path to local Vosk acoustic model directory.")
    parser.add_argument("--stt", choices=("auto", "whisper", "vosk"), default="auto", help="Offline STT engine (default: auto).")
    parser.add_argument("--whisper-model", choices=("base", "small"), default="base", help="faster-whisper model size (default: base).")
    parser.add_argument("--ptt", action="store_true", help="Fixed push-to-talk capture window without VAD.")
    args = parser.parse_args(argv)

    interactive = not args.non_interactive
    classifier = load_optional_classifier(args.model_path)

    if args.voice:
        return voice_layer.run_voice_loop(
            handler_fn=handle_command,
            dry_run=args.dry_run,
            show_text=(not args.quiet_terminal) or args.show_text,
            vosk_model_dir=args.vosk_model,
            stt=args.stt,
            whisper_model=args.whisper_model,
            ptt=args.ptt,
            log_path=args.log_path,
            classifier=classifier,
            model_path=args.model_path,
            min_confidence=args.threshold,
            memory_path=args.memory_path,
            docs_dir=args.docs_dir,
            docs_db_path=args.docs_db,
        )

    command_to_run = args.once
    if args.wav is not None:
        transcript, stt_err = voice_layer.transcribe_wav_offline(args.wav, args.vosk_model)
        if not transcript:
            print(f"[VOICE ERROR] {stt_err}")
            if args.speak and stt_err:
                voice_layer.speak_text(stt_err)
            return 1
        print(f"[Voice Transcript]: {transcript}")
        command_to_run = transcript

    if command_to_run is not None:
        outcome = handle_command(
            command_to_run,
            dry_run=args.dry_run,
            interactive=interactive,
            log_path=args.log_path,
            classifier=classifier,
            model_path=args.model_path,
            min_confidence=args.threshold,
            memory_path=args.memory_path,
            docs_dir=args.docs_dir,
            docs_db_path=args.docs_db,
        )
        if outcome.message:
            print(outcome.message)
            if args.speak:
                voice_layer.speak_text(outcome.message)
        return 1 if outcome.status == "error" else 0

    mode_label = "DRY-RUN" if args.dry_run else "LIVE"
    ml_label = f"ML+Rule (threshold={args.threshold:.2f})" if classifier is not None else "Rule-Only (train model for ML fallback)"
    print(f"=== Windows Assistant ({mode_label} | {ml_label} | No-LLM Allowlist) ===")
    print(format_help_text())
    print("-" * 60)

    while True:
        try:
            raw = input("\nYou> ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return 0

        outcome = handle_command(
            raw,
            dry_run=args.dry_run,
            interactive=interactive,
            log_path=args.log_path,
            classifier=classifier,
            model_path=args.model_path,
            min_confidence=args.threshold,
            memory_path=args.memory_path,
            docs_dir=args.docs_dir,
            docs_db_path=args.docs_db,
        )
        if outcome.message:
            print(outcome.message)
            if args.speak:
                voice_layer.speak_text(outcome.message)
        if outcome.status == "exit":
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
