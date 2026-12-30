"""
tests/test_stage8_voice.py — Mocked edge-case tests for Stage 8 offline voice (faster-whisper + hysteresis VAD).
"""

import struct
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import handle_command, voice_layer
from scripts import win_assistant


def _pcm_constant(value: int, samples: int = 1024) -> bytes:
    return struct.pack(f"<{samples}h", *([value] * samples))


def _pcm_square(amp: int, samples: int = 1024) -> bytes:
    vals = [amp if (i // 8) % 2 == 0 else -amp for i in range(samples)]
    return struct.pack(f"<{samples}h", *vals)


def test_hysteresis_vad_preroll_and_dip_stability():
    vad = voice_layer.HysteresisVAD(tau_start=0.55, tau_end=0.35, end_silent_chunks=3, pre_roll_chunks=3)
    c0, c1, c2, c3, c4, c5, c6, c7 = [f"chunk{i}".encode() for i in range(8)]

    assert vad.feed(c0, 0.10) == (False, [], False)
    assert vad.feed(c1, 0.15) == (False, [], False)
    # Rising edge triggers speech and keeps pre-roll chunks (first syllable preserved).
    in_sp, emitted, ended = vad.feed(c2, 0.60)
    assert in_sp is True and ended is False
    assert emitted == [c0, c1, c2]

    # Brief dip BETWEEN tau_end (0.35) and tau_start (0.55) does NOT cut off speech.
    assert vad.feed(c3, 0.42) == (True, [c3], False)
    # Two silent chunks < end_silent_chunks (3) keep speech active.
    assert vad.feed(c4, 0.10) == (True, [c4], False)
    assert vad.feed(c5, 0.10) == (True, [c5], False)
    # Recovery resets silent streak.
    assert vad.feed(c6, 0.45) == (True, [c6], False)
    # Three consecutive silent chunks terminate cleanly.
    assert vad.feed(c7, 0.05) == (True, [c7], False)
    assert vad.feed(c7, 0.05) == (True, [c7], False)
    in_sp_end, _, ended_final = vad.feed(c7, 0.05)
    assert in_sp_end is False and ended_final is True


def test_dsp_silence_dc_offset_hum_and_clipped_audio():
    silence = _pcm_constant(0)
    dc_only = _pcm_constant(12000)
    low_hum = _pcm_square(120)
    loud_speech = _pcm_square(8000)
    clipped = _pcm_square(32767)

    assert voice_layer.estimate_speech_prob(silence) == 0.0
    assert voice_layer.estimate_speech_prob(dc_only) == 0.0
    assert voice_layer.estimate_speech_prob(low_hum) == 0.0
    assert voice_layer.estimate_speech_prob(loud_speech) >= 0.55
    assert voice_layer.estimate_speech_prob(clipped) == 1.0


def test_whisper_hallucination_and_repetition_filter():
    segs = [
        types.SimpleNamespace(text="Thank you for watching!", no_speech_prob=0.1, avg_logprob=-0.2),
        types.SimpleNamespace(text="hello hello hello hello", no_speech_prob=0.1, avg_logprob=-0.2),
        types.SimpleNamespace(text="open the door open the door open the door", no_speech_prob=0.1, avg_logprob=-0.2),
        types.SimpleNamespace(text="uhh maybe", no_speech_prob=0.80, avg_logprob=-1.5),
        types.SimpleNamespace(text="open calculator and do one plus two", no_speech_prob=0.05, avg_logprob=-0.2),
    ]
    assert voice_layer.filter_whisper_segments(segs) == "open calculator and do one plus two"


def test_confirm_bypasses_vad_and_handles_missing_or_corrupt_whisper(tmp_path):
    class _FakeStream:
        def __init__(self, *, callback, **_kw):
            self._cb = callback

        def __enter__(self):
            # Very short <1s utterance ("yes") chunk.
            self._cb(_pcm_square(6000, 1024), 1024, None, None)
            return self

        def __exit__(self, *_a):
            return False

    fake_sd = MagicMock()
    fake_sd.RawInputStream = _FakeStream

    with (
        patch.object(voice_layer, "HAS_SOUNDDEVICE", True),
        patch.object(voice_layer, "sd", fake_sd),
        patch.object(voice_layer, "HAS_FASTER_WHISPER", True),
        patch.object(voice_layer, "WhisperModel", MagicMock()),
        patch.object(voice_layer, "transcribe_pcm_whisper", return_value={"text": "yes", "confidence": 1.0, "error": None}),
        patch.object(voice_layer, "time") as m_time,
    ):
        # First call sets start=0.0; next loop check hits deadline=2.0 immediately after capturing short chunk.
        m_time.monotonic.side_effect = [0.0, 0.1, 2.5]
        res = voice_layer.listen_from_mic_whisper(is_confirm=True, beep=False)
    assert res["text"] == "yes"
    assert res["grammar"] == "whisper_confirm"
    assert res["error"] is None

    # Corrupt/missing Whisper model fails closed cleanly with zero disk dump.
    with (
        patch.object(voice_layer, "HAS_FASTER_WHISPER", True),
        patch.object(voice_layer, "WhisperModel", side_effect=RuntimeError("corrupt model")),
        patch.dict(voice_layer._WHISPER_MODEL_CACHE, {}, clear=True),
    ):
        bad = voice_layer.transcribe_pcm_whisper(_pcm_square(6000, 1024), model_name="missing")
    assert bad["text"] is None and "corrupt model" in bad["error"]

    # Disconnected microphone fails closed cleanly.
    bad_sd = MagicMock()
    bad_sd.RawInputStream.side_effect = OSError("no microphone found")
    with (
        patch.object(voice_layer, "HAS_SOUNDDEVICE", True),
        patch.object(voice_layer, "sd", bad_sd),
    ):
        pcm, _, _, err = voice_layer.capture_pcm_ram(beep=False)
    assert pcm == b"" and "no microphone found" in err


def test_whisper_dangerous_transcript_blocked_and_cli_flags(tmp_path):
    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        out = handle_command(
            "open cmd & del system32",
            log_path=tmp_path / "unk.jsonl",
            model_path=None,
        )
    assert out.ok is False and out.status == "blocked"
    mpopen.assert_not_called()

    with patch("agent.windows_assistant.voice_layer.run_voice_loop", return_value=0) as m_loop:
        rc = win_assistant.main([
            "--voice",
            "--stt", "vosk",
            "--whisper-model", "small",
            "--ptt",
            "--model-path", str(tmp_path / "absent.json"),
        ])
    assert rc == 0
    kw = m_loop.call_args.kwargs
    assert kw["stt"] == "vosk" and kw["whisper_model"] == "small" and kw["ptt"] is True
