"""
agent/windows_assistant — Stage 1 local-first Windows command launcher (no LLM).
"""

from agent.windows_assistant.launcher import (
    COMMAND_SPECS,
    DEFAULT_UNKNOWN_LOG_PATH,
    CommandOutcome,
    CommandSpec,
    check_dangerous_input,
    format_help_text,
    handle_command,
    log_unknown_command,
    match_command,
)

__all__ = [
    "COMMAND_SPECS",
    "CommandOutcome",
    "CommandSpec",
    "DEFAULT_UNKNOWN_LOG_PATH",
    "check_dangerous_input",
    "format_help_text",
    "handle_command",
    "log_unknown_command",
    "match_command",
]
