"""
voice_frontend/speech.py — Host-side offline STT (Vosk) and TTS confirmation (pyttsx3 / SAPI5).

Zero cloud APIs and zero LLMs. Gracefully handles headless environments where audio
hardware or a local Vosk acoustic model directory is not present.
"""

import json
import os
import wave
from pathlib import Path
from typing import Callable, Optional

try:
    import vosk
    HAS_VOSK = True
except ImportError:
    vosk = None
    HAS_VOSK = False

try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    pyttsx3 = None
    HAS_PYTTSX3 = False


AFFIRMATIVE_WORDS = {"y", "yes", "yeah", "yep", "ok", "okay", "proceed", "confirm", "do it", "go ahead"}
NEGATIVE_WORDS = {"n", "no", "nope", "cancel", "abort", "stop", "negative"}


def is_affirmative(response: Optional[str]) -> bool:
    if not response:
        return False
    norm = response.strip().lower().strip(".,!?")
    return norm in AFFIRMATIVE_WORDS or any(norm.startswith(w + " ") for w in ("yes", "ok", "okay", "proceed", "confirm"))


def find_vosk_model_dir(explicit_path: Optional[str] = None) -> Optional[Path]:
    """Searches explicit arg, VOSK_MODEL_PATH env var, and ~/.cache/vosk for a local acoustic model."""
    candidates = []
    if explicit_path:
        candidates.append(Path(explicit_path))
    env_p = os.environ.get("VOSK_MODEL_PATH", "").strip()
    if env_p:
        candidates.append(Path(env_p))
    cache_root = Path.home() / ".cache" / "vosk"
    if cache_root.exists():
        for child in sorted(cache_root.iterdir()):
            if child.is_dir():
                candidates.append(child)
    for c in candidates:
        if c.exists() and c.is_dir():
            return c
    return None


class OfflineSTTEngine:
    """Offline Speech-to-Text engine backed by local Vosk KaldiRecognizer (no cloud, no LLM)."""

    def __init__(self, model_dir: Optional[str] = None):
        self.model_path = find_vosk_model_dir(model_dir)
        self.model = None
        if HAS_VOSK and self.model_path is not None:
            try:
                vosk.SetLogLevel(-1)
                self.model = vosk.Model(str(self.model_path))
            except Exception:
                self.model = None

    @property
    def is_ready(self) -> bool:
        return self.model is not None

    def transcribe_wav(self, wav_path: str) -> Optional[str]:
        """Transcribes a 16kHz mono PCM WAV file offline via Vosk."""
        if not self.is_ready:
            return None
        path = Path(wav_path)
        if not path.exists():
            raise FileNotFoundError(f"WAV file not found: {wav_path}")

        with wave.open(str(path), "rb") as wf:
            if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
                raise ValueError("WAV input for Vosk must be mono 16-bit PCM")
            rec = vosk.KaldiRecognizer(self.model, wf.getframerate())
            while True:
                data = wf.readframes(4000)
                if len(data) == 0:
                    break
                rec.AcceptWaveform(data)
            final = json.loads(rec.FinalResult())
            text = str(final.get("text", "")).strip()
            return text or None


class SpokenConfirmer:
    """Speaks confirmation prompts via pyttsx3 / Windows SAPI5 and collects yes/no decision."""

    def __init__(self, enable_tts: bool = True):
        self.tts_engine = None
        if enable_tts and HAS_PYTTSX3:
            try:
                self.tts_engine = pyttsx3.init()
                self.tts_engine.setProperty("rate", 165)
            except Exception:
                self.tts_engine = None

    def speak(self, text: str) -> str:
        """Speaks text aloud if TTS backend is available; always returns spoken string."""
        print(f"[Voice TTS] {text}")
        if self.tts_engine is not None:
            try:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            except Exception:
                pass
        return text

    def request_confirmation(
        self,
        prompt: str,
        response_fn: Optional[Callable[[], str]] = None,
    ) -> bool:
        """Speaks confirmation question and verifies explicit user consent."""
        self.speak(prompt)
        if response_fn is not None:
            reply = response_fn()
        else:
            try:
                reply = input("[Voice Confirm (yes/no)]: ")
            except EOFError:
                return False
        return is_affirmative(reply)
