"""
scripts/win_assistant.py — Stage 1 interactive Windows assistant CLI (no LLM, stdlib only).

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
    DEFAULT_UNKNOWN_LOG_PATH,
    format_help_text,
    handle_command,
)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Stage 1 Windows allowlisted assistant CLI (no LLM)")
    parser.add_argument("--once", type=str, default=None, help="Run a single command string and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Check intent/safety/logging without launching apps.")
    parser.add_argument("--non-interactive", action="store_true", help="Auto-deny actions that require confirmation.")
    parser.add_argument(
        "--log-path",
        type=Path,
        default=DEFAULT_UNKNOWN_LOG_PATH,
        help=f"JSONL path for unknown commands (default: {DEFAULT_UNKNOWN_LOG_PATH}).",
    )
    args = parser.parse_args(argv)

    interactive = not args.non_interactive

    if args.once is not None:
        outcome = handle_command(
            args.once,
            dry_run=args.dry_run,
            interactive=interactive,
            log_path=args.log_path,
        )
        if outcome.message:
            print(outcome.message)
        return 1 if outcome.status == "error" else 0

    mode_label = "DRY-RUN" if args.dry_run else "LIVE"
    print(f"=== Windows Assistant (Stage 1 | {mode_label} | No-LLM Allowlist) ===")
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
        )
        if outcome.message:
            print(outcome.message)
        if outcome.status == "exit":
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
