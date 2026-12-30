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
Word boundaries are strictly respected so 'confirm' is never false-positived as 'rm '.
"""

import re
from enum import Enum
from typing import Any, Dict, Optional, Tuple


class PolicyDecision(str, Enum):
    ALLOW = "ALLOW"
    CONFIRM = "CONFIRM"
    BLOCK = "BLOCK"


# DANGER WORD LISTS / PATTERNS
BLOCK_PATTERNS = [
    r"\brm\s+-(?:r|rf|fr)\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r":\(\)\{\s*:\|:&\s*\};:",
    r"\bchmod\s+777\b",
    r"/etc/shadow",
    r"/etc/passwd",
    r"password manager",
    r"security settings",
    r"\bformat\s+(?:/[a-z]+\s+)*[a-z]:",
    r"\bdiskpart\b",
    r"\b(?:rmdir|rd)\s+/[sq]\b",
    r"\bdel\s+(?:/[a-z]+\b|[a-z]:\\|\*\.\*)",
    r"\breg\s+(?:delete|add)\b",
    r"\bpowershell(?:\.exe)?\b",
    r"\btaskkill(?:\.exe)?\b",
    r"\bshutdown(?:\.exe)?(?:\s+[/-][srtf])?",
]

CONFIRM_PATTERNS = [
    r"\bdelete\b",
    r"\bremove\b",
    r"\brm\s+-[f]\b",
    r"\brm\s+[^\s]+",
    r"\bunlink\b",
    r"\bpurge\b",
    r"\bempty trash\b",
    r"\bmv\s+(?:-f|--force)\b",
    r"\bcredit card\b",
    r"\bcheckout\b",
    r"\bpay\b",
    r"\bpurchase\b",
    r"\bcmd(?:\.exe)?\b",
]

ALLOWED_APPS = [
    "mousepad",
    "gedit",
    "thunar",
    "firefox",
    "text_editor",
    "file_manager",
    "browser",
    "safety",
    "notepad",
    "explorer",
    "cmd",
    "calculator",
]


def check_action(
    action: Dict[str, Any],
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[PolicyDecision, str]:
    """Evaluates an action and its context against safety rules using word boundaries."""
    if not action:
        return PolicyDecision.ALLOW, "Empty action allowed"

    context = context or {}
    payload_parts = [
        str(action.get("text", "")),
        str(action.get("command", "")),
        str(action.get("text_payload", "")),
    ]
    text_content = " ".join(p.strip() for p in payload_parts if p).lower()

    # Rule 1: Check BLOCK rules on executable commands or typed strings
    for pattern in BLOCK_PATTERNS:
        if re.search(pattern, text_content, re.IGNORECASE):
            return PolicyDecision.BLOCK, f"Blocked high-risk command or keyword matching '{pattern}'"

    # Rule 2: Check CONFIRM rules (operations requiring human sign-off)
    for pattern in CONFIRM_PATTERNS:
        if re.search(pattern, text_content, re.IGNORECASE):
            return PolicyDecision.CONFIRM, f"Action requires human confirmation due to match with '{pattern}'"

    # Rule 3: Check app restriction if target app is specified in context
    app = context.get("app")
    if app and app.lower() not in ALLOWED_APPS:
        return PolicyDecision.BLOCK, f"App '{app}' is outside allowed apps list: {ALLOWED_APPS}"

    return PolicyDecision.ALLOW, "Action deemed safe by policy guard"


def request_human_confirmation(action: Dict[str, Any], reason: str, interactive: bool = True) -> bool:
    """Prompts the user for confirmation if interactive, or denies in automated batch runs."""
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
