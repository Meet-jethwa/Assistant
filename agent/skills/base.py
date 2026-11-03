"""
base.py — Semantic Skill and Step definitions.

Why this file exists:
Unlike Baseline A which stores hardcoded pixel coordinates, a Skill represents an abstract,
reusable capability. A Step targets a semantic UI element specification (TargetSpec),
an action verb (click, type, key, wait), and an observable post-condition (verifier predicate).
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from agent.core.resolver import TargetSpec


@dataclass
class Step:
    name: str
    action_type: str                    # "click", "type", "key", "wait", "shortcut"
    target: Optional[TargetSpec] = None # Semantic target to resolve (never coordinates)
    text_payload: Optional[str] = None  # Text to type or key combo
    expected_postcondition: Optional[str] = None  # e.g. "window_focused:Mousepad", "file_exists:/root/notes.txt"
    default_wait: float = 0.5
    alternative_strategy: Optional[str] = None    # e.g. "ctrl+s" shortcut instead of clicking File->Save


@dataclass
class Skill:
    name: str
    description: str
    preconditions: List[str] = field(default_factory=list)      # e.g. ["app_running:mousepad"]
    steps: List[Step] = field(default_factory=list)
    expected_effects: List[str] = field(default_factory=list)  # e.g. ["file_written"]
    parameters: Dict[str, Any] = field(default_factory=dict)

