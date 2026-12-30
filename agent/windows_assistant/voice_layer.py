"""
agent/windows_assistant/voice_layer.py — Offline Windows voice input + voice answer loop (Stage 7).

- Speech-to-Text (STT): Built-in Windows System.Speech.Recognition mic input (offline, zero extra deps)
  with optional local Vosk WAV support.
- Text-to-Speech (TTS): Built-in Windows SAPI5 System.Speech via stdin (zero shell injection, zero COM crashes)
  with pyttsx3 fallback on non-Windows or opt-in.
- Interactive Voice Loop (`--voice`): Asks "What should I do?", listens on mic, routes every command
  strictly through handle_command(), confirms risky actions aloud via spoken yes/no, and speaks replies
  without relying on terminal output.
"""

import array
from collections import deque
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import wave

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    np = None
    HAS_NUMPY = False

try:
    from faster_whisper import WhisperModel
    HAS_FASTER_WHISPER = True
except ImportError:
    WhisperModel = None
    HAS_FASTER_WHISPER = False

try:
    import silero_vad  # noqa: F401
    HAS_SILERO_VAD = True
except ImportError:
    HAS_SILERO_VAD = False

try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    pyttsx3 = None
    HAS_PYTTSX3 = False

try:
    import sounddevice as sd
    HAS_SOUNDDEVICE = True
except ImportError:
    sd = None
    HAS_SOUNDDEVICE = False

try:
    import vosk
    HAS_VOSK = True
except ImportError:
    vosk = None
    HAS_VOSK = False

DEFAULT_VOSK_MODELS_DIR = Path(__file__).resolve().parents[2] / "models" / "vosk"
_VOSK_MODEL_CACHE: Dict[str, Any] = {}
_WHISPER_MODEL_CACHE: Dict[Tuple[str, str], Any] = {}

_PHANTOM_SILENCE_PHRASES = (
    "thank you for watching",
    "thanks for watching",
    "please subscribe",
    "subtitles by",
    "translated by",
    "amara.org",
)


_PATH_IN_MSG_RE = re.compile(r"[A-Za-z]:\\[^\s\)]+")
_TAG_PREFIX_RE = re.compile(
    r"^\[(LAUNCHED_VERIFIED|LAUNCHED_UNVERIFIED|DRY-RUN|VERIFIED|UNVERIFIED|BLOCKED|CANCELLED|UNKNOWN|FAILED)\]\s*"
)

_APP_LABELS: Dict[str, str] = {
    "open_notepad": "Notepad",
    "open_calculator": "Calculator",
    "open_explorer": "File Explorer",
    "open_cmd": "Command Prompt",
}

DEFAULT_VOICE_PHRASES: Tuple[str, ...] = (
    "open notepad",
    "notepad",
    "open calculator",
    "launch calculator",
    "start calculator",
    "open calc",
    "calculator",
    "open explorer",
    "open file explorer",
    "explorer",
    "open cmd",
    "open command prompt",
    "command prompt",
    "list windows",
    "focus notepad",
    "focus calculator",
    "focus explorer",
    "index docs",
    "memory list",
    "history",
    "help",
    "what can you do",
    "exit",
    "quit",
    "stop",
    "goodbye",
)
YES_NO_PHRASES: Tuple[str, ...] = ("yes", "yeah", "yep", "confirm", "proceed", "no", "nope", "cancel", "stop")
AFFIRMATIVE_WORDS = {"yes", "yeah", "yep", "confirm", "proceed", "sure"}
VOICE_STOP_PHRASES = {"stop listening", "goodbye", "bye", "exit", "quit", "stop"}

_LISTEN_PS_SCRIPT = """
$cfg = [Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine
$state = [hashtable]::Synchronized(@{
    maxLevel = 0
    speechDetected = $false
    rejectedText = ''
    rejectedConf = 0.0
})
try {
    $choices = New-Object System.Speech.Recognition.Choices ([string[]]$cfg.choices)
    $gb = New-Object System.Speech.Recognition.GrammarBuilder $choices
    $gCmd = New-Object System.Speech.Recognition.Grammar $gb
    $gCmd.Name = 'commands'
    $gCmd.Priority = 1
    $gCmd.Weight = 1.0
    $rec.LoadGrammar($gCmd)
    if (-not $cfg.choices_only) {
        $gDict = New-Object System.Speech.Recognition.DictationGrammar
        $gDict.Name = 'dictation'
        $gDict.Priority = 0
        $gDict.Weight = 0.10
        $rec.LoadGrammar($gDict)
    }
    $rec.InitialSilenceTimeout = [TimeSpan]::FromSeconds([double]$cfg.timeout_s)
    $rec.BabbleTimeout = [TimeSpan]::FromSeconds(5.0)
    $rec.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.7)
    $rec.EndSilenceTimeoutAmbiguous = [TimeSpan]::FromSeconds(0.9)
    $rec.SetInputToDefaultAudioDevice()
    Register-ObjectEvent -InputObject $rec -EventName AudioLevelUpdated -MessageData $state -Action {
        if ($EventArgs.AudioLevel -gt $Event.MessageData.maxLevel) {
            $Event.MessageData.maxLevel = $EventArgs.AudioLevel
        }
    } | Out-Null
    Register-ObjectEvent -InputObject $rec -EventName SpeechDetected -MessageData $state -Action {
        $Event.MessageData.speechDetected = $true
    } | Out-Null
    Register-ObjectEvent -InputObject $rec -EventName SpeechRecognitionRejected -MessageData $state -Action {
        if ($EventArgs.Result -and $EventArgs.Result.Text) {
            $Event.MessageData.rejectedText = $EventArgs.Result.Text.Trim()
            $Event.MessageData.rejectedConf = [double]$EventArgs.Result.Confidence
        }
    } | Out-Null
    if ($cfg.beep) {
        try { [Console]::Beep(880, 80) } catch {}
    }
    $res = $rec.Recognize([TimeSpan]::FromSeconds([double]$cfg.timeout_s + 2.0))
    $text = ''
    $conf = 0.0
    $gram = ''
    $accepted = $false
    if ($null -ne $res -and $res.Text) {
        $text = $res.Text.Trim()
        $conf = [double]$res.Confidence
        $gram = if ($res.Grammar -and $res.Grammar.Name) { $res.Grammar.Name } else { '' }
        # Strict threshold on yes/no confirmation; relaxed on safe command grammar (cmd.exe still asks yes/no).
        $minConf = if ($cfg.is_confirm) { 0.25 } elseif ($gram -eq 'commands') { 0.05 } else { 0.25 }
        if ($conf -ge $minConf) {
            $accepted = $true
        } else {
            $state.rejectedText = $text
            $state.rejectedConf = $conf
            $text = ''
        }
    }
    @{
        text = if ($accepted) { $text } else { '' }
        confidence = [math]::Round($conf, 3)
        grammar = $gram
        max_level = $state.maxLevel
        speech_detected = $state.speechDetected
        rejected_text = $state.rejectedText
        rejected_conf = [math]::Round($state.rejectedConf, 3)
    } | ConvertTo-Json -Compress
} finally {
    Get-EventSubscriber | Unregister-Event -ErrorAction SilentlyContinue
    $rec.Dispose()
}
""".strip()


def format_for_speech(message: str) -> str:
    """Shortens CLI bracket tags and file paths into clean spoken feedback."""
    cleaned = _TAG_PREFIX_RE.sub("", (message or "").strip())
    cleaned = _PATH_IN_MSG_RE.sub("local log", cleaned)
    cleaned = cleaned.split("|")[0].strip()
    cleaned = " ".join(cleaned.splitlines())
    if len(cleaned) > 260:
        cleaned = cleaned[:257].rstrip() + "..."
    return cleaned


def speak_text(
    text: str,
    *,
    prefer_pyttsx3: bool = False,
) -> Dict[str, Any]:
    """Speaks text offline via Windows System.Speech SAPI5 (stdin-only) or pyttsx3."""
    spoken = format_for_speech(text)
    if not spoken:
        return {"ok": True, "backend": "none", "spoken": ""}

    if (prefer_pyttsx3 or os.name != "nt") and HAS_PYTTSX3 and pyttsx3 is not None:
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
                timeout=25.0,
                shell=False,
                check=False,
            )
            if res.returncode == 0:
                return {"ok": True, "backend": "windows_sapi", "spoken": spoken}
            return {"ok": False, "backend": "windows_sapi", "error": res.stderr.strip() or f"exit={res.returncode}", "spoken": spoken}
        except Exception as e:
            return {"ok": False, "backend": "windows_sapi", "error": str(e), "spoken": spoken}

    return {"ok": False, "backend": "none", "error": "No offline TTS backend available", "spoken": spoken}


def _is_valid_vosk_model_dir(path: Path) -> bool:
    return path.is_dir() and (path / "am").is_dir() and (path / "conf").is_dir()


def find_vosk_model_dir(explicit_path: Optional[str | Path] = None) -> Optional[Path]:
    """Finds a local offline Vosk model dir from explicit arg, env var, models/vosk/, or ~/.cache/vosk/."""
    candidates = []
    if explicit_path:
        candidates.append(Path(explicit_path))
    env_p = os.environ.get("VOSK_MODEL_PATH", "").strip()
    if env_p:
        candidates.append(Path(env_p))
    for root in (DEFAULT_VOSK_MODELS_DIR, Path.home() / ".cache" / "vosk"):
        if root.is_dir():
            candidates.append(root)
            for child in sorted(root.iterdir()):
                if child.is_dir():
                    candidates.append(child)
    for cand in candidates:
        if _is_valid_vosk_model_dir(cand):
            return cand
    return None


def _get_vosk_model(model_path: Path) -> Any:
    key = str(model_path.resolve())
    if key not in _VOSK_MODEL_CACHE:
        vosk.SetLogLevel(-1)
        _VOSK_MODEL_CACHE[key] = vosk.Model(key)
    return _VOSK_MODEL_CACHE[key]


def listen_from_mic_vosk(
    *,
    model_path: Path,
    timeout_s: float = 10.0,
    choices: Sequence[str] = DEFAULT_VOICE_PHRASES,
    choices_only: bool = True,
    is_confirm: bool = False,
    beep: bool = True,
    samplerate: int = 16000,
    blocksize: int = 4000,
) -> Dict[str, Any]:
    """Listens once on the default mic using offline Vosk + sounddevice."""
    if not HAS_VOSK or vosk is None:
        return {"text": None, "error": "vosk is not installed."}
    if not HAS_SOUNDDEVICE or sd is None:
        return {"text": None, "error": "sounddevice is not installed."}

    try:
        model = _get_vosk_model(model_path)
        if is_confirm or choices_only:
            grammar = json.dumps(list(choices) + ["[unk]"])
            rec = vosk.KaldiRecognizer(model, samplerate, grammar)
        else:
            rec = vosk.KaldiRecognizer(model, samplerate)
    except Exception as e:
        return {"text": None, "error": f"Failed to initialize Vosk recognizer: {e}"}

    audio_q: "queue.Queue[bytes]" = queue.Queue()

    def _callback(indata, _frames, _time_info, _status) -> None:
        audio_q.put(bytes(indata))

    max_level = 0
    heard_any = False
    final_text = ""
    if beep:
        # Short guard pause so TTS speaker tail does not trigger the mic.
        time.sleep(0.25)
    start = time.monotonic()
    last_speech_t = start
    deadline = start + max(1.0, float(timeout_s))
    max_utterance_s = max(1.0, float(timeout_s)) + 6.0

    try:
        with sd.RawInputStream(
            samplerate=samplerate,
            blocksize=blocksize,
            dtype="int16",
            channels=1,
            callback=_callback,
        ):
            if beep and os.name == "nt":
                try:
                    import winsound
                    winsound.Beep(880, 70)
                except Exception:
                    pass
            while True:
                now = time.monotonic()
                if not heard_any and now >= deadline:
                    break
                if heard_any and (now - last_speech_t >= 1.8 or now >= start + max_utterance_s):
                    break
                try:
                    chunk = audio_q.get(timeout=0.3)
                except queue.Empty:
                    continue

                samples = array.array("h")
                samples.frombytes(chunk)
                if samples:
                    peak = max(abs(s) for s in samples)
                    if peak > max_level:
                        max_level = peak

                if rec.AcceptWaveform(chunk):
                    res = json.loads(rec.Result())
                    txt = " ".join(str(res.get("text", "") or "").replace("[unk]", " ").split())
                    if txt:
                        final_text = txt
                        heard_any = True
                        break
                else:
                    partial = str(json.loads(rec.PartialResult()).get("partial", "") or "").strip()
                    if partial and partial != "[unk]":
                        heard_any = True
                        last_speech_t = time.monotonic()

        if not final_text:
            res = json.loads(rec.FinalResult())
            final_text = " ".join(str(res.get("text", "") or "").replace("[unk]", " ").split())
    except Exception as e:
        return {"text": None, "error": f"Vosk microphone error: {e}"}

    return {
        "text": final_text or None,
        "confidence": 1.0 if final_text else 0.0,
        "grammar": "vosk_confirm" if is_confirm else ("vosk_cmd" if choices_only else "vosk"),
        "max_level": max_level,
        "speech_detected": bool(heard_any or final_text),
        "rejected_text": "",
        "rejected_conf": 0.0,
        "error": None,
    }


def pcm16_rms_and_peak(chunk: bytes) -> Tuple[float, int, float]:
    """Computes (ac_rms, peak_abs, dc_mean) for 16-bit mono PCM bytes strictly in RAM."""
    if not chunk or len(chunk) < 2:
        return 0.0, 0, 0.0
    usable = chunk[: len(chunk) - (len(chunk) % 2)]
    samples = array.array("h")
    samples.frombytes(usable)
    n = len(samples)
    if n == 0:
        return 0.0, 0, 0.0
    mean = sum(samples) / float(n)
    ac_sq = sum((s - mean) ** 2 for s in samples) / float(n)
    peak = max(abs(s) for s in samples)
    return math.sqrt(ac_sq), int(peak), mean


def estimate_speech_prob(chunk: bytes, noise_floor: float = 250.0) -> float:
    """Maps AC RMS energy above noise floor to [0.0, 1.0] (pure DC offset -> 0.0)."""
    ac_rms, _peak, _mean = pcm16_rms_and_peak(chunk)
    floor = max(50.0, float(noise_floor))
    if ac_rms <= floor:
        return 0.0
    # Smoothly saturate around ~6x noise floor without letting hum exceed tau_start.
    return min(1.0, (ac_rms - floor) / (floor * 5.0))


class HysteresisVAD:
    """Dual-threshold hysteresis VAD with pre-roll ring buffer (~250ms at 64ms chunks)."""

    def __init__(
        self,
        *,
        tau_start: float = 0.55,
        tau_end: float = 0.35,
        end_silent_chunks: int = 4,
        pre_roll_chunks: int = 4,
    ):
        if tau_start <= tau_end:
            raise ValueError("HysteresisVAD requires tau_start > tau_end.")
        self.tau_start = float(tau_start)
        self.tau_end = float(tau_end)
        self.end_silent_chunks = max(1, int(end_silent_chunks))
        self.pre_roll: "deque[bytes]" = deque(maxlen=max(1, int(pre_roll_chunks)))
        self.in_speech = False
        self.silent_streak = 0

    def feed(self, chunk: bytes, prob: float) -> Tuple[bool, List[bytes], bool]:
        """Returns (in_speech_after, emitted_chunks, utterance_ended)."""
        p = max(0.0, min(1.0, float(prob)))
        if not self.in_speech:
            self.pre_roll.append(chunk)
            if p >= self.tau_start:
                self.in_speech = True
                self.silent_streak = 0
                emitted = list(self.pre_roll)
                self.pre_roll.clear()
                return True, emitted, False
            return False, [], False

        if p <= self.tau_end:
            self.silent_streak += 1
            if self.silent_streak >= self.end_silent_chunks:
                self.in_speech = False
                self.silent_streak = 0
                return False, [chunk], True
        else:
            self.silent_streak = 0
        return True, [chunk], False


def _has_excessive_repetition(text: str) -> bool:
    words = text.lower().split()
    if len(words) >= 4:
        run = 1
        for i in range(1, len(words)):
            run = run + 1 if words[i] == words[i - 1] else 1
            if run >= 4:
                return True
    for n in (2, 3):
        if len(words) >= n * 3:
            for i in range(0, len(words) - n * 3 + 1):
                unit = words[i:i + n]
                if words[i + n:i + 2 * n] == unit and words[i + 2 * n:i + 3 * n] == unit:
                    return True
    return False


def filter_whisper_segments(segments: Sequence[Any]) -> str:
    """Drops high no-speech, low log-prob, phantom silence, and repetitive Whisper segments."""
    kept: List[str] = []
    for seg in segments:
        txt = " ".join(str(getattr(seg, "text", "") or "").strip().split())
        if not txt:
            continue
        no_speech = float(getattr(seg, "no_speech_prob", 0.0) or 0.0)
        avg_lp = float(getattr(seg, "avg_logprob", 0.0) or 0.0)
        lower = txt.lower().strip(".,!? ")
        if no_speech > 0.65 and avg_lp < -1.0:
            continue
        if any(p in lower for p in _PHANTOM_SILENCE_PHRASES):
            continue
        if lower in {"you", "thank you", "bye"} and no_speech > 0.45:
            continue
        if _has_excessive_repetition(txt):
            continue
        kept.append(txt)
    return " ".join(kept).strip()


def _get_whisper_model(model_name: str = "base", compute_type: str = "int8") -> Any:
    key = (str(model_name), str(compute_type))
    if key not in _WHISPER_MODEL_CACHE:
        _WHISPER_MODEL_CACHE[key] = WhisperModel(model_name, device="cpu", compute_type=compute_type)
    return _WHISPER_MODEL_CACHE[key]


def transcribe_pcm_whisper(
    pcm_bytes: bytes,
    *,
    model_name: str = "base",
    compute_type: str = "int8",
    language: str = "en",
) -> Dict[str, Any]:
    """Transcribes 16kHz mono int16 PCM strictly from RAM using offline faster-whisper (int8)."""
    if not HAS_FASTER_WHISPER or WhisperModel is None:
        return {"text": None, "error": "faster-whisper is not installed."}
    if not pcm_bytes or len(pcm_bytes) < 2:
        return {"text": None, "error": None, "confidence": 0.0}

    usable = pcm_bytes[: len(pcm_bytes) - (len(pcm_bytes) % 2)]
    try:
        model = _get_whisper_model(model_name=model_name, compute_type=compute_type)
        if HAS_NUMPY and np is not None:
            audio = np.frombuffer(usable, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            samples = array.array("h")
            samples.frombytes(usable)
            audio = [s / 32768.0 for s in samples]
        segments, _info = model.transcribe(
            audio,
            language=language,
            beam_size=1,
            temperature=(0.0, 0.2, 0.4, 0.6, 0.8, 1.0),
            vad_filter=False,
            condition_on_previous_text=False,
        )
        text = filter_whisper_segments(list(segments))
        return {"text": text or None, "confidence": 1.0 if text else 0.0, "error": None}
    except Exception as e:
        return {"text": None, "error": f"Whisper transcription failed: {e}"}


def capture_pcm_ram(
    *,
    timeout_s: float = 10.0,
    confirm_duration_s: float = 2.0,
    is_confirm: bool = False,
    ptt: bool = False,
    beep: bool = True,
    samplerate: int = 16000,
    blocksize: int = 1024,
    vad: Optional[HysteresisVAD] = None,
    prob_fn: Optional[Callable[[bytes], float]] = None,
) -> Tuple[bytes, int, bool, Optional[str]]:
    """Captures 16kHz mono int16 PCM strictly in RAM (bypasses VAD for short confirmations)."""
    if not HAS_SOUNDDEVICE or sd is None:
        return b"", 0, False, "sounddevice is not installed."

    audio_q: "queue.Queue[bytes]" = queue.Queue()

    def _cb(indata, _frames, _time_info, _status) -> None:
        audio_q.put(bytes(indata))

    if beep:
        time.sleep(0.25)

    frames: List[bytes] = []
    max_level = 0
    speech_detected = False
    active_vad = None if (is_confirm or ptt) else (vad or HysteresisVAD())
    score_fn = prob_fn or estimate_speech_prob
    start = time.monotonic()
    deadline = start + (max(0.5, float(confirm_duration_s)) if is_confirm else max(1.0, float(timeout_s)))
    max_utterance_s = max(1.0, float(timeout_s)) + 6.0

    try:
        with sd.RawInputStream(
            samplerate=samplerate,
            blocksize=blocksize,
            dtype="int16",
            channels=1,
            callback=_cb,
        ):
            if beep and os.name == "nt":
                try:
                    import winsound
                    winsound.Beep(880, 70)
                except Exception:
                    pass
            while True:
                now = time.monotonic()
                if is_confirm:
                    if now >= deadline:
                        break
                elif ptt:
                    if now >= deadline:
                        break
                else:
                    if not speech_detected and now >= deadline:
                        break
                    if speech_detected and now >= start + max_utterance_s:
                        break
                try:
                    chunk = audio_q.get(timeout=0.25)
                except queue.Empty:
                    continue

                ac_rms, peak, _ = pcm16_rms_and_peak(chunk)
                if peak > max_level:
                    max_level = peak

                if is_confirm or ptt:
                    frames.append(chunk)
                    if ac_rms > 250.0:
                        speech_detected = True
                    continue

                assert active_vad is not None
                in_sp, emitted, ended = active_vad.feed(chunk, score_fn(chunk))
                if emitted:
                    frames.extend(emitted)
                if in_sp or emitted:
                    speech_detected = True
                if ended:
                    break
    except Exception as e:
        return b"", max_level, speech_detected, f"Microphone capture error: {e}"

    return b"".join(frames), max_level, speech_detected, None


def listen_from_mic_whisper(
    *,
    timeout_s: float = 10.0,
    is_confirm: bool = False,
    ptt: bool = False,
    beep: bool = True,
    whisper_model: str = "base",
) -> Dict[str, Any]:
    """Listens strictly in RAM and transcribes offline with faster-whisper (int8)."""
    if not HAS_FASTER_WHISPER or WhisperModel is None:
        return {"text": None, "error": "faster-whisper is not installed."}
    if not HAS_SOUNDDEVICE or sd is None:
        return {"text": None, "error": "sounddevice is not installed."}

    pcm, max_level, speech_detected, cap_err = capture_pcm_ram(
        timeout_s=timeout_s,
        is_confirm=is_confirm,
        ptt=ptt,
        beep=beep,
    )
    if cap_err:
        return {"text": None, "error": cap_err, "max_level": max_level, "speech_detected": speech_detected}
    if not speech_detected and not is_confirm:
        return {
            "text": None,
            "confidence": 0.0,
            "grammar": "whisper_vad",
            "max_level": max_level,
            "speech_detected": False,
            "rejected_text": "",
            "rejected_conf": 0.0,
            "error": None,
        }

    res = transcribe_pcm_whisper(pcm, model_name=whisper_model, compute_type="int8")
    return {
        "text": res.get("text"),
        "confidence": float(res.get("confidence", 0.0) or 0.0),
        "grammar": "whisper_confirm" if is_confirm else ("whisper_ptt" if ptt else "whisper_vad"),
        "max_level": max_level,
        "speech_detected": speech_detected,
        "rejected_text": "",
        "rejected_conf": 0.0,
        "error": res.get("error"),
    }


def listen_from_mic_detailed(
    *,
    timeout_s: float = 10.0,
    choices: Sequence[str] = DEFAULT_VOICE_PHRASES,
    choices_only: bool = True,
    is_confirm: bool = False,
    beep: bool = True,
    vosk_model_dir: Optional[str | Path] = None,
    stt: str = "auto",
    whisper_model: str = "base",
    ptt: bool = False,
) -> Dict[str, Any]:
    """Listens once on mic via faster-whisper (when requested/installed), Vosk, or Windows SAPI5."""
    mode = (stt or "auto").strip().lower()
    if mode == "whisper" or (mode == "auto" and HAS_FASTER_WHISPER and HAS_SOUNDDEVICE):
        return listen_from_mic_whisper(
            timeout_s=timeout_s,
            is_confirm=is_confirm,
            ptt=ptt,
            beep=beep,
            whisper_model=whisper_model,
        )

    if mode in ("auto", "vosk") and HAS_VOSK and HAS_SOUNDDEVICE:
        model_path = find_vosk_model_dir(vosk_model_dir)
        if model_path is not None:
            return listen_from_mic_vosk(
                model_path=model_path,
                timeout_s=timeout_s,
                choices=choices,
                choices_only=choices_only,
                is_confirm=is_confirm,
                beep=beep,
            )
        if mode == "vosk":
            return {"text": None, "error": "No local Vosk model directory configured."}
    elif mode == "vosk":
        return {"text": None, "error": "vosk and/or sounddevice are not installed."}

    if os.name != "nt":
        return {"text": None, "error": "Built-in SAPI5 microphone listening is only available on Windows."}

    cfg = json.dumps({
        "timeout_s": max(1.0, float(timeout_s)),
        "choices": list(choices),
        "choices_only": bool(choices_only),
        "is_confirm": bool(is_confirm),
        "beep": bool(beep),
    })
    try:
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", _LISTEN_PS_SCRIPT],
            input=cfg,
            text=True,
            capture_output=True,
            timeout=float(timeout_s) + 10.0,
            shell=False,
            check=False,
        )
        if res.returncode != 0:
            err = res.stderr.strip() or f"Speech recognizer failed (exit={res.returncode})"
            return {"text": None, "error": err}
        raw = (res.stdout or "").strip()
        if raw.startswith("{"):
            data = json.loads(raw)
            txt = " ".join(str(data.get("text", "") or "").strip().split())
            data["text"] = txt or None
            data["error"] = None
            return data
        txt = " ".join(raw.split())
        return {"text": txt or None, "error": None}
    except Exception as e:
        return {"text": None, "error": f"Microphone listener failed: {e}"}


def listen_from_mic(
    *,
    timeout_s: float = 10.0,
    choices: Sequence[str] = DEFAULT_VOICE_PHRASES,
    choices_only: bool = False,
    beep: bool = True,
) -> Tuple[Optional[str], Optional[str]]:
    """Listens once on the Windows microphone using built-in offline SAPI5 recognizer."""
    info = listen_from_mic_detailed(
        timeout_s=timeout_s,
        choices=choices,
        choices_only=choices_only,
        beep=beep,
    )
    return info.get("text"), info.get("error")


def transcribe_wav_offline(wav_path: str | Path, vosk_model_dir: Optional[str | Path] = None) -> Tuple[Optional[str], Optional[str]]:
    """Transcribes a 16kHz mono PCM WAV file offline via Vosk if installed."""
    p = Path(wav_path)
    if not p.exists():
        return None, f"Audio file not found: {p}"
    if not HAS_VOSK or vosk is None:
        return None, "Offline STT ('vosk') is not installed; use --voice on Windows or pass a local Vosk model."

    model_path = find_vosk_model_dir(vosk_model_dir)
    if model_path is None:
        return None, "No local Vosk model directory configured (place model in models/vosk/ or pass --vosk-model)."

    try:
        model = _get_vosk_model(model_path)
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
    speak_fn: Optional[Callable[[str], Dict[str, Any]]] = None,
    dry_run: bool = False,
    interactive: bool = True,
    **handler_kwargs: Any,
) -> VoiceTurnResult:
    """Routes voice transcript strictly through the exact same safety-gated handler."""
    speak_impl = speak_fn or speak_text
    outcome = handler_fn(
        transcript,
        dry_run=dry_run,
        interactive=interactive,
        **handler_kwargs,
    )
    tts_res = None
    if speak_enabled and getattr(outcome, "message", ""):
        tts_res = speak_impl(outcome.message)
    return VoiceTurnResult(transcript=transcript, outcome=outcome, tts_result=tts_res)


def _voice_reply_text(outcome: Any) -> str:
    status = getattr(outcome, "status", None)
    intent = getattr(outcome, "intent", None) or ""
    label = _APP_LABELS.get(intent, "")
    if status == "help":
        return (
            "I can open Notepad, Calculator, Explorer, or Command Prompt, remember facts, "
            "search your documents, and list or focus windows. What would you like me to do?"
        )
    if status == "unknown":
        return "Sorry, I didn't recognize a known command."
    if status == "blocked":
        return "Sorry, that command is blocked for safety."
    if status == "cancelled":
        return "Okay, cancelled."
    if status == "dry_run" and label:
        return f"Would open {label}."
    if status == "launched" and label:
        return f"{label} is open."
    if status == "error":
        return f"Sorry, I couldn't open {label}." if label else "Sorry, that command failed."
    return format_for_speech(getattr(outcome, "message", ""))


def run_voice_loop(
    *,
    handler_fn: Callable[..., Any],
    listen_fn: Optional[Callable[..., Tuple[Optional[str], Optional[str]]]] = None,
    speak_fn: Optional[Callable[[str], Dict[str, Any]]] = None,
    dry_run: bool = False,
    timeout_s: float = 10.0,
    max_empty_turns: int = 3,
    show_text: bool = False,
    vosk_model_dir: Optional[str | Path] = None,
    stt: str = "auto",
    whisper_model: str = "base",
    ptt: bool = False,
    **handler_kwargs: Any,
) -> int:
    """Conversational voice loop: asks what to do, confirms risky actions aloud, and speaks answers."""
    speak_impl = speak_fn or speak_text

    def _say(msg: str) -> None:
        if show_text:
            print(f"[Assistant]: {msg}")
        speak_impl(msg)

    def _listen_turn(*, timeout: float, choices: Sequence[str], choices_only: bool, is_confirm: bool = False) -> Tuple[Optional[str], Optional[str]]:
        if listen_fn is not None:
            return listen_fn(timeout_s=timeout, choices=choices, choices_only=choices_only)
        info = listen_from_mic_detailed(
            timeout_s=timeout,
            choices=choices,
            choices_only=choices_only,
            is_confirm=is_confirm,
            beep=True,
            vosk_model_dir=vosk_model_dir,
            stt=stt,
            whisper_model=whisper_model,
            ptt=ptt,
        )
        if show_text:
            if info.get("text"):
                print(
                    f"[Mic] heard={info['text']!r} conf={info.get('confidence')} "
                    f"grammar={info.get('grammar')} level={info.get('max_level')}"
                )
            elif info.get("rejected_text"):
                print(
                    f"[Mic] rejected={info['rejected_text']!r} conf={info.get('rejected_conf')} "
                    f"level={info.get('max_level')} speech={info.get('speech_detected')}"
                )
            elif not info.get("error"):
                print(f"[Mic] no match (level={info.get('max_level')}, speech={info.get('speech_detected')})")
        return info.get("text"), info.get("error")

    def _voice_confirm(target: Any, _reason: str) -> bool:
        label = _APP_LABELS.get(getattr(target, "intent", None) or "", "")
        prompt = (
            f"Opening {label} needs confirmation. Say yes or no."
            if label
            else "This action needs confirmation. Say yes or no."
        )
        _say(prompt)
        reply, err = _listen_turn(timeout=6.0, choices=YES_NO_PHRASES, choices_only=True, is_confirm=True)
        if show_text and reply:
            print(f"[Voice Confirm]: {reply}")
        if err or not reply:
            return False
        words = set(reply.strip().lower().split())
        return bool(words.intersection(AFFIRMATIVE_WORDS))

    _say("Windows assistant is ready. Speak right after the beep. What should I do?")
    empty_streak = 0

    while True:
        # Command-grammar-only avoids DictationGrammar turning room noise into low-conf junk.
        transcript, mic_err = _listen_turn(timeout=timeout_s, choices=DEFAULT_VOICE_PHRASES, choices_only=True, is_confirm=False)
        if mic_err:
            _say(f"Microphone error: {mic_err}")
            return 1

        if not transcript:
            empty_streak += 1
            if empty_streak >= max_empty_turns:
                _say("No command heard. Going to sleep. Goodbye.")
                return 0
            _say("I did not catch that. What should I do?")
            continue

        empty_streak = 0
        if show_text:
            print(f"[Voice You>]: {transcript}")

        if transcript.strip().lower() in VOICE_STOP_PHRASES:
            _say("Goodbye.")
            return 0

        outcome = handler_fn(
            transcript,
            dry_run=dry_run,
            interactive=True,
            confirm_fn=_voice_confirm,
            **handler_kwargs,
        )
        if getattr(outcome, "status", None) == "exit":
            _say("Goodbye.")
            return 0

        reply = _voice_reply_text(outcome)
        if reply:
            _say(reply)
        _say("What next?")
