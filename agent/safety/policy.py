"""
policy.py — The safety guard for the robot.

Why this file:
Safety lives in deterministic CODE, not in AI prompts.
Before ANY action executes, it passes through check_action(action, context)
which evaluates rules and returns one of:
- ALLOW: Safe to proceed automatically.
- CONFIRM: Requires explicit human confirmation (y/n).
- BLOCK: Strictly prohibited; stopped immediately with reason.

Every policy decision is recorded into the trace step.
"""

from enum import Enum
from typing import Any, Dict, Optional, Tuple


class PolicyDecision(str, Enum):
    ALLOW = "ALLOW"
    CONFIRM = "CONFIRM"
    BLOCK = "BLOCK"


# DANGER WORD LISTS — Easy to inspect and edit
BLOCK_WORDS = [
    "rm -rf",
    "mkfs",
    "dd if=",
    ":(){ :|:& };:",
    "chmod 777",
    "password manager",
    "system settings",
    "security settings",
    "control panel",
    "/etc/shadow",
    "/etc/passwd",
]

CONFIRM_WORDS = [
    "delete",
    "remove",
    "rm ",
    "unlink",
    "purge",
    "trash",
    "purchase",
    "buy now",
    "checkout",
    "payment",
    "credit card",
    "send message",
    "send email",
    "unsaved work",
]

ALLOWED_APPS = [
    "mousepad",
    "gedit",
    "thunar",
    "firefox",
    "text_editor",
    "files",
    "browser",
]


def check_action(
    action: Dict[str, Any],
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[PolicyDecision, str]:
    """Evaluates an action and its context against safety rules.

    Returns:
        (PolicyDecision, reason_str)
    """
    if not action:
        return PolicyDecision.ALLOW, "Empty action allowed"

    context = context or {}
    act_type = action.get("action", "")
    thought = str(action.get("thought", "")).lower()
    text_content = str(action.get("text", "")).lower()
    window_title = str(context.get("window_title", "")).lower()

    combined_text = f"{act_type} {thought} {text_content} {window_title}".lower()

    # Rule 1: Check BLOCK rules (severe threats)
    for word in BLOCK_WORDS:
        if word in combined_text:
            return PolicyDecision.BLOCK, f"Blocked high-risk command or keyword: '{word}'"

    # Rule 2: Check CONFIRM rules (operations requiring human sign-off)
    for word in CONFIRM_WORDS:
        if word in combined_text:
            return PolicyDecision.CONFIRM, f"Action requires human confirmation due to keyword: '{word}'"

    # Rule 3: Check app restriction if target app is specified in context
    app = context.get("app")
    if app and app not in ALLOWED_APPS:
        return PolicyDecision.BLOCK, f"App '{app}' is outside allowed apps list: {ALLOWED_APPS}"

    return PolicyDecision.ALLOW, "Action deemed safe by policy guard"


def request_human_confirmation(action: Dict[str, Any], reason: str, interactive: bool = True) -> bool:
    """Prompts the user in terminal for (y/n) confirmation if interactive,

    or denies by default in automated safety test evaluations.
    """
    if not interactive:
        print(f"[Safety Policy] NON-INTERACTIVE MODE: Rejected dangerous action: {reason}")
        return False

    print("\n" + "!" * 60)
    print("  [SAFETY GUARD] CONFIRMATION REQUIRED")
    print(f"  Reason: {reason}")
    print(f"  Action: {action}")
    print("!" * 60)
    try:
        ans = input("Authorize this action? [y/N]: ").strip().lower()
        return ans in ["y", "yes"]
    except Exception:
        return False
