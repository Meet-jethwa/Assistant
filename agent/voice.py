"""Top-level re-export of agent.core.voice for backwards compatibility."""
from agent.core.voice import VoiceInterface, HAS_PYTTSX3, HAS_WHISPER, HAS_SR

__all__ = ["VoiceInterface", "HAS_PYTTSX3", "HAS_WHISPER", "HAS_SR"]

