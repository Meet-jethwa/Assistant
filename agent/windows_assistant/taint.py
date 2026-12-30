"""
agent/windows_assistant/taint.py — Minimal CaMeL/FIDES-inspired taint lattice.

Tags values with (integrity, confidentiality):
- TRUSTED: direct typed/spoken user input.
- UNTRUSTED: text from local documents (doc_search), files, emails, or web pages.

Join rule: TRUSTED + UNTRUSTED -> UNTRUSTED.
Hard predicate: UNTRUSTED values cannot select tools, set flags/recipients, or write memory.facts.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable


class Integrity(str, Enum):
    TRUSTED = "TRUSTED"
    UNTRUSTED = "UNTRUSTED"


class Confidentiality(str, Enum):
    PUBLIC = "PUBLIC"
    LOCAL_SENSITIVE = "LOCAL_SENSITIVE"


@dataclass(frozen=True)
class TaintedValue:
    """Immutable value carrying integrity and confidentiality labels."""

    value: Any
    integrity: Integrity = Integrity.UNTRUSTED
    confidentiality: Confidentiality = Confidentiality.LOCAL_SENSITIVE
    source: str = "unknown"


def join_integrity(*levels: Integrity) -> Integrity:
    """Lattice join: any UNTRUSTED input taints the result UNTRUSTED."""
    return (
        Integrity.UNTRUSTED
        if any(lvl != Integrity.TRUSTED for lvl in levels)
        else Integrity.TRUSTED
    )


def join_confidentiality(*levels: Confidentiality) -> Confidentiality:
    """Lattice join: any LOCAL_SENSITIVE input keeps the result LOCAL_SENSITIVE."""
    return (
        Confidentiality.LOCAL_SENSITIVE
        if any(lvl == Confidentiality.LOCAL_SENSITIVE for lvl in levels)
        else Confidentiality.PUBLIC
    )


def join_taint(items: Iterable[TaintedValue], combined_value: Any, source: str = "joined") -> TaintedValue:
    """Combines labels across multiple values conservatively."""
    seq = list(items)
    if not seq:
        return TaintedValue(
            value=combined_value,
            integrity=Integrity.UNTRUSTED,
            confidentiality=Confidentiality.LOCAL_SENSITIVE,
            source=source,
        )
    return TaintedValue(
        value=combined_value,
        integrity=join_integrity(*(it.integrity for it in seq)),
        confidentiality=join_confidentiality(*(it.confidentiality for it in seq)),
        source=source,
    )


def trusted_text(value: str, source: str = "user_input") -> TaintedValue:
    """Tags direct user input as TRUSTED."""
    return TaintedValue(
        value=str(value),
        integrity=Integrity.TRUSTED,
        confidentiality=Confidentiality.LOCAL_SENSITIVE,
        source=source,
    )


def untrusted_text(value: str, source: str = "external_data") -> TaintedValue:
    """Tags document, email, file, or web content as UNTRUSTED."""
    return TaintedValue(
        value=str(value),
        integrity=Integrity.UNTRUSTED,
        confidentiality=Confidentiality.LOCAL_SENSITIVE,
        source=source,
    )


def require_trusted(item: Any, action_desc: str) -> Any:
    """Enforces hard policy predicate: refuses UNTRUSTED values in control-flow slots."""
    if isinstance(item, TaintedValue):
        if item.integrity != Integrity.TRUSTED:
            raise ValueError(
                f"Taint policy blocked UNTRUSTED value from source '{item.source}' in '{action_desc}'."
            )
        return item.value
    return item
