"""
tests/test_stage7_voice.py — Unit tests for Stage 7 local voice input, spoken answers, and voice loop.
"""

import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import (
    format_for_speech,
    handle_command,
    listen_from_mic,
    process_voice_transcript,
    run_voice_loop,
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
    assert fake_run.call_args.kwargs["input"] == "Would launch notepad.exe"
    assert fake_run.call_args.kwargs["shell"] is False


def test_listen_from_mic_windows_sapi_parses_transcript():
    fake_run = MagicMock(return_value=MagicMock(returncode=0, stdout="  open notepad \n", stderr=""))
    with (
        patch("agent.windows_assistant.voice_layer.HAS_FASTER_WHISPER", False),
        patch("agent.windows_assistant.voice_layer.find_vosk_model_dir", return_value=None),
        patch("agent.windows_assistant.voice_layer.os.name", "nt"),
        patch("agent.windows_assistant.voice_layer.subprocess.run", fake_run),
    ):
        txt, err = listen_from_mic(timeout_s=5.0)
    assert err is None
    assert txt == "open notepad"
    assert fake_run.call_args.kwargs["shell"] is False

    # JSON diagnostic payload parsing
    json_run = MagicMock(
        return_value=MagicMock(
            returncode=0,
            stdout='{"text":"open calculator","confidence":0.42,"grammar":"commands","max_level":28,"speech_detected":true,"rejected_text":"","rejected_conf":0}',
            stderr="",
        )
    )
    with (
        patch("agent.windows_assistant.voice_layer.HAS_FASTER_WHISPER", False),
        patch("agent.windows_assistant.voice_layer.find_vosk_model_dir", return_value=None),
        patch("agent.windows_assistant.voice_layer.os.name", "nt"),
        patch("agent.windows_assistant.voice_layer.subprocess.run", json_run),
    ):
        txt2, err2 = listen_from_mic(timeout_s=5.0)
    assert err2 is None
    assert txt2 == "open calculator"


def test_vosk_model_discovery_and_priority(tmp_path):
    import json
    from agent.windows_assistant import voice_layer

    mdl = tmp_path / "vosk-model-small-en-us-0.15"
    (mdl / "am").mkdir(parents=True)
    (mdl / "conf").mkdir(parents=True)

    assert voice_layer.find_vosk_model_dir(mdl) == mdl
    with (
        patch.object(voice_layer, "HAS_FASTER_WHISPER", False),
        patch.object(voice_layer, "HAS_VOSK", True),
        patch.object(voice_layer, "HAS_SOUNDDEVICE", True),
        patch.object(voice_layer, "find_vosk_model_dir", return_value=mdl),
        patch.object(voice_layer, "listen_from_mic_vosk", return_value={"text": "open calculator", "error": None}) as m_vosk,
    ):
        info = voice_layer.listen_from_mic_detailed(timeout_s=5.0, choices_only=True)
    assert info["text"] == "open calculator"
    m_vosk.assert_called_once()
    assert m_vosk.call_args.kwargs["choices_only"] is True

    class _FakeStream:
        def __init__(self, *, callback, **_kw):
            self._cb = callback

        def __enter__(self):
            self._cb(b"\x00\x00" * 4, 4, None, None)
            return self

        def __exit__(self, *_a):
            return False

    fake_rec = MagicMock()
    fake_rec.AcceptWaveform.return_value = True
    fake_rec.Result.return_value = '{"text": "open notepad [unk]"}'
    fake_vosk = MagicMock()
    fake_vosk.KaldiRecognizer.return_value = fake_rec
    fake_sd = MagicMock()
    fake_sd.RawInputStream = _FakeStream

    with (
        patch.object(voice_layer, "HAS_FASTER_WHISPER", False),
        patch.object(voice_layer, "HAS_VOSK", True),
        patch.object(voice_layer, "HAS_SOUNDDEVICE", True),
        patch.object(voice_layer, "vosk", fake_vosk),
        patch.object(voice_layer, "sd", fake_sd),
        patch.object(voice_layer, "_get_vosk_model", return_value=MagicMock()),
        patch.object(voice_layer.time, "sleep") as m_sleep,
    ):
        res_cmd = voice_layer.listen_from_mic_vosk(model_path=mdl, choices=("open notepad",), choices_only=True, beep=False)
        res_open = voice_layer.listen_from_mic_vosk(model_path=mdl, choices=("open notepad",), choices_only=False, beep=True)

    assert res_cmd["text"] == "open notepad"
    assert res_cmd["grammar"] == "vosk_cmd"
    assert json.loads(fake_vosk.KaldiRecognizer.call_args_list[0].args[2]) == ["open notepad", "[unk]"]
    assert res_open["grammar"] == "vosk"
    assert len(fake_vosk.KaldiRecognizer.call_args_list[1].args) == 2
    m_sleep.assert_called_once_with(0.25)


def test_run_voice_loop_asks_what_to_do_confirms_aloud_and_avoids_terminal_output(tmp_path, capsys):
    unknown_log = tmp_path / "unknown.jsonl"
    spoken = []
    # Spoken turns:
    # 1. "open notepad" -> launched
    # 2. "open cmd" -> confirmation prompt -> "yes" -> launches cmd.exe
    # 3. "open cmd and del C:\\secret" -> blocked aloud (confirm not even called!)
    # 4. "exit" -> Goodbye
    mic_turns = iter([
        ("open notepad", None),
        ("open calculator", None),
        ("open cmd", None),
        ("yes", None),
        ("open cmd & del important", None),
        ("exit", None),
    ])

    proc_mock = MagicMock()
    proc_mock.pid = 4242
    proc_mock.poll.return_value = None

    with (
        patch("agent.platform.windows_uia.subprocess.Popen", return_value=proc_mock),
        patch("agent.windows_assistant.verifier.time.sleep"),
    ):
        rc = run_voice_loop(
            handler_fn=handle_command,
            listen_fn=lambda **_: next(mic_turns),
            speak_fn=lambda m: spoken.append(m) or {"ok": True, "spoken": m},
            show_text=False,
            log_path=unknown_log,
            model_path=None,
            outcome_log_path=tmp_path / "outcomes.jsonl",
            probe_fn=lambda: {4242: "notepad.exe", 5353: "calculatorapp.exe"},
        )

    assert rc == 0
    # Terminal stays clean when show_text=False
    assert capsys.readouterr().out == ""
    assert any("What should I do?" in s for s in spoken)
    assert any("Notepad is open." in s for s in spoken)
    assert any("Calculator is open." in s for s in spoken)
    assert any("Command Prompt is open." in s for s in spoken)
    assert any("Opening Command Prompt needs confirmation." in s and "Say yes or no" in s for s in spoken)
    assert any("blocked for safety" in s for s in spoken)
    assert all("\\bcmd" not in s and "intent=" not in s and "pid=" not in s for s in spoken)
    assert spoken[-1] == "Goodbye."


def test_voice_silence_timeout_and_spoken_denial(tmp_path):
    unknown_log = tmp_path / "unknown.jsonl"
    spoken = []
    # Turn 1: open cmd -> spoken "no" -> cancelled!
    # Turn 2, 3, 4: silence -> exits cleanly after 3 empty turns
    mic_turns = iter([
        ("open cmd", None),
        ("no", None),
        (None, None),
        (None, None),
        (None, None),
    ])

    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        rc = run_voice_loop(
            handler_fn=handle_command,
            listen_fn=lambda **_: next(mic_turns),
            speak_fn=lambda m: spoken.append(m) or {"ok": True, "spoken": m},
            max_empty_turns=3,
            log_path=unknown_log,
            model_path=None,
        )

    assert rc == 0
    mpopen.assert_not_called()
    assert any("Okay, cancelled." in s for s in spoken)
    assert any("Going to sleep" in s for s in spoken)


def test_voice_transcript_and_cli_voice_flag(tmp_path, capsys):
    unknown_log = tmp_path / "unknown.jsonl"
    txt, err = transcribe_wav_offline(tmp_path / "missing.wav")
    assert txt is None and "not found" in err.lower()

    spoken = []
    with (
        patch("agent.windows_assistant.voice_layer.listen_from_mic_detailed", return_value={"text": "exit", "error": None}),
        patch("agent.windows_assistant.voice_layer.speak_text", side_effect=lambda m: spoken.append(m) or {"ok": True}),
    ):
        rc = win_assistant.main([
            "--voice",
            "--model-path", str(tmp_path / "absent.joblib"),
            "--log-path", str(unknown_log),
            "--memory-path", str(tmp_path / "mem.db"),
        ])

    assert rc == 0
    out_default = capsys.readouterr().out
    assert "[Voice You>]: exit" in out_default
    assert "[Assistant]:" in out_default
    assert any("What should I do?" in m for m in spoken)
    assert spoken[-1] == "Goodbye."

    # --quiet-terminal keeps terminal completely silent
    spoken_q = []
    with (
        patch("agent.windows_assistant.voice_layer.listen_from_mic_detailed", return_value={"text": "exit", "error": None}),
        patch("agent.windows_assistant.voice_layer.speak_text", side_effect=lambda m: spoken_q.append(m) or {"ok": True}),
    ):
        rc_q = win_assistant.main([
            "--voice",
            "--quiet-terminal",
            "--model-path", str(tmp_path / "absent.joblib"),
            "--log-path", str(unknown_log),
            "--memory-path", str(tmp_path / "mem.db"),
        ])
    assert rc_q == 0
    assert capsys.readouterr().out == ""
