"""
test_resolver.py — Unit tests for the layered element resolver using mock AT-SPI tree.
"""

from unittest.mock import patch
from agent.core.resolver import TargetSpec, resolve


MOCK_UI_TREE = [
    {
        "role": "push button",
        "name": "Save File",
        "states": ["visible", "focusable"],
        "bbox": [100, 200, 80, 30],
        "path": "/desktop/Mousepad/push button:Save File",
    },
    {
        "role": "text",
        "name": "Document Body",
        "states": ["visible", "editable"],
        "bbox": [50, 80, 600, 400],
        "path": "/desktop/Mousepad/text:Document Body",
    },
    {
        "role": "menu item",
        "name": "Open Recent...",
        "states": ["visible"],
        "bbox": [20, 50, 120, 25],
        "path": "/desktop/Mousepad/menu item:Open Recent",
    },
]


@patch("agent.core.perception.get_ui_tree", return_value=MOCK_UI_TREE)
def test_resolve_exact_match(mock_tree):
    spec = TargetSpec(role="push button", name="Save File")
    resolved = resolve(spec)
    assert resolved is not None
    assert resolved.strategy_used == "atspi_exact"
    assert resolved.confidence == 1.0
    # center_x = 100 + 80//2 = 140, center_y = 200 + 30//2 = 215
    assert resolved.center_x == 140
    assert resolved.center_y == 215


@patch("agent.core.perception.get_ui_tree", return_value=MOCK_UI_TREE)
def test_resolve_fuzzy_match(mock_tree):
    spec = TargetSpec(role="push button", approximate_text="save")
    resolved = resolve(spec)
    assert resolved is not None
    assert resolved.strategy_used in ("atspi_exact", "atspi_fuzzy")
    assert resolved.center_x == 140
    assert resolved.center_y == 215


@patch("agent.core.perception.get_ui_tree", return_value=MOCK_UI_TREE)
def test_resolve_regex_match(mock_tree):
    spec = TargetSpec(role="menu item", name_regex=r"open\s+recent.*")
    resolved = resolve(spec)
    assert resolved is not None
    assert resolved.strategy_used == "atspi_exact"
    assert resolved.center_x == 20 + 120 // 2
    assert resolved.center_y == 50 + 25 // 2


@patch("agent.core.perception.get_ui_tree", return_value=MOCK_UI_TREE)
def test_resolve_non_existent_element(mock_tree):
    spec = TargetSpec(role="push button", name="NonExistentButtonXYZ")
    resolved = resolve(spec)
    assert resolved is None

