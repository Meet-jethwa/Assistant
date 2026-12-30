"""
scripts/label_commands.py — Interactive CLI to label unknown commands for local ML training.

Reads data/unknown_commands.jsonl, skips texts already labeled in data/intent_dataset.jsonl,
lets you assign one of the 5 labels (open_notepad, open_calculator, open_explorer, open_cmd,
unknown), and appends clean rows into data/intent_dataset.jsonl (gitignored).
"""

import argparse
from pathlib import Path
import sys
from typing import Callable, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant.intent_model import (
    ALLOWED_INTENT_LABELS,
    DEFAULT_DATASET_PATH,
    DEFAULT_UNKNOWN_LOG_PATH,
    append_dataset_row,
    dataset_label_counts,
    load_jsonl_rows,
    normalize_dataset_text,
)


def collect_unlabeled_phrases(
    unknown_path: Path = DEFAULT_UNKNOWN_LOG_PATH,
    dataset_path: Path = DEFAULT_DATASET_PATH,
) -> List[Dict[str, str]]:
    """Returns deduplicated rows from unknown_path not already labeled in dataset_path."""
    existing = {
        normalize_dataset_text(str(r.get("text", "")))
        for r in load_jsonl_rows(dataset_path)
        if r.get("label") in ALLOWED_INTENT_LABELS
    }
    seen_now = set(existing)
    pending: List[Dict[str, str]] = []

    for row in load_jsonl_rows(unknown_path):
        raw_text = str(row.get("text", "") or "").strip()
        if not raw_text:
            continue
        if str(row.get("label", "") or "").strip() in ALLOWED_INTENT_LABELS:
            continue
        key = normalize_dataset_text(raw_text)
        if key in seen_now:
            continue
        seen_now.add(key)
        pending.append({
            "timestamp": str(row.get("timestamp", "") or ""),
            "text": raw_text,
        })
    return pending


def format_dataset_stats(dataset_path: Path = DEFAULT_DATASET_PATH) -> str:
    """Formats counts per intent class toward the ~60-100 phrase goal."""
    counts = dataset_label_counts(dataset_path)
    total = sum(counts.values())
    lines = [f"Labeled dataset stats ({dataset_path}): total={total}"]
    for lbl, cnt in counts.items():
        lines.append(f"  - {lbl:<16}: {cnt}")
    return "\n".join(lines)


def label_pending_interactively(
    *,
    unknown_path: Path = DEFAULT_UNKNOWN_LOG_PATH,
    dataset_path: Path = DEFAULT_DATASET_PATH,
    input_fn: Callable[[str], str] = input,
) -> int:
    """Interactively labels pending unknown commands; returns number of newly labeled rows."""
    pending = collect_unlabeled_phrases(unknown_path=unknown_path, dataset_path=dataset_path)
    if not pending:
        print(f"No new unlabeled phrases found in {unknown_path}.")
        print(format_dataset_stats(dataset_path))
        return 0

    added = 0
    total = len(pending)
    print(f"Found {total} unlabeled phrase(s) to review:")
    for idx, item in enumerate(pending, start=1):
        print(f"\n[{idx}/{total}] Phrase: {item['text']!r}")
        for num, lbl in enumerate(ALLOWED_INTENT_LABELS, start=1):
            print(f"  {num}) {lbl}")
        print("  s) skip   q) quit")

        while True:
            choice = input_fn("Choice [1-5/s/q]: ").strip().lower()
            if choice in {"q", "quit"}:
                print(f"Saved {added} label(s).")
                print(format_dataset_stats(dataset_path))
                return added
            if choice in {"s", "skip", ""}:
                break
            if choice.isdigit() and 1 <= int(choice) <= len(ALLOWED_INTENT_LABELS):
                chosen_label = ALLOWED_INTENT_LABELS[int(choice) - 1]
                append_dataset_row(
                    text=item["text"],
                    label=chosen_label,
                    dataset_path=dataset_path,
                    timestamp=item.get("timestamp") or None,
                )
                added += 1
                print(f"  -> Saved as '{chosen_label}'")
                break
            if choice in ALLOWED_INTENT_LABELS:
                append_dataset_row(
                    text=item["text"],
                    label=choice,
                    dataset_path=dataset_path,
                    timestamp=item.get("timestamp") or None,
                )
                added += 1
                print(f"  -> Saved as '{choice}'")
                break
            print("  Invalid choice. Enter 1-5, s, or q.")

    print(f"\nDone. Added {added} labeled row(s).")
    print(format_dataset_stats(dataset_path))
    return added


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Label unknown commands into local JSONL training dataset")
    parser.add_argument("--unknown-path", type=Path, default=DEFAULT_UNKNOWN_LOG_PATH)
    parser.add_argument("--dataset-path", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--stats", action="store_true", help="Print dataset label counts and exit.")
    parser.add_argument("--add", type=str, default=None, help="Add a phrase directly with --label.")
    parser.add_argument("--label", type=str, choices=ALLOWED_INTENT_LABELS, default=None)
    args = parser.parse_args(argv)

    if args.add is not None:
        if not args.label:
            parser.error("--add requires --label")
        row = append_dataset_row(args.add, args.label, dataset_path=args.dataset_path)
        print(f"Added: {row['text']!r} -> {row['label']} ({args.dataset_path})")
        print(format_dataset_stats(args.dataset_path))
        return 0

    if args.stats:
        print(format_dataset_stats(args.dataset_path))
        return 0

    label_pending_interactively(unknown_path=args.unknown_path, dataset_path=args.dataset_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
