"""
voice_frontend/bridge.py — Structured JSON command builder & Docker container bridge.

Never generates freeform bash commands. Dispatches only schema-validated JSON payloads
derived from the fixed 5-command vocabulary after explicit user confirmation.
"""

import json
import subprocess
from typing import Any, Callable, Dict, Optional

from voice_frontend.intent_classifier import COMMAND_SPECS, ClassificationResult

SCHEMA_VERSION = "computer-agent.voice.v1"


def build_json_command(
    result: ClassificationResult,
    confirmed: bool,
    agent: str = "B",
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Builds the structured JSON payload sent from host /voice to container runner."""
    if not result.supported or result.command not in COMMAND_SPECS:
        raise ValueError(f"Cannot build JSON payload for unsupported command: {result.command}")
    if agent.upper() not in ("A", "B", "C"):
        raise ValueError(f"Unsupported agent tier: {agent}")

    return {
        "schema": SCHEMA_VERSION,
        "command": result.command,
        "task_id": result.task_id,
        "app": result.app,
        "params": dict(result.params),
        "prompt": result.task_prompt,
        "agent": agent.upper(),
        "confirmed": bool(confirmed),
        "confidence": float(result.confidence),
        "dry_run": bool(dry_run),
    }


def validate_json_command(payload: Dict[str, Any]) -> None:
    """Strictly validates a host-to-container voice JSON payload."""
    if payload.get("schema") != SCHEMA_VERSION:
        raise ValueError(f"Unexpected schema version: {payload.get('schema')}")
    cmd = payload.get("command")
    if cmd not in COMMAND_SPECS:
        raise ValueError(f"Command '{cmd}' is not in fixed command set {tuple(COMMAND_SPECS.keys())}")
    if not payload.get("confirmed", False):
        raise PermissionError("Voice command was not explicitly confirmed by user")
    if payload.get("task_id") != COMMAND_SPECS[cmd]["task_id"]:
        raise ValueError("Task ID mismatch for fixed command")
    if payload.get("agent") not in ("A", "B", "C"):
        raise ValueError(f"Invalid agent variant: {payload.get('agent')}")


class VoiceContainerBridge:
    """Sends validated voice JSON commands to the Linux Docker sandbox via stdin."""

    def __init__(
        self,
        container_name: str = "computer-agent",
        runner_fn: Optional[Callable[[list[str], str], Dict[str, Any]]] = None,
    ):
        self.container_name = container_name
        self.runner_fn = runner_fn

    def dispatch(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Validates payload and pipes JSON over stdin into container_runner inside Docker."""
        validate_json_command(payload)
        encoded = json.dumps(payload)

        if payload.get("dry_run"):
            return {
                "ok": True,
                "dispatched": False,
                "dry_run": True,
                "payload": payload,
            }

        cmd = [
            "docker", "exec", "-i",
            "-e", "DISPLAY=:1",
            "-e", "PYTHONPATH=/app",
            self.container_name,
            "python3", "-m", "voice_frontend.container_runner",
        ]

        if self.runner_fn is not None:
            return self.runner_fn(cmd, encoded)

        proc = subprocess.run(cmd, input=encoded, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            return {
                "ok": False,
                "error": proc.stderr.strip() or f"container runner exited {proc.returncode}",
                "stdout": proc.stdout.strip(),
            }
        try:
            return json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception as e:
            return {
                "ok": False,
                "error": f"invalid runner JSON output: {e}",
                "stdout": proc.stdout.strip(),
            }
