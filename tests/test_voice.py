"""
tests/test_voice.py — Unit tests for offline VoiceInterface.
"""
import os
import tempfile
import pytest
from unittest.mock import MagicMock

from agent.voice import VoiceInterface


def test_voice_interface_init():
    voice = VoiceInterface(model_size="tiny.en", enable_tts=False)
    assert voice.model_size == "tiny.en"
    assert voice.tts_engine is None


def test_voice_interface_speak():
    voice = VoiceInterface(enable_tts=False)
    output = voice.speak("System ready.")
    assert output == "System ready."


def test_voice_interface_transcribe_missing_file():
    voice = VoiceInterface(enable_tts=False)
    res = voice.transcribe_audio_file("/non/existent/path.wav")
    assert res is None


def test_voice_interface_transcribe_mock_whisper():
    voice = VoiceInterface(enable_tts=False)
    mock_segment = MagicMock()
    mock_segment.text = "open text editor"

    mock_model = MagicMock()
    mock_model.transcribe = MagicMock(return_value=([mock_segment], None))
    voice.stt_model = mock_model

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = tmp.name

    try:
        with open(tmp_wav, "wb") as f:
            f.write(b"RIFF\x24\x00\x00\x00WAVEfmt ")

        text = voice.transcribe_audio_file(tmp_wav)
        assert text == "open text editor"
        mock_model.transcribe.assert_called_once()
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)


def test_voice_interface_listen_command_with_override():
    voice = VoiceInterface(enable_tts=False)
    mock_segment = MagicMock()
    mock_segment.text = "save file"

    mock_model = MagicMock()
    mock_model.transcribe = MagicMock(return_value=([mock_segment], None))
    voice.stt_model = mock_model

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = tmp.name

    try:
        with open(tmp_wav, "wb") as f:
            f.write(b"mock_audio_data")

        res = voice.listen_command(audio_file_override=tmp_wav)
        assert res == "save file"
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)

