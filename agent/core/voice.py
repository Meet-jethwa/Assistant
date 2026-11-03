"""
agent/core/voice.py — Voice-driven interaction engine using Faster-Whisper and pyttsx3.

Provides offline, private Speech-to-Text (STT) and Text-to-Speech (TTS) inside Docker.
Gracefully handles missing audio hardware and test environments.
"""
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

# Optional dependencies
try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    HAS_PYTTSX3 = False

try:
    from faster_whisper import WhisperModel
    HAS_WHISPER = True
except ImportError:
    HAS_WHISPER = False

try:
    import speech_recognition as sr
    HAS_SR = True
except ImportError:
    HAS_SR = False


class VoiceInterface:
    """Manages offline Speech-to-Text (STT) and Text-to-Speech (TTS)."""

    def __init__(self, model_size: str = "tiny.en", enable_tts: bool = True):
        self.model_size = model_size
        self.tts_engine = None
        self.stt_model = None
        self.recognizer = None

        if enable_tts and HAS_PYTTSX3:
            try:
                self.tts_engine = pyttsx3.init()
                self.tts_engine.setProperty("rate", 160)
                self.tts_engine.setProperty("volume", 1.0)
            except Exception as e:
                logger.warning(f"Failed to initialize pyttsx3: {e}. TTS will be text-only.")

        if HAS_WHISPER:
            try:
                self.stt_model = WhisperModel(model_size, device="cpu", compute_type="int8")
            except Exception as e:
                logger.warning(f"Failed to load Whisper model ({model_size}): {e}")

        if HAS_SR:
            try:
                self.recognizer = sr.Recognizer()
            except Exception as e:
                logger.warning(f"Failed to initialize SpeechRecognizer: {e}")

    def speak(self, text: str) -> str:
        """Converts text into spoken voice feedback."""
        logger.info(f"[Agent Speaking]: {text}")
        if self.tts_engine:
            try:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            except Exception as e:
                logger.warning(f"TTS output failed: {e}")
        return text

    def transcribe_audio_file(self, wav_path: str) -> Optional[str]:
        """Transcribes an audio WAV file using Faster-Whisper."""
        if not os.path.exists(wav_path):
            logger.error(f"Audio file not found: {wav_path}")
            return None

        if self.stt_model:
            try:
                segments, _ = self.stt_model.transcribe(wav_path, beam_size=1)
                command_text = " ".join([segment.text for segment in segments]).strip()
                return command_text if command_text else None
            except Exception as e:
                logger.error(f"Whisper transcription error: {e}")
                return None
        else:
            logger.warning("Whisper STT model not available.")
            return None

    def listen_command(self, timeout: int = 8, audio_file_override: Optional[str] = None) -> Optional[str]:
        """Captures microphone input and transcribes audio to text offline."""
        if audio_file_override:
            return self.transcribe_audio_file(audio_file_override)

        if not HAS_SR or not self.recognizer:
            logger.warning("SpeechRecognition not installed or available.")
            return None

        try:
            with sr.Microphone() as source:
                logger.info("Adjusting for ambient noise...")
                self.recognizer.adjust_for_ambient_noise(source, duration=0.8)

                self.speak("Listening for your command...")
                audio_data = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=10)

                wav_path = "/tmp/voice_input.wav"
                with open(wav_path, "wb") as f:
                    f.write(audio_data.get_wav_data())

                recognized = self.transcribe_audio_file(wav_path)
                if recognized:
                    logger.info(f"[Voice Recognized]: '{recognized}'")
                    self.speak(f"Understood: {recognized}")
                    return recognized
                else:
                    self.speak("Could not clarify speech. Please try again.")
                    return None

        except sr.WaitTimeoutError:
            self.speak("No speech detected within the timeout window.")
            return None
        except Exception as e:
            logger.error(f"Voice capture error: {e}")
            self.speak("An audio error occurred.")
            return None

