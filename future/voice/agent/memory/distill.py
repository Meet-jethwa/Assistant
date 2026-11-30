"""
distill.py — Distills procedural intent templates from human demonstrations or execution traces.
Enforces template parameter abstraction: {{FILE_NAME}}, {{TARGET_TEXT}}, etc.
"""
from typing import Dict, Any, List


def parameterize_action(action: Dict[str, Any], variables: Dict[str, str]) -> Dict[str, Any]:
    """Replaces literal strings with template variables."""
    action_copy = action.copy()
    for key, val in action_copy.items():
        if isinstance(val, str):
            for var_name, var_val in variables.items():
                if var_val in val:
                    val = val.replace(var_val, f"{{{{{var_name}}}}}")
            action_copy[key] = val
    return action_copy


def distill_skill_card(
    name: str,
    applicability: str,
    procedure: List[str],
    variables: Dict[str, str] = None,
) -> Dict[str, Any]:
    """Generates a generalized skill card with abstract procedural parameters."""
    card = {
        "name": name,
        "applicability": applicability,
        "procedure": procedure,
        "variables": list(variables.keys()) if variables else [],
    }
    return card

