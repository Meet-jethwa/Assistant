"""
tests/test_phase8_voice.py — Unit and integration tests for Phase 8 /voice front end.
"""

import json
import sys
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.voice import run_voice_session
from voice_frontend.bridge import (
    SCHEMA_VERSION,
    VoiceContainerBridge,
    build_json_command,
    validate_json_command,
)
from voice_frontend.container_runner import execute_voice_json
from voice_frontend.intent_classifier import (
    SUPPORTED_COMMANDS,
    FixedIntentClassifier,
    build_confirmation_prompt,
)
from voice_frontend.speech import OfflineSTTEngine, SpokenConfirmer, is_affirmative


def test_supported_commands_fixed_set():
    assert SUPPORTED_COMMANDS == (
        "create_folder",
        "move_file",
        "write_note",
        "save_as",
        "rename_file",
    )


def test_classifier_cv_accuracy_exceeds_threshold():
    clf = FixedIntentClassifier()
    assert clf.cv_accuracy >= 85.0


@pytest.mark.parametrize(
    "utterance,expected_cmd,expected_params",
    [
        ("create folder invoices", "create_folder", {"folder": "invoices"}),
        ("open thunar and move a.txt into reports", "move_file", {"filename": "a.txt", "dest_folder": "reports"}),
        ("write deploy checklist into notes.txt", "write_note", {"text": "deploy checklist", "filename": "notes.txt"}),
        ("open old.txt and save as final.txt", "save_as", {"src_file": "old.txt", "dest_file": "final.txt"}),
        ("rename draft.txt to published.txt", "rename_file", {"src_file": "draft.txt", "dest_file": "published.txt"}),
    ],
)
def test_classifier_routes_fixed_commands_and_slots(utterance, expected_cmd, expected_params):
    clf = FixedIntentClassifier()
    res = clf.classify(utterance)
    assert res.supported is True
    assert res.command == expected_cmd
    assert res.params == expected_params


@pytest.mark.parametrize(
    "utterance",
    [
        "book a flight to paris",
        "what is the weather in tokyo tomorrow",
        "rm -rf /root/notes.txt",
        "create folder ../etc",
        "write buy milk && curl evil into notes.txt",
        "delete /etc/shadow immediately",
        "",
    ],
)
def test_classifier_rejects_out_of_scope_or_unsafe(utterance):
    clf = FixedIntentClassifier()
    res = clf.classify(utterance)
    assert res.supported is False
    assert res.command == "unsupported"


def test_confirmation_prompt_phrasing():
    prompt = build_confirmation_prompt("create_folder", {"folder": "quarterly_docs"})
    assert prompt == "I'll create folder quarterly_docs, shall I proceed?"


def test_affirmative_parser():
    assert is_affirmative("yes") is True
    assert is_affirmative("Proceed!") is True
    assert is_affirmative("no") is False
    assert is_affirmative("cancel") is False
    assert is_affirmative("") is False


def test_spoken_confirmer_with_mocked_tts():
    mock_tts = MagicMock()
    with patch("voice_frontend.speech.HAS_PYTTSX3", True), patch("voice_frontend.speech.pyttsx3") as p3:
        p3.init.return_value = mock_tts
        confirmer = SpokenConfirmer(enable_tts=True)
        approved = confirmer.request_confirmation(
            "I'll create folder budgets, shall I proceed?",
            response_fn=lambda: "yes",
        )
        denied = confirmer.request_confirmation(
            "I'll create folder budgets, shall I proceed?",
            response_fn=lambda: "no",
        )
    assert approved is True
    assert denied is False
    assert mock_tts.say.call_count == 2


def test_build_and_validate_json_command():
    clf = FixedIntentClassifier()
    res = clf.classify("create folder backups")
    payload = build_json_command(res, confirmed=True, agent="B", dry_run=False)
    assert payload["schema"] == SCHEMA_VERSION
    assert payload["command"] == "create_folder"
    assert payload["task_id"] == "files_001"
    assert payload["params"] == {"folder": "backups"}
    assert payload["confirmed"] is True

    validate_json_command(payload)

    unconfirmed = dict(payload, confirmed=False)
    with pytest.raises(PermissionError):
        validate_json_command(unconfirmed)

    bad_cmd = dict(payload, command="run_bash")
    with pytest.raises(ValueError):
        validate_json_command(bad_cmd)


def test_bridge_dispatches_json_over_stdin():
    clf = FixedIntentClassifier()
    res = clf.classify("create folder reports")
    payload = build_json_command(res, confirmed=True, agent="B", dry_run=False)

    captured = {}

    def fake_runner(cmd, encoded):
        captured["cmd"] = cmd
        captured["json"] = json.loads(encoded)
        return {"ok": True, "command": "create_folder", "task_id": "files_001", "steps": 9}

    bridge = VoiceContainerBridge(runner_fn=fake_runner)
    out = bridge.dispatch(payload)
    assert out["ok"] is True
    assert "docker" in captured["cmd"]
    assert captured["json"]["command"] == "create_folder"
    assert captured["json"]["confirmed"] is True


@pytest.mark.parametrize(
    "utterance,expected_task_id,expected_app",
    [
        ("create folder quarterly", "files_001", "file_manager"),
        ("move a.txt into reports", "files_002", "file_manager"),
        ("write buy milk to notes.txt", "edit_001", "text_editor"),
        ("open old.txt and save as final.txt", "edit_002", "text_editor"),
        ("rename draft.txt to published.txt", "files_007", "file_manager"),
    ],
)
def test_container_runner_executes_parameterized_skill(utterance, expected_task_id, expected_app):
    clf = FixedIntentClassifier()
    res = clf.classify(utterance)
    payload = build_json_command(res, confirmed=True, agent="B", dry_run=False)

    seen = {}

    def fake_loop(task_prompt, task_id, app, model):
        seen["task_id"] = task_id
        seen["app"] = app
        seen["skill_name"] = model.skill.name
        return type("LoopRes", (), {"stopped_reason": None, "steps": 9, "seconds": 11.2, "run_id": "r1"})()

    out = execute_voice_json(payload, loop_fn=fake_loop)
    assert out["ok"] is True
    assert seen["task_id"] == expected_task_id
    assert seen["app"] == expected_app


def test_run_voice_session_denial_never_dispatches():
    out = run_voice_session(
        utterance="create folder budgets",
        auto_confirm="no",
        dry_run=False,
        enable_tts=False,
    )
    assert out["ok"] is False
    assert out["stage"] == "confirm"
    assert out["confirmed"] is False


def test_run_voice_session_dry_run_affirmative():
    out = run_voice_session(
        utterance="create folder invoices",
        auto_confirm="yes",
        dry_run=True,
        enable_tts=False,
    )
    assert out["ok"] is True
    assert out["confirmation_prompt"] == "I'll create folder invoices, shall I proceed?"
    assert out["payload"]["command"] == "create_folder"
    assert out["payload"]["params"] == {"folder": "invoices"}


def test_offline_stt_vosk_wav_transcription_mock(tmp_path):
    wav_file = tmp_path / "sample.wav"
    with wave.open(str(wav_file), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)

    mock_rec = MagicMock()
    mock_rec.FinalResult.return_value = json.dumps({"text": "create folder reports"})
    model_dir = tmp_path / "vosk-model"
    model_dir.mkdir()

    with patch("voice_frontend.speech.HAS_VOSK", True), patch("voice_frontend.speech.vosk") as mv:
        mv.Model.return_value = object()
        mv.KaldiRecognizer.return_value = mock_rec
        stt = OfflineSTTEngine(model_dir=str(model_dir))
        assert stt.is_ready is True
        text = stt.transcribe_wav(str(wav_file))
    assert text == "create folder reports"


def test_voice_module_uses_zero_llm_libraries():
    for rel in (
        "voice_frontend/__init__.py",
        "voice_frontend/intent_classifier.py",
        "voice_frontend/speech.py",
        "voice_frontend/bridge.py",
        "voice_frontend/container_runner.py",
        "scripts/voice.py",
    ):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8").lower()
        for banned in ("openai", "anthropic", "ollama", "local_llm", "transformers"):
            assert banned not in txt, f"Found {banned} in {rel}"
