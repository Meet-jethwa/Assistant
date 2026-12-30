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

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Callable, Dict, Optional, Sequence, Tuple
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
_TAG_PREFIX_RE = re.compile(
    r"^\[(LAUNCHED_VERIFIED|LAUNCHED_UNVERIFIED|DRY-RUN|VERIFIED|UNVERIFIED|BLOCKED|CANCELLED|UNKNOWN|FAILED)\]\s*"
)

DEFAULT_VOICE_PHRASES: Tuple[str, ...] = (
    "open notepad",
    "open calculator",
    "launch calculator",
    "start calculator",
    "open calc",
    "calculator",
    "open explorer",
    "open file explorer",
    "open cmd",
    "open command prompt",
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


def listen_from_mic_detailed(
    *,
    timeout_s: float = 10.0,
    choices: Sequence[str] = DEFAULT_VOICE_PHRASES,
    choices_only: bool = True,
    is_confirm: bool = False,
    beep: bool = True,
) -> Dict[str, Any]:
    """Listens once on the Windows mic and returns transcript + audio/confidence diagnostics."""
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
    if getattr(outcome, "status", None) == "help":
        return (
            "I can open Notepad, Calculator, Explorer, or Command Prompt, remember facts, "
            "search your documents, and list or focus windows. What would you like me to do?"
        )
    if getattr(outcome, "status", None) == "unknown":
        return "I did not recognize that command, so nothing was run."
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
    **handler_kwargs: Any,
) -> int:
    """Conversational voice loop: asks what to do, confirms risky actions aloud, and speaks answers."""
    listen_impl = listen_fn or listen_from_mic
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

    def _voice_confirm(_target: Any, reason: str) -> bool:
        _say(f"Confirmation required. {reason}. Say yes to confirm, or no to cancel.")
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
