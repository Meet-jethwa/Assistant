"""Top-level re-export of agent.safety.policy for backwards compatibility."""
from agent.safety.policy import (
    PolicyDecision,
    check_action,
    request_human_confirmation,
)

__all__ = ["PolicyDecision", "check_action", "request_human_confirmation"]
