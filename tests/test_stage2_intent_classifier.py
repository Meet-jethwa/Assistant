"""
tests/test_stage2_intent_classifier.py — Unit tests for Stage 2 dataset labeling,
offline scikit-learn training, confidence-threshold fallback, and safety precedence.
"""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import (
    ModelPrediction,
    OfflineIntentClassifier,
    append_dataset_row,
    handle_command,
    train_intent_classifier,
)
from scripts import label_commands, train_intent_model, win_assistant


def _seed_sample_dataset(dataset_path: Path) -> None:
    samples = [
        ("pull up notepad app", "open_notepad"),
        ("i want to jot down a note", "open_notepad"),
        ("launch the note writing program", "open_notepad"),
        ("let me write text in notepad", "open_notepad"),
        ("bring up windows calculator", "open_calculator"),
        ("need to do some math calculation", "open_calculator"),
        ("show calculator on screen", "open_calculator"),
        ("open the numbers calculator utility", "open_calculator"),
        ("browse my windows folders", "open_explorer"),
        ("show me my files window", "open_explorer"),
        ("open directory viewer", "open_explorer"),
        ("launch windows folder browser", "open_explorer"),
        ("give me a command shell window", "open_cmd"),
        ("bring up dos prompt window", "open_cmd"),
        ("open terminal prompt on windows", "open_cmd"),
        ("need windows command console", "open_cmd"),
        ("check the weather tomorrow", "unknown"),
        ("play music on spotify", "unknown"),
        ("send an email to bob", "unknown"),
        ("order pizza online", "unknown"),
    ]
    for phrase, label in samples:
        append_dataset_row(phrase, label, dataset_path=dataset_path)


def test_stage2_labeling_helper_deduplicates_and_writes_clean_jsonl(tmp_path):
    unknown_path = tmp_path / "unknown_commands.jsonl"
    dataset_path = tmp_path / "intent_dataset.jsonl"

    # Pre-seed 1 existing labeled phrase so deduplication skips it
    append_dataset_row("open gmail", "unknown", dataset_path=dataset_path)

    unknown_rows = [
        {"timestamp": "2026-12-30T10:00:00+00:00", "text": "open gmail", "label": ""},
        {"timestamp": "2026-12-30T10:01:00+00:00", "text": "i need to do math", "label": ""},
        {"timestamp": "2026-12-30T10:02:00+00:00", "text": "I need to do math", "label": ""},
        {"timestamp": "2026-12-30T10:03:00+00:00", "text": "jot down quick note", "label": ""},
    ]
    unknown_path.write_text("\n".join(json.dumps(r) for r in unknown_rows) + "\n", encoding="utf-8")

    pending = label_commands.collect_unlabeled_phrases(unknown_path=unknown_path, dataset_path=dataset_path)
    assert [p["text"] for p in pending] == ["i need to do math", "jot down quick note"]

    answers = iter(["2", "1"])
    added = label_commands.label_pending_interactively(
        unknown_path=unknown_path,
        dataset_path=dataset_path,
        input_fn=lambda _: next(answers),
    )
    assert added == 2

    saved = [json.loads(line) for line in dataset_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(saved) == 3
    assert saved[1]["text"] == "i need to do math"
    assert saved[1]["label"] == "open_calculator"
    assert saved[2]["label"] == "open_notepad"


def test_stage2_trainer_evaluates_and_saves_joblib_model(tmp_path, capsys):
    dataset_path = tmp_path / "intent_dataset.jsonl"
    model_path = tmp_path / "models" / "win_intent_model.joblib"
    _seed_sample_dataset(dataset_path)

    rc = train_intent_model.main([
        "--dataset-path", str(dataset_path),
        "--model-path", str(model_path),
        "--threshold", "0.55",
    ])
    assert rc == 0
    assert model_path.exists()

    out = capsys.readouterr().out
    assert "Accuracy:" in out
    assert "Per-class Precision / Recall:" in out
    assert "Confusion Matrix:" in out

    clf = OfflineIntentClassifier.load(model_path)
    pred = clf.predict("let me jot down a note", min_confidence=0.35)
    assert pred.raw_intent == "open_notepad"


def test_stage2_confidence_threshold_fallback_and_cmd_confirm(tmp_path):
    dataset_path = tmp_path / "intent_dataset.jsonl"
    model_path = tmp_path / "models" / "win_intent_model.joblib"
    unknown_log = tmp_path / "unknown.jsonl"
    _seed_sample_dataset(dataset_path)
    train_intent_classifier(dataset_path=dataset_path, model_path=model_path)
    clf = OfflineIntentClassifier.load(model_path)

    # 1. High-confidence ML route launches notepad cleanly
    fake_clf = MagicMock()
    fake_clf.predict.return_value = ModelPrediction(
        intent="open_notepad",
        raw_intent="open_notepad",
        confidence=0.88,
        threshold=0.60,
    )
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        ok_out = handle_command(
            "can I take some quick text notes",
            log_path=unknown_log,
            classifier=fake_clf,
        )
    assert ok_out.ok is True
    assert ok_out.status == "launched"
    assert ok_out.route_source == "model"
    assert ok_out.confidence == 0.88
    mpopen.assert_called_once_with(["notepad.exe"], shell=False)
    assert not unknown_log.exists()

    # 2. ML predicting open_cmd STILL enforces [y/N] confirmation and CREATE_NEW_CONSOLE
    fake_cmd_clf = MagicMock()
    fake_cmd_clf.predict.return_value = ModelPrediction(
        intent="open_cmd",
        raw_intent="open_cmd",
        confidence=0.85,
        threshold=0.60,
    )
    with (
        patch("agent.platform.windows_uia.subprocess.Popen") as mpopen,
        patch("builtins.input", return_value="n"),
    ):
        denied = handle_command(
            "give me a dos shell",
            interactive=True,
            log_path=unknown_log,
            classifier=fake_cmd_clf,
        )
    assert denied.ok is False
    assert denied.status == "cancelled"
    mpopen.assert_not_called()

    expected_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    with (
        patch("agent.platform.windows_uia.subprocess.Popen") as mpopen,
        patch("builtins.input", return_value="y"),
    ):
        allowed = handle_command(
            "give me a dos shell",
            interactive=True,
            log_path=unknown_log,
            classifier=fake_cmd_clf,
        )
    assert allowed.ok is True
    assert allowed.route_source == "model"
    mpopen.assert_called_once_with(["cmd.exe"], shell=False, creationflags=expected_flags)

    # 3. Low-confidence real prediction triggers unknown fallback & logs locally
    low_pred = clf.predict("book me a flight ticket", min_confidence=0.95)
    assert low_pred.intent == "unknown"

    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        unk_out = handle_command(
            "book me a flight ticket",
            log_path=unknown_log,
            classifier=clf,
            min_confidence=0.95,
        )
    assert unk_out.ok is False
    assert unk_out.status == "unknown"
    assert unk_out.logged_unknown is True
    mpopen.assert_not_called()
    assert "book me a flight ticket" in unknown_log.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "dangerous_phrase",
    [
        "pull up notepad & del C:\\secret.txt",
        "dos prompt /c whoami",
        "powershell open calculator",
        "format C: please",
    ],
)
def test_stage2_safety_gate_overrides_ml_model_predictions(dangerous_phrase, tmp_path):
    """Even if a classifier predicts an allowed app with 0.99 confidence, safety blocks BEFORE ML runs."""
    unknown_log = tmp_path / "unknown.jsonl"
    hijacked_clf = MagicMock()
    hijacked_clf.predict.return_value = ModelPrediction(
        intent="open_notepad",
        raw_intent="open_notepad",
        confidence=0.99,
        threshold=0.60,
    )

    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        outcome = handle_command(
            dangerous_phrase,
            dry_run=True,
            log_path=unknown_log,
            classifier=hijacked_clf,
        )

    assert outcome.ok is False
    assert outcome.status == "blocked"
    assert outcome.decision == "BLOCK"
    hijacked_clf.predict.assert_not_called()
    mpopen.assert_not_called()
    assert not unknown_log.exists()


def test_stage2_dry_run_and_gitignore(tmp_path, capsys):
    dataset_path = tmp_path / "intent_dataset.jsonl"
    model_path = tmp_path / "models" / "win_intent_model.joblib"
    unknown_log = tmp_path / "unknown.jsonl"
    _seed_sample_dataset(dataset_path)
    train_intent_classifier(dataset_path=dataset_path, model_path=model_path)

    fake_clf = MagicMock()
    fake_clf.predict.return_value = ModelPrediction(
        intent="open_calculator",
        raw_intent="open_calculator",
        confidence=0.81,
        threshold=0.60,
    )
    with patch("agent.windows_assistant.launcher.load_optional_classifier", return_value=fake_clf):
        out = handle_command("do quick math", dry_run=True, model_path=model_path, log_path=unknown_log)
    assert out.status == "dry_run"
    assert "input='do quick math'" in out.message
    assert "safety=ALLOW" in out.message
    assert "route=model(open_calculator, conf=0.81)" in out.message
    assert "decision=ALLOW" in out.message

    # Verify CLI loads real saved model cleanly on --once --dry-run
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        rc = win_assistant.main([
            "--once", "open notepad",
            "--dry-run",
            "--model-path", str(model_path),
            "--log-path", str(unknown_log),
        ])
    assert rc == 0
    mpopen.assert_not_called()
    stdout = capsys.readouterr().out
    assert "route=rule(open_notepad)" in stdout

    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("data/intent_dataset.jsonl", "models/", "*.joblib", "*.pkl"):
        assert pattern in gi


def test_stage2_modules_work_without_pillow_installed():
    """Importing launcher / labeler / WindowsUIABackend.launch_process must not require PIL."""
    import importlib
    import sys

    saved_mods = {
        k: sys.modules.pop(k)
        for k in list(sys.modules)
        if k == "PIL" or k.startswith("PIL.") or k.startswith("agent.platform") or k.startswith("agent.windows_assistant")
    }
    try:
        sys.modules["PIL"] = None
        sys.modules["PIL.Image"] = None
        win_mod = importlib.import_module("agent.platform.windows_uia")
        wa_mod = importlib.import_module("agent.windows_assistant")
        with patch.object(win_mod.subprocess, "Popen") as mpopen:
            out = wa_mod.handle_command("open notepad")
        assert out.ok is True
        mpopen.assert_called_once()
    finally:
        for k in list(sys.modules):
            if k == "PIL" or k.startswith("PIL.") or k.startswith("agent.platform") or k.startswith("agent.windows_assistant"):
                sys.modules.pop(k, None)
        sys.modules.update(saved_mods)
