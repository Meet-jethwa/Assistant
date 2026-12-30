"""
tests/test_stage7_voice.py — Unit tests for Stage 7 optional local voice TTS/STT layer.
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import (
    format_for_speech,
    handle_command,
    process_voice_transcript,
    speak_text,
    transcribe_wav_offline,
)
from scripts import win_assistant


def test_format_for_speech_and_windows_sapi_stdin():
    spoken = format_for_speech(
        "[LAUNCHED_VERIFIED] notepad.exe (process alive; pid=123) | safety=ALLOW"
    )
    assert spoken.startswith("notepad.exe")
    assert "[LAUNCHED_VERIFIED]" not in spoken
    assert "safety=ALLOW" not in spoken

    fake_run = MagicMock(return_value=MagicMock(returncode=0))
    with (
        patch("agent.windows_assistant.voice_layer.HAS_PYTTSX3", False),
        patch("agent.windows_assistant.voice_layer.os.name", "nt"),
        patch("agent.windows_assistant.voice_layer.subprocess.run", fake_run),
    ):
        res = speak_text("[DRY-RUN] Would launch notepad.exe | input='open notepad'")

    assert res["ok"] is True
    assert res["backend"] == "windows_sapi"
    # Verify text is passed via stdin (never interpolated into PowerShell args)
    assert fake_run.call_args.kwargs["input"] == "Would launch notepad.exe"
    assert fake_run.call_args.kwargs["shell"] is False


def test_voice_transcript_routes_through_exact_same_safety_and_confirm_gates(tmp_path):
    unknown_log = tmp_path / "unknown.jsonl"
    spoken_msgs = []

    # 1. Safe voice phrase routes + speaks feedback
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        turn_ok = process_voice_transcript(
            "open notepad",
            handler_fn=handle_command,
            speak_enabled=True,
            speak_fn=lambda msg: spoken_msgs.append(msg) or {"ok": True, "spoken": msg},
            dry_run=True,
            log_path=unknown_log,
            model_path=None,
        )
    mpopen.assert_not_called()
    assert turn_ok.outcome.ok is True
    assert len(spoken_msgs) == 1

    # 2. Voice "open cmd" STILL requires explicit [y/N] confirmation
    with (
        patch("agent.platform.windows_uia.subprocess.Popen") as mpopen,
        patch("builtins.input", return_value="n"),
    ):
        turn_cmd = process_voice_transcript(
            "open cmd",
            handler_fn=handle_command,
            speak_enabled=False,
            interactive=True,
            log_path=unknown_log,
            model_path=None,
        )
    mpopen.assert_not_called()
    assert turn_cmd.outcome.status == "cancelled"

    # 3. Dangerous voice phrase blocked before any execution
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        turn_blk = process_voice_transcript(
            "open cmd & del important",
            handler_fn=handle_command,
            speak_enabled=True,
            speak_fn=lambda msg: {"ok": True, "spoken": msg},
            log_path=unknown_log,
            model_path=None,
        )
    mpopen.assert_not_called()
    assert turn_blk.outcome.status == "blocked"


def test_transcribe_missing_and_cli_speak_text_mode_preserved(tmp_path, capsys):
    txt, err = transcribe_wav_offline(tmp_path / "missing.wav")
    assert txt is None
    assert "not found" in err.lower()

    wav = tmp_path / "test.wav"
    wav.write_bytes(b"RIFF")
    with patch("agent.windows_assistant.voice_layer.HAS_VOSK", False):
        txt2, err2 = transcribe_wav_offline(wav)
    assert txt2 is None
    assert "vosk" in err2.lower()

    no_model = str(tmp_path / "absent.joblib")
    unknown_log = tmp_path / "unknown.jsonl"
    mem_db = tmp_path / "mem.db"
    spoken = []
    with patch("agent.windows_assistant.voice_layer.speak_text", side_effect=lambda m: spoken.append(m) or {"ok": True}):
        rc = win_assistant.main([
            "--once", "open notepad",
            "--dry-run",
            "--speak",
            "--model-path", no_model,
            "--log-path", str(unknown_log),
            "--memory-path", str(mem_db),
        ])
    assert rc == 0
    assert len(spoken) == 1
    assert "Would launch notepad.exe" in capsys.readouterr().out
