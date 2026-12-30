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
from dataclasses import dataclass
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import time
from typing import Any, Callable, Dict, Optional, Sequence, Tuple
import wave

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


def listen_from_mic_detailed(
    *,
    timeout_s: float = 10.0,
    choices: Sequence[str] = DEFAULT_VOICE_PHRASES,
    choices_only: bool = True,
    is_confirm: bool = False,
    beep: bool = True,
    vosk_model_dir: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Listens once on mic via offline Vosk (when installed + model found), else Windows SAPI5."""
    if HAS_VOSK and HAS_SOUNDDEVICE:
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
