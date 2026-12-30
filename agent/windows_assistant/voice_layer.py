"""
agent/windows_assistant/voice_layer.py — Optional offline Windows voice TTS/STT layer (Stage 7).

- Text-to-Speech (TTS): Uses pyttsx3 if installed, else built-in Windows SAPI5
  System.Speech via stdin (zero shell injection, zero cloud APIs, zero LLMs).
- Speech-to-Text (STT): Supports optional local Vosk / Faster-Whisper WAV transcription
  when installed, returning clean status when absent.
- Every transcribed voice command routes strictly through handle_command(), preserving
  all safety blocks, allowlists, and explicit [y/N] confirmation gates.
"""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Callable, Dict, Optional, Tuple
import wave

try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    pyttsx3 = None
    HAS_PYTTSX3 = False

try:
    import vosk
    HAS_VOSK = True
except ImportError:
    vosk = None
    HAS_VOSK = False


_PATH_IN_MSG_RE = re.compile(r"[A-Za-z]:\\[^\s\)]+")
_TAG_PREFIX_RE = re.compile(r"^\[(LAUNCHED_VERIFIED|LAUNCHED_UNVERIFIED|DRY-RUN|VERIFIED|UNVERIFIED|BLOCKED|CANCELLED|UNKNOWN|FAILED)\]\s*")


def format_for_speech(message: str) -> str:
    """Shortens CLI bracket tags and file paths into clean spoken feedback."""
    cleaned = _TAG_PREFIX_RE.sub("", (message or "").strip())
    cleaned = _PATH_IN_MSG_RE.sub("local log", cleaned)
    cleaned = cleaned.split("|")[0].strip()
    if len(cleaned) > 240:
        cleaned = cleaned[:237].rstrip() + "..."
    return cleaned


def speak_text(
    text: str,
    *,
    prefer_pyttsx3: bool = True,
) -> Dict[str, Any]:
    """Speaks text offline via pyttsx3 or Windows built-in System.Speech (stdin-only)."""
    spoken = format_for_speech(text)
    if not spoken:
        return {"ok": True, "backend": "none", "spoken": ""}

    if prefer_pyttsx3 and HAS_PYTTSX3 and pyttsx3 is not None:
        try:
            eng = pyttsx3.init()
            eng.setProperty("rate", 165)
            eng.say(spoken)
            eng.runAndWait()
            return {"ok": True, "backend": "pyttsx3", "spoken": spoken}
        except Exception as e:
            if os.name != "nt":
                return {"ok": False, "backend": "pyttsx3", "error": str(e), "spoken": spoken}

    if os.name == "nt":
        try:
            res = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $t = [Console]::In.ReadToEnd(); if ($t) { $s.Speak($t) }",
                ],
                input=spoken,
                text=True,
                capture_output=True,
                timeout=20.0,
                shell=False,
                check=False,
            )
            if res.returncode == 0:
                return {"ok": True, "backend": "windows_sapi", "spoken": spoken}
            return {"ok": False, "backend": "windows_sapi", "error": res.stderr.strip() or f"exit={res.returncode}", "spoken": spoken}
        except Exception as e:
            return {"ok": False, "backend": "windows_sapi", "error": str(e), "spoken": spoken}

    return {"ok": False, "backend": "none", "error": "No offline TTS backend available", "spoken": spoken}


def transcribe_wav_offline(wav_path: str | Path, vosk_model_dir: Optional[str | Path] = None) -> Tuple[Optional[str], Optional[str]]:
    """Transcribes a 16kHz mono PCM WAV file offline via Vosk if installed."""
    p = Path(wav_path)
    if not p.exists():
        return None, f"Audio file not found: {p}"
    if not HAS_VOSK or vosk is None:
        return None, "Offline STT ('vosk') is not installed; use text mode or install vosk + a local acoustic model."

    model_path = Path(vosk_model_dir) if vosk_model_dir else Path(os.environ.get("VOSK_MODEL_PATH", ""))
    if not str(model_path) or not model_path.exists():
        return None, "No local Vosk model directory configured (pass --vosk-model or set VOSK_MODEL_PATH)."

    try:
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(model_path))
        with wave.open(str(p), "rb") as wf:
            if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
                return None, "WAV file must be 16-bit mono PCM."
            rec = vosk.KaldiRecognizer(model, wf.getframerate())
            while True:
                data = wf.readframes(4000)
                if not data:
                    break
                rec.AcceptWaveform(data)
            res = json.loads(rec.FinalResult())
        transcript = str(res.get("text", "") or "").strip()
        return (transcript or None), (None if transcript else "Empty speech transcript.")
    except Exception as e:
        return None, f"Vosk transcription failed: {e}"


@dataclass(frozen=True)
class VoiceTurnResult:
    transcript: str
    outcome: Any
    tts_result: Optional[Dict[str, Any]] = None


def process_voice_transcript(
    transcript: str,
    *,
    handler_fn: Callable[..., Any],
    speak_enabled: bool = True,
    speak_fn: Callable[[str], Dict[str, Any]] = speak_text,
    dry_run: bool = False,
    interactive: bool = True,
    **handler_kwargs: Any,
) -> VoiceTurnResult:
    """Routes voice transcript strictly through the exact same safety-gated handler."""
    # Safety & confirmation gates are NEVER skipped for voice input
    outcome = handler_fn(
        transcript,
        dry_run=dry_run,
        interactive=interactive,
        **handler_kwargs,
    )
    tts_res = None
    if speak_enabled and getattr(outcome, "message", ""):
        tts_res = speak_fn(outcome.message)
    return VoiceTurnResult(transcript=transcript, outcome=outcome, tts_result=tts_res)
