"""
test_fuzzy.py — Unit tests for fuzzy name normalization and string matching in resolver.
"""

from agent.core.resolver import _normalize, TargetSpec, resolve


def test_normalize_basic():
    assert _normalize("  Hello, World!  ") == "hello world"
    assert _normalize("Save   As... ") == "save as"
    assert _normalize("Mousepad - [Untitled]") == "mousepad untitled"


def test_normalize_punctuation():
    raw = "File (Ctrl+S) - Ready!"
    assert _normalize(raw) == "file ctrls ready"

