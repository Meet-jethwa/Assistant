"""
scripts/train_intent_model.py — Offline trainer for Stage 2 Windows intent classifier.

Uses TF-IDF + LogisticRegression (scikit-learn), evaluates via stratified split/CV,
prints accuracy, per-class precision/recall, and confusion matrix, and writes the model
locally to models/win_intent_model.joblib (gitignored). Zero LLMs or network calls.
"""

import argparse
from pathlib import Path
import sys
from typing import List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant.intent_model import (
    DEFAULT_DATASET_PATH,
    DEFAULT_MIN_CONFIDENCE,
    DEFAULT_MIN_MARGIN,
    DEFAULT_MODEL_PATH,
    dataset_label_counts,
    format_train_report,
    train_intent_classifier,
)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Train offline scikit-learn Windows intent model")
    parser.add_argument("--dataset-path", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--model-path", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--threshold", type=float, default=DEFAULT_MIN_CONFIDENCE)
    parser.add_argument("--margin", type=float, default=DEFAULT_MIN_MARGIN)
    parser.add_argument("--test-size", type=float, default=0.25)
    args = parser.parse_args(argv)

    counts = dataset_label_counts(args.dataset_path)
    print(f"Dataset counts ({args.dataset_path}): {counts}")

    try:
        metrics = train_intent_classifier(
            dataset_path=args.dataset_path,
            model_path=args.model_path,
            test_size=args.test_size,
            min_confidence=args.threshold,
            min_margin=args.margin,
        )
    except ValueError as e:
        print(f"[TRAIN FAILED] {e}")
        return 1

    print(format_train_report(metrics))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
