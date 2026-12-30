"""
agent/windows_assistant/launcher.py — Stage 1 allowlisted Windows launcher + unknown logger.

Standard-library-only Stage 1 pipeline:
1. Block dangerous Windows syntax/keywords before matching.
2. Match normalized text strictly against a fixed table of 4 allowlisted Windows apps + help/exit.
3. Enforce policy.py ALLOW / CONFIRM / BLOCK gates (always confirming cmd.exe).
4. Launch via WindowsUIABackend.launch_process(..., shell=False) with CREATE_NEW_CONSOLE for cmd.exe.
5. Log unrecognized inputs cleanly as JSONL rows for future offline scikit-learn training.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from typing import Callable, Dict, Optional, Tuple

from agent.platform.windows_uia import WindowsUIABackend
from agent.safety import policy

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_UNKNOWN_LOG_PATH = REPO_ROOT / "data" / "unknown_commands.jsonl"

_DANGEROUS_SYNTAX_RE = re.compile(r"([&|;><`$%]|\.\.|/(?:c|k)\b)", re.IGNORECASE)
_POLITE_PREFIXES = ("please ", "can you ", "could you ", "would you ")
_HELP_PHRASES = {"help", "commands", "status", "what can you do", "?"}
_EXIT_PHRASES = {"exit", "quit", "bye"}


@dataclass(frozen=True)
class CommandSpec:
    """Allowlisted Stage 1 Windows launch target."""

    intent: str
    executable: str
    app: str
    description: str
    requires_confirm: bool = False
    aliases: Tuple[str, ...] = ()


@dataclass
class CommandOutcome:
    """Structured result returned by handle_command()."""

    ok: bool
    status: str  # launched, dry_run, help, exit, empty, blocked, cancelled, unknown, error
    message: str
    intent: Optional[str] = None
    executable: Optional[str] = None
    decision: Optional[str] = None
    logged_unknown: bool = False
    log_path: Optional[str] = None


COMMAND_SPECS: Dict[str, CommandSpec] = {
    "open_notepad": CommandSpec(
        intent="open_notepad",
        executable="notepad.exe",
        app="notepad",
        description="Open Windows Notepad",
        requires_confirm=False,
        aliases=(
            "open notepad",
            "launch notepad",
            "start notepad",
            "run notepad",
            "notepad",
            "open text editor",
            "text editor",
        ),
    ),
    "open_calculator": CommandSpec(
        intent="open_calculator",
        executable="calc.exe",
        app="calculator",
        description="Open Windows Calculator",
        requires_confirm=False,
        aliases=(
            "open calculator",
            "open calc",
            "launch calculator",
            "launch calc",
            "start calculator",
            "start calc",
            "run calculator",
            "run calc",
            "calculator",
            "calc",
        ),
    ),
    "open_explorer": CommandSpec(
        intent="open_explorer",
        executable="explorer.exe",
        app="explorer",
        description="Open Windows File Explorer",
        requires_confirm=False,
        aliases=(
            "open explorer",
            "open file explorer",
            "open files",
            "launch explorer",
            "launch file explorer",
            "start explorer",
            "start file explorer",
            "file explorer",
            "explorer",
        ),
    ),
    "open_cmd": CommandSpec(
        intent="open_cmd",
        executable="cmd.exe",
        app="cmd",
        description="Open Command Prompt in its own window (requires [y/N] confirmation)",
        requires_confirm=True,
        aliases=(
            "open cmd",
            "open command prompt",
            "launch cmd",
            "launch command prompt",
            "start cmd",
            "start command prompt",
            "run cmd",
            "run command prompt",
            "cmd",
            "command prompt",
        ),
    ),
}

_ALIAS_TO_INTENT: Dict[str, str] = {
    alias: spec.intent for spec in COMMAND_SPECS.values() for alias in spec.aliases
}


def _normalize_phrase(raw_text: str) -> str:
    """Normalizes spacing, casing, trailing punctuation, and polite prefixes without dropping arguments."""
    cleaned = " ".join((raw_text or "").strip().lower().split()).rstrip(".!?")
    for prefix in _POLITE_PREFIXES:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    if cleaned.endswith(" please"):
        cleaned = cleaned[: -len(" please")].strip()
    return cleaned


def check_dangerous_input(raw_text: str) -> Optional[str]:
    """Returns block reason if input contains shell metacharacters, flags, or blocked policy keywords."""
    text = (raw_text or "").strip()
    if not text:
        return None
    syntax_match = _DANGEROUS_SYNTAX_RE.search(text)
    if syntax_match:
        return f"Blocked unsafe shell syntax or flag matching '{syntax_match.group(1)}'"

    decision, reason = policy.check_action({"action": "launch", "command": text}, context={})
    if decision == policy.PolicyDecision.BLOCK:
        return reason
    return None


def match_command(raw_text: str) -> Optional[CommandSpec]:
    """Strictly matches normalized user text to an allowlisted Stage 1 CommandSpec."""
    normalized = _normalize_phrase(raw_text)
    intent = _ALIAS_TO_INTENT.get(normalized)
    if intent is None:
        return None
    return COMMAND_SPECS[intent]


def log_unknown_command(
    raw_text: str,
    log_path: Path = DEFAULT_UNKNOWN_LOG_PATH,
) -> Path:
    """Appends a clean JSONL row for future offline scikit-learn intent dataset labeling."""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "text": raw_text.strip(),
        "label": "",
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def format_help_text() -> str:
    """Formats the list of allowlisted Stage 1 commands."""
    lines = ["Allowed Stage 1 Windows commands:"]
    for spec in COMMAND_SPECS.values():
        confirm_tag = " [requires confirmation]" if spec.requires_confirm else ""
        lines.append(f"  - {spec.aliases[0]:<18} -> {spec.executable}{confirm_tag}")
    lines.append("  - help / status      -> show this command list")
    lines.append("  - exit / quit        -> close the assistant CLI")
    return "\n".join(lines)


def handle_command(
    raw_text: str,
    *,
    dry_run: bool = False,
    interactive: bool = True,
    confirm_fn: Optional[Callable[[CommandSpec, str], bool]] = None,
    backend: Optional[WindowsUIABackend] = None,
    log_path: Path = DEFAULT_UNKNOWN_LOG_PATH,
) -> CommandOutcome:
    """Validates, routes, safety-checks, and executes (or dry-runs/logs) one user command."""
    stripped = (raw_text or "").strip()
    if not stripped:
        return CommandOutcome(ok=True, status="empty", message="")

    normalized = _normalize_phrase(stripped)
    if normalized in _EXIT_PHRASES or stripped.lower() in _EXIT_PHRASES:
        return CommandOutcome(ok=True, status="exit", intent="exit", message="Goodbye.")
    if normalized in _HELP_PHRASES or stripped.lower() in _HELP_PHRASES:
        return CommandOutcome(ok=True, status="help", intent="help", decision="ALLOW", message=format_help_text())

    # 1. Pre-match danger filter blocks shell operators & destructive keywords immediately.
    block_reason = check_dangerous_input(stripped)
    if block_reason:
        return CommandOutcome(
            ok=False,
            status="blocked",
            decision="BLOCK",
            message=f"[BLOCKED] {block_reason}",
        )

    # 2. Strict allowlist routing; anything unrecognized is logged rather than guessed.
    spec = match_command(stripped)
    if spec is None:
        written_path = log_unknown_command(stripped, log_path=log_path)
        return CommandOutcome(
            ok=False,
            status="unknown",
            decision="UNKNOWN",
            logged_unknown=True,
            log_path=str(written_path),
            message=f"[UNKNOWN] '{stripped}' is not in the Stage 1 allowlist (nothing launched; logged to {written_path}).",
        )

    # 3. Run policy gate against the resolved executable and app context.
    action = {"action": "launch", "command": spec.executable}
    p_decision, p_reason = policy.check_action(action, context={"app": spec.app})
    if p_decision == policy.PolicyDecision.BLOCK:
        return CommandOutcome(
            ok=False,
            status="blocked",
            intent=spec.intent,
            executable=spec.executable,
            decision="BLOCK",
            message=f"[BLOCKED] {p_reason}",
        )

    needs_confirm = (p_decision == policy.PolicyDecision.CONFIRM) or spec.requires_confirm
    if needs_confirm:
        reason = p_reason if p_decision == policy.PolicyDecision.CONFIRM else f"Explicit confirmation required for {spec.executable}"
        if confirm_fn is not None:
            approved = bool(confirm_fn(spec, reason))
        else:
            approved = policy.request_human_confirmation(action, reason, interactive=interactive)
        if not approved:
            return CommandOutcome(
                ok=False,
                status="cancelled",
                intent=spec.intent,
                executable=spec.executable,
                decision="CONFIRM",
                message=f"[CANCELLED] User denied launch of {spec.executable}.",
            )

    decision_str = p_decision.value if p_decision != policy.PolicyDecision.ALLOW else ("CONFIRM" if needs_confirm else "ALLOW")
    if dry_run:
        console_note = (
            f" (creationflags={getattr(subprocess, 'CREATE_NEW_CONSOLE', 0)})"
            if spec.executable == "cmd.exe"
            else ""
        )
        return CommandOutcome(
            ok=True,
            status="dry_run",
            intent=spec.intent,
            executable=spec.executable,
            decision=decision_str,
            message=f"[DRY-RUN] Would launch {spec.executable}{console_note} [policy={decision_str}].",
        )

    launcher = backend or WindowsUIABackend()
    res = launcher.launch_process(spec.executable)
    if not res.get("ok"):
        return CommandOutcome(
            ok=False,
            status="error",
            intent=spec.intent,
            executable=spec.executable,
            decision=decision_str,
            message=f"[ERROR] Failed to launch {spec.executable}: {res.get('error', 'unknown error')}",
        )

    return CommandOutcome(
        ok=True,
        status="launched",
        intent=spec.intent,
        executable=spec.executable,
        decision=decision_str,
        message=f"[LAUNCHED] {spec.executable} (intent={spec.intent}, policy={decision_str}).",
    )
