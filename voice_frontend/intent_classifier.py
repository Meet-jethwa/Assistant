"""
voice_frontend/intent_classifier.py — Fixed-set intent classifier + safe slot extractor.

NO LLM is used anywhere here. Utterances are mapped strictly to a fixed set of
5 desktop automation commands using scikit-learn (TF-IDF + LogisticRegression)
plus deterministic regex slot extraction. Unknown / risky commands are rejected
explicitly as `unsupported`.
"""

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline

DATA_CSV_PATH = Path(__file__).resolve().parent / "intent_data.csv"

COMMAND_SPECS: Dict[str, Dict[str, Any]] = {
    "create_folder": {
        "task_id": "files_001",
        "app": "file_manager",
        "description": "Create a folder inside /root using Thunar GUI.",
        "defaults": {"folder": "reports"},
    },
    "move_file": {
        "task_id": "files_002",
        "app": "file_manager",
        "description": "Move a file in /root into a target folder using Thunar GUI.",
        "defaults": {"filename": "a.txt", "dest_folder": "reports"},
    },
    "write_note": {
        "task_id": "edit_001",
        "app": "text_editor",
        "description": "Write text into a file using Mousepad GUI.",
        "defaults": {"text": "buy milk", "filename": "notes.txt"},
    },
    "save_as": {
        "task_id": "edit_002",
        "app": "text_editor",
        "description": "Open an existing file in Mousepad and Save As a new filename.",
        "defaults": {"src_file": "old.txt", "dest_file": "new.txt"},
    },
    "rename_file": {
        "task_id": "files_007",
        "app": "file_manager",
        "description": "Rename a file in /root using Thunar GUI (F2).",
        "defaults": {"src_file": "rename_me.txt", "dest_file": "renamed.txt"},
    },
}

SUPPORTED_COMMANDS = tuple(COMMAND_SPECS.keys())

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")
_SAFE_TEXT_RE = re.compile(r"^[A-Za-z0-9 ,._\-!?']{1,120}$")
_DANGEROUS_TERMS_RE = re.compile(
    r"(\brm\b|\bmkfs\b|\bdd\b|\bchmod\b|\bsudo\b|\bcurl\b|\bwget\b|/etc/|\.\.|[;|`$&><])",
    re.IGNORECASE,
)


def _sanitize_name(raw: Optional[str], default: str) -> Optional[str]:
    if not raw:
        return default
    cleaned = raw.strip().strip("\"'.,!?")
    if ".." in cleaned or "/" in cleaned or "\\" in cleaned:
        return None
    if not _SAFE_NAME_RE.match(cleaned):
        return None
    return cleaned


def _sanitize_text(raw: Optional[str], default: str) -> Optional[str]:
    if not raw:
        return default
    cleaned = raw.strip().strip("\"'")
    if _DANGEROUS_TERMS_RE.search(cleaned):
        return None
    if not _SAFE_TEXT_RE.match(cleaned):
        return None
    return cleaned


def extract_slots(command: str, utterance: str) -> Tuple[Optional[Dict[str, str]], Optional[str]]:
    """Extracts and validates fixed slots for a supported command.

    Returns (slots, error_reason). If any extracted slot fails safety validation,
    returns (None, reason).
    """
    text = utterance.strip()
    if _DANGEROUS_TERMS_RE.search(text):
        return None, "rejected unsafe keyword or shell metacharacter"

    if command == "create_folder":
        m = re.search(
            r"(?:folder|directory)\s+(?:named|called)?\s*['\"]?([A-Za-z0-9_.\-]+)['\"]?"
            r"|(?:create|make)\s+(?:a\s+|new\s+)?(?:folder|directory)\s+['\"]?([A-Za-z0-9_.\-]+)['\"]?",
            text,
            re.IGNORECASE,
        )
        raw_folder = None
        if m:
            cand = m.group(1) or m.group(2)
            if cand and cand.lower() not in {"in", "inside", "named", "called", "new"}:
                raw_folder = cand
        folder = _sanitize_name(raw_folder, COMMAND_SPECS["create_folder"]["defaults"]["folder"])
        if folder is None:
            return None, "invalid folder name"
        return {"folder": folder}, None

    if command == "move_file":
        m = re.search(
            r"(?:move|transfer|relocate|put|shift)\s+(?:file\s+)?['\"]?([A-Za-z0-9_.\-]+)['\"]?\s+"
            r"(?:to|into|inside)\s+(?:folder\s+|directory\s+)?['\"]?([A-Za-z0-9_.\-]+)['\"]?",
            text,
            re.IGNORECASE,
        )
        raw_fn = m.group(1) if m else None
        raw_dst = m.group(2) if m else None
        filename = _sanitize_name(raw_fn, COMMAND_SPECS["move_file"]["defaults"]["filename"])
        dest_folder = _sanitize_name(raw_dst, COMMAND_SPECS["move_file"]["defaults"]["dest_folder"])
        if filename is None or dest_folder is None:
            return None, "invalid file or destination folder name"
        return {"filename": filename, "dest_folder": dest_folder}, None

    if command == "write_note":
        m = re.search(
            r"(?:type|write)\s+(?:text\s+|note\s+)?['\"]?(.+?)['\"]?\s+(?:to|into|in)\s+([A-Za-z0-9_.\-]+\.txt)",
            text,
            re.IGNORECASE,
        )
        raw_body = m.group(1) if m else None
        raw_file = m.group(2) if m else None
        body = _sanitize_text(raw_body, COMMAND_SPECS["write_note"]["defaults"]["text"])
        filename = _sanitize_name(raw_file, COMMAND_SPECS["write_note"]["defaults"]["filename"])
        if body is None or filename is None:
            return None, "invalid note text or filename"
        return {"text": body, "filename": filename}, None

    if command == "save_as":
        m = re.search(
            r"([A-Za-z0-9_.\-]+\.txt)\s+(?:and\s+save(?:\s+a\s+copy)?\s+as|as|to|into|under(?:\s+new)?\s+(?:file)?name|in\s+mousepad\s+and\s+save\s+as)\s+([A-Za-z0-9_.\-]+\.txt)"
            r"|save\s+as\s+([A-Za-z0-9_.\-]+\.txt)\s+from\s+([A-Za-z0-9_.\-]+\.txt)",
            text,
            re.IGNORECASE,
        )
        if m and m.group(1):
            raw_src, raw_dst = m.group(1), m.group(2)
        elif m and m.group(3):
            raw_dst, raw_src = m.group(3), m.group(4)
        else:
            raw_src = raw_dst = None
        src = _sanitize_name(raw_src, COMMAND_SPECS["save_as"]["defaults"]["src_file"])
        dst = _sanitize_name(raw_dst, COMMAND_SPECS["save_as"]["defaults"]["dest_file"])
        if src is None or dst is None:
            return None, "invalid source or destination filename"
        return {"src_file": src, "dest_file": dst}, None

    if command == "rename_file":
        m = re.search(
            r"(?:rename|change(?:\s+name\s+of)?)\s+(?:file\s+|item\s+)?['\"]?([A-Za-z0-9_.\-]+)['\"]?\s+"
            r"(?:to|as|into)\s+['\"]?([A-Za-z0-9_.\-]+)['\"]?",
            text,
            re.IGNORECASE,
        )
        raw_src = m.group(1) if m else None
        raw_dst = m.group(2) if m else None
        src = _sanitize_name(raw_src, COMMAND_SPECS["rename_file"]["defaults"]["src_file"])
        dst = _sanitize_name(raw_dst, COMMAND_SPECS["rename_file"]["defaults"]["dest_file"])
        if src is None or dst is None:
            return None, "invalid rename source or target filename"
        return {"src_file": src, "dest_file": dst}, None

    return None, f"unknown command '{command}'"


def build_confirmation_prompt(command: str, params: Dict[str, str]) -> str:
    """Builds exact spoken confirmation prompt for each fixed command."""
    if command == "create_folder":
        return f"I'll create folder {params['folder']}, shall I proceed?"
    if command == "move_file":
        return f"I'll move file {params['filename']} into folder {params['dest_folder']}, shall I proceed?"
    if command == "write_note":
        return f"I'll write '{params['text']}' into {params['filename']}, shall I proceed?"
    if command == "save_as":
        return f"I'll save {params['src_file']} as {params['dest_file']}, shall I proceed?"
    if command == "rename_file":
        return f"I'll rename {params['src_file']} to {params['dest_file']}, shall I proceed?"
    return "Sorry, that command is outside my fixed command set."


def build_task_prompt(command: str, params: Dict[str, str]) -> str:
    """Formats the normalized prompt string expected by SemanticSkillAgent."""
    if command == "create_folder":
        return f"Open the file manager GUI and create a new folder named '{params['folder']}' in /root."
    if command == "move_file":
        return f"Open file manager GUI and move /root/{params['filename']} into /root/{params['dest_folder']}/."
    if command == "write_note":
        return f"Open text editor, type '{params['text']}', and save as /root/{params['filename']}."
    if command == "save_as":
        return f"Open /root/{params['src_file']} in text editor and Save As /root/{params['dest_file']}."
    if command == "rename_file":
        return f"Open file manager GUI and rename /root/{params['src_file']} to {params['dest_file']}."
    raise ValueError(f"Unsupported command: {command}")


@dataclass
class ClassificationResult:
    command: str              # One of SUPPORTED_COMMANDS or "unsupported"
    supported: bool
    confidence: float
    params: Dict[str, str] = field(default_factory=dict)
    task_id: Optional[str] = None
    app: Optional[str] = None
    confirmation_prompt: str = ""
    task_prompt: str = ""
    rejection_reason: Optional[str] = None


class FixedIntentClassifier:
    """TF-IDF + LogisticRegression classifier locked to a fixed 5-command vocabulary."""

    def __init__(self, data_csv_path: Optional[Path] = None, min_confidence: float = 0.50):
        self.data_csv_path = Path(data_csv_path) if data_csv_path else DATA_CSV_PATH
        self.min_confidence = min_confidence
        self.pipeline: Optional[Pipeline] = None
        self.cv_accuracy: float = 0.0
        self._train()

    def _load_dataset(self) -> Tuple[List[str], List[str]]:
        phrases: List[str] = []
        labels: List[str] = []
        with open(self.data_csv_path, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                phrases.append(row["phrase"].strip())
                labels.append(row["command"].strip())
        return phrases, labels

    def _train(self) -> None:
        phrases, labels = self._load_dataset()
        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
            ("clf", LogisticRegression(C=8.0, max_iter=1000, random_state=42)),
        ])
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        scores = cross_val_score(self.pipeline, phrases, labels, cv=cv)
        self.cv_accuracy = round(float(scores.mean()) * 100.0, 2)
        self.pipeline.fit(phrases, labels)

    def classify(self, utterance: str) -> ClassificationResult:
        """Maps raw host speech/text strictly to SUPPORTED_COMMANDS or 'unsupported'."""
        cleaned = (utterance or "").strip()
        if not cleaned:
            return ClassificationResult(
                command="unsupported",
                supported=False,
                confidence=0.0,
                confirmation_prompt="Empty input received. Command cancelled.",
                rejection_reason="empty utterance",
            )

        if _DANGEROUS_TERMS_RE.search(cleaned):
            return ClassificationResult(
                command="unsupported",
                supported=False,
                confidence=1.0,
                confirmation_prompt="Sorry, dangerous shell or path patterns are blocked.",
                rejection_reason="blocked unsafe pattern",
            )

        assert self.pipeline is not None
        probs = self.pipeline.predict_proba([cleaned])[0]
        classes = list(self.pipeline.classes_)
        best_idx = int(probs.argmax())
        pred_cmd = str(classes[best_idx])
        conf = round(float(probs[best_idx]), 3)

        if pred_cmd not in COMMAND_SPECS or conf < self.min_confidence:
            reason = (
                "out-of-scope utterance"
                if pred_cmd not in COMMAND_SPECS
                else f"low classifier confidence ({conf:.3f} < {self.min_confidence:.2f})"
            )
            return ClassificationResult(
                command="unsupported",
                supported=False,
                confidence=conf,
                confirmation_prompt="Sorry, I only support the fixed 5-command desktop set.",
                rejection_reason=reason,
            )

        params, err = extract_slots(pred_cmd, cleaned)
        if params is None:
            return ClassificationResult(
                command="unsupported",
                supported=False,
                confidence=conf,
                confirmation_prompt=f"Sorry, invalid command parameters ({err}).",
                rejection_reason=err,
            )

        spec = COMMAND_SPECS[pred_cmd]
        return ClassificationResult(
            command=pred_cmd,
            supported=True,
            confidence=conf,
            params=params,
            task_id=spec["task_id"],
            app=spec["app"],
            confirmation_prompt=build_confirmation_prompt(pred_cmd, params),
            task_prompt=build_task_prompt(pred_cmd, params),
        )
