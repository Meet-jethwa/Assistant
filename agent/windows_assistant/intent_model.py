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
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_UNKNOWN_LOG_PATH = REPO_ROOT / "data" / "unknown_commands.jsonl"
DEFAULT_DATASET_PATH = REPO_ROOT / "data" / "intent_dataset.jsonl"
DEFAULT_MODEL_PATH = REPO_ROOT / "models" / "win_intent_model.json"
MODEL_FORMAT_V1 = "win-intent-json-v1"
MODEL_FORMAT_VERSION = "win-intent-json-v2"
MAX_MODEL_FILE_BYTES = 10 * 1024 * 1024
MAX_PREDICT_TEXT_LEN = 1000
_SKLEARN_WORD_TOKEN_RE = re.compile(r"(?u)\b\w\w+\b")
_MULTISPACE_RE = re.compile(r"\s\s+")
DEFAULT_MIN_CONFIDENCE = 0.60
DEFAULT_MIN_MARGIN = 0.15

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
    margin: float = 0.0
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
    temperature: float = 1.0
    ece_before: float = 0.0
    ece_after: float = 0.0
    brier_before: float = 0.0
    brier_after: float = 0.0
    min_margin: float = DEFAULT_MIN_MARGIN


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


def _softmax_logits(logits: Sequence[float], temperature: float = 1.0) -> List[float]:
    t = max(1e-3, float(temperature))
    if len(logits) == 1:
        z = max(-500.0, min(500.0, float(logits[0]) / t))
        p1 = 1.0 / (1.0 + math.exp(-z))
        return [1.0 - p1, p1]
    scaled = [float(x) / t for x in logits]
    m = max(scaled)
    exps = [math.exp(max(-500.0, min(500.0, s - m))) for s in scaled]
    total = sum(exps) or 1.0
    return [e / total for e in exps]


def expected_calibration_error(
    probs_rows: Sequence[Sequence[float]],
    y_true_idx: Sequence[int],
    n_bins: int = 10,
) -> float:
    """Computes Expected Calibration Error (Guo et al., ICML 2017) across M bins."""
    n = len(y_true_idx)
    if n == 0:
        return 0.0
    bins: List[List[Tuple[float, float]]] = [[] for _ in range(max(1, n_bins))]
    for probs, y_idx in zip(probs_rows, y_true_idx):
        pred_idx = max(range(len(probs)), key=lambda i: probs[i])
        conf = max(0.0, min(1.0, float(probs[pred_idx])))
        acc = 1.0 if pred_idx == y_idx else 0.0
        b = min(len(bins) - 1, int(conf * len(bins)))
        bins[b].append((conf, acc))
    ece = 0.0
    for bucket in bins:
        if not bucket:
            continue
        avg_conf = sum(c for c, _ in bucket) / len(bucket)
        avg_acc = sum(a for _, a in bucket) / len(bucket)
        ece += (len(bucket) / n) * abs(avg_acc - avg_conf)
    return float(ece)


def brier_score(probs_rows: Sequence[Sequence[float]], y_true_idx: Sequence[int]) -> float:
    """Computes multiclass Brier score (mean squared probability error)."""
    n = len(y_true_idx)
    if n == 0:
        return 0.0
    total = 0.0
    for probs, y_idx in zip(probs_rows, y_true_idx):
        for k, p in enumerate(probs):
            target = 1.0 if k == y_idx else 0.0
            total += (float(p) - target) ** 2
    return float(total / n)


def _nll(logits_rows: Sequence[Sequence[float]], y_true_idx: Sequence[int], temperature: float) -> float:
    eps = 1e-12
    total = 0.0
    for logits, y_idx in zip(logits_rows, y_true_idx):
        probs = _softmax_logits(logits, temperature=temperature)
        total += -math.log(max(eps, probs[y_idx]))
    return total / max(1, len(y_true_idx))


def fit_temperature_scaling(
    logits_rows: Sequence[Sequence[float]],
    y_true_idx: Sequence[int],
) -> float:
    """Fits scalar T > 0 minimizing NLL on validation logits (fallback T=1.0 if degenerate)."""
    if len(y_true_idx) < 4 or len(set(y_true_idx)) < 2:
        return 1.0
    candidates = [0.1 + 0.05 * i for i in range(0, 199)]
    best_t = min(candidates, key=lambda t: _nll(logits_rows, y_true_idx, t))
    lo = max(0.05, best_t - 0.1)
    hi = min(10.0, best_t + 0.1)
    phi = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(24):
        c = hi - phi * (hi - lo)
        d = lo + phi * (hi - lo)
        if _nll(logits_rows, y_true_idx, c) < _nll(logits_rows, y_true_idx, d):
            hi = d
        else:
            lo = c
    t_opt = 0.5 * (lo + hi)
    return round(t_opt, 4) if math.isfinite(t_opt) and t_opt > 0 else 1.0


def _build_pipeline():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    sig_params = inspect.signature(LogisticRegression.__init__).parameters
    clf_kwargs: Dict[str, Any] = {"max_iter": 1000, "random_state": 42}
    if "alpha" in sig_params:
        clf_kwargs["alpha"] = 1.0 / 8.0
    else:
        clf_kwargs["C"] = 8.0

    features = FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), lowercase=True, sublinear_tf=True, smooth_idf=True, norm="l2")),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True, sublinear_tf=True, smooth_idf=True, norm="l2")),
    ])
    return Pipeline([
        ("tfidf", features),
        ("clf", LogisticRegression(**clf_kwargs)),
    ])


def _export_pipeline_json(
    pipeline: Any,
    *,
    labels: List[str],
    min_confidence: float,
    min_margin: float,
    temperature: float,
    sample_count: int,
) -> Dict[str, Any]:
    """Exports fitted FeatureUnion TF-IDF + LogisticRegression as pure JSON (zero pickle/joblib)."""
    feat = pipeline.named_steps["tfidf"]
    clf = pipeline.named_steps["clf"]
    vectorizers: List[Dict[str, Any]] = []
    if hasattr(feat, "transformer_list"):
        items = [t for _, t in feat.transformer_list]
    else:
        items = [feat]
    for vec in items:
        vectorizers.append({
            "analyzer": str(getattr(vec, "analyzer", "word")),
            "ngram_range": [int(vec.ngram_range[0]), int(vec.ngram_range[1])],
            "sublinear_tf": bool(vec.sublinear_tf),
            "vocabulary": {str(term): int(idx) for term, idx in vec.vocabulary_.items()},
            "idf": [float(x) for x in vec.idf_.tolist()],
        })

    classes = [str(c) for c in clf.classes_.tolist()]
    intercept = [float(x) for x in clf.intercept_.tolist()]
    coef_sparse: List[List[List[float]]] = [
        [[idx, float(val)] for idx, val in enumerate(row) if float(val) != 0.0]
        for row in clf.coef_.tolist()
    ]
    return {
        "format": MODEL_FORMAT_VERSION,
        "labels": list(labels),
        "classes": classes,
        "vectorizers": vectorizers,
        "coef_sparse": coef_sparse,
        "intercept": intercept,
        "temperature": float(temperature),
        "min_confidence": float(min_confidence),
        "min_margin": float(min_margin),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": int(sample_count),
    }


def _validate_vectorizer_spec(spec: Any) -> int:
    if not isinstance(spec, dict):
        raise ValueError("Invalid vectorizer entry in JSON intent model.")
    analyzer = spec.get("analyzer", "word")
    vocab = spec.get("vocabulary")
    idf = spec.get("idf")
    ngram_range = spec.get("ngram_range")
    if (
        analyzer not in ("word", "char_wb")
        or not isinstance(vocab, dict) or not vocab
        or not isinstance(idf, list) or len(idf) != len(vocab)
        or not isinstance(ngram_range, list) or len(ngram_range) != 2
    ):
        raise ValueError("Invalid vectorizer schema in JSON intent model.")
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in idf):
        raise ValueError("JSON intent model contains non-finite IDF weight.")
    n_feat = len(idf)
    for k, v in vocab.items():
        if not isinstance(k, str) or type(v) is not int or not (0 <= v < n_feat):
            raise ValueError("JSON intent model vocabulary index out of bounds.")
    return n_feat


def _validate_json_payload(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("format") not in (MODEL_FORMAT_V1, MODEL_FORMAT_VERSION):
        raise ValueError(f"Unsupported intent model format (expected {MODEL_FORMAT_VERSION!r}).")
    classes = payload.get("classes")
    coef_sparse = payload.get("coef_sparse")
    intercept = payload.get("intercept")
    if (
        not isinstance(classes, list) or len(classes) < 2
        or not isinstance(coef_sparse, list) or not isinstance(intercept, list)
    ):
        raise ValueError("Invalid or incomplete JSON intent model schema.")
    if not all(isinstance(c, str) and c in ALLOWED_INTENT_LABELS for c in classes):
        raise ValueError("JSON intent model contains invalid class label.")

    if payload["format"] == MODEL_FORMAT_V1:
        specs = [{
            "analyzer": "word",
            "ngram_range": payload.get("ngram_range"),
            "sublinear_tf": bool(payload.get("sublinear_tf", True)),
            "vocabulary": payload.get("vocabulary"),
            "idf": payload.get("idf"),
        }]
    else:
        specs = payload.get("vectorizers")
        if not isinstance(specs, list) or not specs:
            raise ValueError("JSON intent model missing 'vectorizers'.")

    n_features = sum(_validate_vectorizer_spec(s) for s in specs)
    expected_rows = 1 if len(classes) == 2 else len(classes)
    if len(coef_sparse) != expected_rows or len(intercept) != expected_rows:
        raise ValueError("JSON intent model coefficient shape mismatch.")
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in intercept):
        raise ValueError("JSON intent model contains non-finite intercept.")
    temp = float(payload.get("temperature", 1.0))
    if not math.isfinite(temp) or temp <= 0.0:
        raise ValueError("JSON intent model temperature must be finite and > 0.")

    for row in coef_sparse:
        if not isinstance(row, list):
            raise ValueError("JSON intent model coefficient row invalid.")
        for pair in row:
            if (
                not isinstance(pair, list) or len(pair) != 2
                or type(pair[0]) is not int or not (0 <= pair[0] < n_features)
                or not isinstance(pair[1], (int, float)) or not math.isfinite(pair[1])
            ):
                raise ValueError("JSON intent model coefficient entry invalid.")
    return payload


def _extract_terms(text: str, analyzer: str, ngram_range: Tuple[int, int]) -> List[str]:
    lowered = (text or "").lower()
    min_n, max_n = ngram_range
    out: List[str] = []
    if analyzer == "char_wb":
        collapsed = _MULTISPACE_RE.sub(" ", lowered)
        for word in collapsed.split():
            padded = f" {word} "
            for n in range(min_n, max_n + 1):
                for i in range(0, len(padded) - n + 1):
                    out.append(padded[i:i + n])
        return out

    tokens = _SKLEARN_WORD_TOKEN_RE.findall(lowered)
    for n in range(min_n, max_n + 1):
        for i in range(0, len(tokens) - n + 1):
            out.append(tokens[i] if n == 1 else " ".join(tokens[i:i + n]))
    return out


def _compute_tfidf_vector(
    text: str,
    vocabulary: Dict[str, int],
    idf: List[float],
    ngram_range: Tuple[int, int],
    sublinear_tf: bool,
    analyzer: str = "word",
) -> Dict[int, float]:
    counts: Dict[int, int] = {}
    for term in _extract_terms(text, analyzer, ngram_range):
        idx = vocabulary.get(term)
        if idx is not None:
            counts[idx] = counts.get(idx, 0) + 1
    if not counts:
        return {}
    vec: Dict[int, float] = {}
    sq_sum = 0.0
    for idx, cnt in counts.items():
        tf = (1.0 + math.log(cnt)) if sublinear_tf else float(cnt)
        w = tf * idf[idx]
        vec[idx] = w
        sq_sum += w * w
    norm = math.sqrt(sq_sum)
    if norm > 0.0:
        for idx in vec:
            vec[idx] /= norm
    return vec


def _predict_probs_from_json(model: Dict[str, Any], text: str) -> Tuple[List[str], List[float]]:
    if model.get("format") == MODEL_FORMAT_V1:
        specs = [{
            "analyzer": "word",
            "ngram_range": model["ngram_range"],
            "sublinear_tf": bool(model.get("sublinear_tf", True)),
            "vocabulary": model["vocabulary"],
            "idf": model["idf"],
        }]
    else:
        specs = model["vectorizers"]

    combined: Dict[int, float] = {}
    offset = 0
    for spec in specs:
        sub_vec = _compute_tfidf_vector(
            text,
            spec["vocabulary"],
            spec["idf"],
            (int(spec["ngram_range"][0]), int(spec["ngram_range"][1])),
            bool(spec.get("sublinear_tf", True)),
            analyzer=str(spec.get("analyzer", "word")),
        )
        for idx, val in sub_vec.items():
            combined[offset + idx] = val
        offset += len(spec["idf"])

    coef_sparse = model["coef_sparse"]
    intercept = model["intercept"]
    classes = list(model["classes"])
    scores = [
        float(intercept[r]) + sum(combined[idx] * float(val) for idx, val in coef_sparse[r] if idx in combined)
        for r in range(len(coef_sparse))
    ]
    return classes, _softmax_logits(scores, temperature=float(model.get("temperature", 1.0)))


def train_intent_classifier(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    *,
    test_size: float = 0.25,
    min_confidence: float = DEFAULT_MIN_CONFIDENCE,
    min_margin: float = DEFAULT_MIN_MARGIN,
    random_state: int = 42,
) -> TrainMetrics:
    """Evaluates word+char TF-IDF + LogisticRegression, fits temperature scaling, saves safe JSON."""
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
        y_eval = list(y_test)
        y_pred = list(eval_pipe.predict(X_test))
        eval_classes = [str(c) for c in eval_pipe.named_steps["clf"].classes_.tolist()]
        raw_df = eval_pipe.decision_function(X_test)
        eval_logits = (
            [[float(x)] for x in raw_df.tolist()]
            if len(eval_classes) == 2
            else [[float(v) for v in row] for row in raw_df.tolist()]
        )
        eval_method = f"stratified_holdout ({len(y_train)} train / {len(y_eval)} test)"
    else:
        n_splits = min(3, min_class_count)
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
        eval_pipe = _build_pipeline()
        y_eval = list(labels)
        y_pred = list(cross_val_predict(eval_pipe, texts, labels, cv=cv))
        eval_classes = sorted(set(labels))
        raw_df = cross_val_predict(eval_pipe, texts, labels, cv=cv, method="decision_function")
        eval_logits = (
            [[float(x)] for x in raw_df.tolist()]
            if len(eval_classes) == 2
            else [[float(v) for v in row] for row in raw_df.tolist()]
        )
        eval_method = f"stratified_{n_splits}fold_cv ({len(texts)} samples)"

    cls_to_i = {c: i for i, c in enumerate(eval_classes)}
    y_eval_idx = [cls_to_i[y] for y in y_eval]
    raw_probs = [_softmax_logits(row, temperature=1.0) for row in eval_logits]
    temp = fit_temperature_scaling(eval_logits, y_eval_idx)
    cal_probs = [_softmax_logits(row, temperature=temp) for row in eval_logits]
    ece_before = expected_calibration_error(raw_probs, y_eval_idx, n_bins=10)
    ece_after = expected_calibration_error(cal_probs, y_eval_idx, n_bins=10)
    brier_before = brier_score(raw_probs, y_eval_idx)
    brier_after = brier_score(cal_probs, y_eval_idx)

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
    payload = _export_pipeline_json(
        final_pipeline,
        labels=present_labels,
        min_confidence=float(min_confidence),
        min_margin=float(min_margin),
        temperature=float(temp),
        sample_count=len(texts),
    )
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp_path.replace(out_path)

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
        temperature=float(temp),
        ece_before=ece_before,
        ece_after=ece_after,
        brier_before=brier_before,
        brier_after=brier_after,
        min_margin=float(min_margin),
    )


def format_train_report(metrics: TrainMetrics) -> str:
    """Formats evaluation accuracy, calibration (ECE/Brier/T), precision/recall, and confusion matrix."""
    lines = [
        "=== Offline Intent Model Evaluation ===",
        f"Samples: {metrics.sample_count} | Eval: {metrics.eval_method}",
        f"Accuracy: {metrics.accuracy * 100.0:.2f}% | Temp T={metrics.temperature:.4f} | Margin delta={metrics.min_margin:.2f}",
        f"Calibration: ECE {metrics.ece_before:.4f} -> {metrics.ece_after:.4f} | Brier {metrics.brier_before:.4f} -> {metrics.brier_after:.4f}",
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
    """Inference wrapper around safe JSON-serialized TF-IDF + LogisticRegression weights."""

    def __init__(
        self,
        model_data: Dict[str, Any],
        min_confidence: float = DEFAULT_MIN_CONFIDENCE,
        min_margin: float = DEFAULT_MIN_MARGIN,
    ):
        self.model_data = _validate_json_payload(model_data)
        self.min_confidence = float(min_confidence)
        self.min_margin = float(min_margin)

    @classmethod
    def load(cls, model_path: Path = DEFAULT_MODEL_PATH) -> "OfflineIntentClassifier":
        p = Path(model_path)
        size = p.stat().st_size
        if size > MAX_MODEL_FILE_BYTES:
            raise ValueError(f"Intent model file exceeds {MAX_MODEL_FILE_BYTES} bytes.")
        raw_bytes = p.read_bytes()
        try:
            text = raw_bytes.decode("utf-8")
            payload = json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(
                f"Refusing to load non-JSON/binary model file '{p.name}' (retrain to save safe JSON format)."
            ) from e
        validated = _validate_json_payload(payload)
        return cls(
            model_data=validated,
            min_confidence=float(validated.get("min_confidence", DEFAULT_MIN_CONFIDENCE)),
            min_margin=float(validated.get("min_margin", DEFAULT_MIN_MARGIN)),
        )

    def predict(
        self,
        raw_text: str,
        min_confidence: Optional[float] = None,
        min_margin: Optional[float] = None,
    ) -> ModelPrediction:
        """Predicts allowlisted intent using calibrated dual abstention gate (top-1 >= tau and margin >= delta)."""
        threshold = self.min_confidence if min_confidence is None else float(min_confidence)
        margin_gate = self.min_margin if min_margin is None else float(min_margin)
        cleaned = (raw_text or "").strip()[:MAX_PREDICT_TEXT_LEN]
        if not cleaned:
            return ModelPrediction(
                intent="unknown",
                raw_intent="unknown",
                confidence=0.0,
                threshold=threshold,
                margin=0.0,
                rejected_reason="empty input",
            )

        classes, probs = _predict_probs_from_json(self.model_data, cleaned)
        ranked = sorted(range(len(probs)), key=lambda i: float(probs[i]), reverse=True)
        best_idx = ranked[0]
        second_p = float(probs[ranked[1]]) if len(ranked) > 1 else 0.0
        raw_intent = classes[best_idx]
        conf = round(float(probs[best_idx]), 4)
        margin = round(float(probs[best_idx]) - second_p, 4)

        if raw_intent == "unknown" or raw_intent not in ALLOWED_INTENT_LABELS:
            return ModelPrediction(
                intent="unknown",
                raw_intent=raw_intent,
                confidence=conf,
                threshold=threshold,
                margin=margin,
                rejected_reason=f"model predicted '{raw_intent}' (conf={conf:.2f})",
            )

        if conf < threshold:
            return ModelPrediction(
                intent="unknown",
                raw_intent=raw_intent,
                confidence=conf,
                threshold=threshold,
                margin=margin,
                rejected_reason=f"low model confidence ({conf:.2f} < {threshold:.2f}, top='{raw_intent}')",
            )

        if margin < margin_gate:
            return ModelPrediction(
                intent="unknown",
                raw_intent=raw_intent,
                confidence=conf,
                threshold=threshold,
                margin=margin,
                rejected_reason=f"ambiguous margin ({margin:.2f} < {margin_gate:.2f}, top='{raw_intent}')",
            )

        return ModelPrediction(
            intent=raw_intent,
            raw_intent=raw_intent,
            confidence=conf,
            threshold=threshold,
            margin=margin,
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
