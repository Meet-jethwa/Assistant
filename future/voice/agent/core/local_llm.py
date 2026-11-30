"""
agent/core/local_llm.py — Optional local LLM integration via Ollama.

Maintains 100% offline, privacy-first architecture with zero cloud API dependencies.
Gracefully falls back to deterministic rule-based logic when Ollama is not running.
"""
import json
import logging
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class LocalLLMClient:
    """Lightweight client for a local Ollama server (e.g. running llama3, mistral, or phi3)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "llama3.2:1b",
        timeout: float = 2.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._is_available: Optional[bool] = None

    def is_available(self) -> bool:
        """Probes the local Ollama daemon with a short timeout to check availability."""
        if self._is_available is not None:
            return self._is_available

        try:
            req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    self._is_available = True
                    return True
        except Exception:
            pass

        self._is_available = False
        return False

    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> Optional[str]:
        """Generates a text completion from the local LLM if available."""
        if not self.is_available():
            return None

        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                f"{self.base_url}/api/generate",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout * 3) as resp:
                if resp.status == 200:
                    body = json.loads(resp.read().decode("utf-8"))
                    return body.get("response", "").strip()
        except Exception as e:
            logger.warning(f"Local LLM completion failed: {e}")

        return None

