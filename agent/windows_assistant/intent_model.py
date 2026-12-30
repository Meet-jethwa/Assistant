"""
agent/windows_assistant/intent_model.py — Offline scikit-learn intent dataset, trainer, and classifier.

Strictly zero LLMs and zero network calls. Trains TF-IDF + LogisticRegression
on user-labeled JSONL commands and exposes probability-thresholded inference.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import inspect
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_UNKNOWN_LOG_PATH = REPO_ROOT / "data" / "unknown_commands.jsonl"
DEFAULT_DATASET_PATH = REPO_ROOT / "data" / "intent_dataset.jsonl"
DEFAULT_MODEL_PATH = REPO_ROOT / "models" / "win_intent_model.joblib"
DEFAULT_MIN_CONFIDENCE = 0.60

ALLOWED_INTENT_LABELS: Tuple[str, ...] = (
    "open_notepad",
    "open_calculator",
    "open_explorer",
    "open_cmd",
    "unknown",
)


@dataclass(frozen=True)
class ModelPrediction:
    """Result from offline scikit-learn intent classification."""

    intent: str
    raw_intent: str
    confidence: float
    threshold: float = DEFAULT_MIN_CONFIDENCE
    rejected_reason: Optional[str] = None


@dataclass
class TrainMetrics:
    """Evaluation summary from stratified validation of the offline model."""

    sample_count: int
    eval_method: str
    eval_count: int
    accuracy: float
    labels: List[str]
    per_class: Dict[str, Dict[str, float]]
    confusion_matrix: List[List[int]]
    class_counts: Dict[str, int]
    model_path: str


def normalize_dataset_text(text: str) -> str:
    """Normalizes phrasing spacing/casing for dataset deduplication."""
    return " ".join((text or "").strip().lower().split())


def load_jsonl_rows(path: Path) -> List[Dict[str, Any]]:
    """Loads non-empty JSONL rows from disk cleanly."""
    p = Path(path)
    if not p.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with open(p, "r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON on line {line_no} of {p}: {e}") from e
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def append_dataset_row(
    text: str,
    label: str,
    dataset_path: Path = DEFAULT_DATASET_PATH,
    timestamp: Optional[str] = None,
) -> Dict[str, str]:
    """Appends one validated labeled row into the local intent JSONL dataset."""
    clean_text = (text or "").strip()
    clean_label = (label or "").strip()
    if not clean_text:
        raise ValueError("Command text cannot be empty.")
    if clean_label not in ALLOWED_INTENT_LABELS:
        raise ValueError(
            f"Unsupported label '{clean_label}'. Expected one of: {ALLOWED_INTENT_LABELS}"
        )

    row = {
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "text": clean_text,
        "label": clean_label,
    }
    p = Path(dataset_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def load_labeled_examples(dataset_path: Path = DEFAULT_DATASET_PATH) -> Tuple[List[str], List[str]]:
    """Extracts (texts, labels) from labeled dataset rows."""
    rows = load_jsonl_rows(dataset_path)
    texts: List[str] = []
    labels: List[str] = []
    for row in rows:
        text = str(row.get("text", "") or "").strip()
        label = str(row.get("label", "") or "").strip()
        if text and label in ALLOWED_INTENT_LABELS:
            texts.append(text)
            labels.append(label)
    return texts, labels


def dataset_label_counts(dataset_path: Path = DEFAULT_DATASET_PATH) -> Dict[str, int]:
    """Returns counts across all ALLOWED_INTENT_LABELS in order."""
    _, labels = load_labeled_examples(dataset_path)
    counts = Counter(labels)
    return {lbl: int(counts.get(lbl, 0)) for lbl in ALLOWED_INTENT_LABELS}


def _build_pipeline():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    sig_params = inspect.signature(LogisticRegression.__init__).parameters
    clf_kwargs: Dict[str, Any] = {"max_iter": 1000, "random_state": 42}
    if "alpha" in sig_params:
        clf_kwargs["alpha"] = 1.0 / 8.0
    else:
        clf_kwargs["C"] = 8.0

    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
        ("clf", LogisticRegression(**clf_kwargs)),
    ])


def train_intent_classifier(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    *,
    test_size: float = 0.25,
    min_confidence: float = DEFAULT_MIN_CONFIDENCE,
    random_state: int = 42,
) -> TrainMetrics:
    """Evaluates offline TF-IDF + LogisticRegression via stratified split/CV, then saves full-fit model."""
    import joblib
    from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
    from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

    texts, labels = load_labeled_examples(dataset_path)
    if len(texts) < 6:
        raise ValueError(
            f"Need at least 6 labeled rows to train (found {len(texts)} in {dataset_path})."
        )

    counts = Counter(labels)
    present_labels = [lbl for lbl in ALLOWED_INTENT_LABELS if counts.get(lbl, 0) > 0]
    if len(present_labels) < 2:
        raise ValueError(
            f"Need at least 2 distinct intent classes to train (found: {dict(counts)})."
        )

    min_class_count = min(counts[lbl] for lbl in present_labels)
    if min_class_count < 2:
        raise ValueError(
            f"Each present class needs at least 2 examples for stratified evaluation (counts: {dict(counts)})."
        )

    if len(texts) >= 2 * len(present_labels):
        desired_test = max(len(present_labels), int(math.ceil(len(texts) * test_size)))
        max_test = len(texts) - len(present_labels)
        eval_n = min(desired_test, max_test)
        X_train, X_test, y_train, y_test = train_test_split(
            texts,
            labels,
            test_size=eval_n,
            random_state=random_state,
            stratify=labels,
        )
        eval_pipe = _build_pipeline()
        eval_pipe.fit(X_train, y_train)
        y_eval = y_test
        y_pred = list(eval_pipe.predict(X_test))
        eval_method = f"stratified_holdout ({len(y_train)} train / {len(y_eval)} test)"
    else:
        n_splits = min(3, min_class_count)
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
        eval_pipe = _build_pipeline()
        y_eval = list(labels)
        y_pred = list(cross_val_predict(eval_pipe, texts, labels, cv=cv))
        eval_method = f"stratified_{n_splits}fold_cv ({len(texts)} samples)"

    acc = float(accuracy_score(y_eval, y_pred))
    prec, rec, f1, sup = precision_recall_fscore_support(
        y_eval, y_pred, labels=present_labels, average=None, zero_division=0
    )
    per_class = {
        lbl: {
            "precision": float(prec[i]),
            "recall": float(rec[i]),
            "f1": float(f1[i]),
            "support": int(sup[i]),
        }
        for i, lbl in enumerate(present_labels)
    }
    cm = confusion_matrix(y_eval, y_pred, labels=present_labels).tolist()

    # Refit on all labeled examples for production artifact after held-out evaluation.
    final_pipeline = _build_pipeline()
    final_pipeline.fit(texts, labels)

    out_path = Path(model_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pipeline": final_pipeline,
        "labels": present_labels,
        "min_confidence": float(min_confidence),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": len(texts),
    }
    joblib.dump(payload, out_path)

    return TrainMetrics(
        sample_count=len(texts),
        eval_method=eval_method,
        eval_count=len(y_eval),
        accuracy=acc,
        labels=present_labels,
        per_class=per_class,
        confusion_matrix=cm,
        class_counts={lbl: int(counts.get(lbl, 0)) for lbl in present_labels},
        model_path=str(out_path),
    )


def format_train_report(metrics: TrainMetrics) -> str:
    """Formats evaluation accuracy, precision/recall, and confusion matrix cleanly."""
    lines = [
        "=== Offline Intent Model Evaluation ===",
        f"Samples: {metrics.sample_count} | Eval: {metrics.eval_method}",
        f"Accuracy: {metrics.accuracy * 100.0:.2f}%",
        "",
        "Per-class Precision / Recall:",
        f"  {'Class':<18} {'Prec':>7} {'Recall':>7} {'Support':>8}",
    ]
    for lbl in metrics.labels:
        st = metrics.per_class[lbl]
        lines.append(
            f"  {lbl:<18} {st['precision']:>7.2f} {st['recall']:>7.2f} {int(st['support']):>8}"
        )

    short = {lbl: lbl.replace("open_", "")[:7] for lbl in metrics.labels}
    header = "  " + f"{'true\\pred':<16}" + "".join(f"{short[lbl]:>9}" for lbl in metrics.labels)
    lines.extend(["", "Confusion Matrix:", header])
    for i, lbl in enumerate(metrics.labels):
        row_cells = "".join(f"{val:>9d}" for val in metrics.confusion_matrix[i])
        lines.append("  " + f"{lbl:<16}" + row_cells)

    lines.extend(["", f"Saved model -> {metrics.model_path}"])
    return "\n".join(lines)


class OfflineIntentClassifier:
    """Inference wrapper around the saved TF-IDF + LogisticRegression model."""

    def __init__(self, pipeline: Any, min_confidence: float = DEFAULT_MIN_CONFIDENCE):
        self.pipeline = pipeline
        self.min_confidence = float(min_confidence)

    @classmethod
    def load(cls, model_path: Path = DEFAULT_MODEL_PATH) -> "OfflineIntentClassifier":
        import joblib

        payload = joblib.load(Path(model_path))
        return cls(
            pipeline=payload["pipeline"],
            min_confidence=float(payload.get("min_confidence", DEFAULT_MIN_CONFIDENCE)),
        )

    def predict(
        self,
        raw_text: str,
        min_confidence: Optional[float] = None,
    ) -> ModelPrediction:
        """Predicts allowlisted intent or 'unknown' when confidence is below threshold."""
        threshold = self.min_confidence if min_confidence is None else float(min_confidence)
        cleaned = (raw_text or "").strip()
        if not cleaned:
            return ModelPrediction(
                intent="unknown",
                raw_intent="unknown",
                confidence=0.0,
                threshold=threshold,
                rejected_reason="empty input",
            )

        probs = self.pipeline.predict_proba([cleaned])[0]
        classes = [str(c) for c in self.pipeline.classes_]
        best_idx = max(range(len(probs)), key=lambda i: float(probs[i]))
        raw_intent = classes[best_idx]
        conf = round(float(probs[best_idx]), 4)

        if raw_intent == "unknown" or raw_intent not in ALLOWED_INTENT_LABELS:
            return ModelPrediction(
                intent="unknown",
                raw_intent=raw_intent,
                confidence=conf,
                threshold=threshold,
                rejected_reason=f"model predicted '{raw_intent}' (conf={conf:.2f})",
            )

        if conf < threshold:
            return ModelPrediction(
                intent="unknown",
                raw_intent=raw_intent,
                confidence=conf,
                threshold=threshold,
                rejected_reason=f"low model confidence ({conf:.2f} < {threshold:.2f}, top='{raw_intent}')",
            )

        return ModelPrediction(
            intent=raw_intent,
            raw_intent=raw_intent,
            confidence=conf,
            threshold=threshold,
        )


def load_optional_classifier(
    model_path: Optional[Path] = DEFAULT_MODEL_PATH,
) -> Optional[OfflineIntentClassifier]:
    """Loads saved offline model if present; returns None cleanly if missing or sklearn absent."""
    if not model_path:
        return None
    p = Path(model_path)
    if not p.exists():
        return None
    try:
        return OfflineIntentClassifier.load(p)
    except (ImportError, OSError, KeyError, ValueError):
        return None
