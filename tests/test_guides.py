"""
tests/test_guides.py — Structural checks for beginner publish/author/quickstart guides.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_author_notes_guide_has_both_placeholders_examples_and_checklist():
    guide = REPO_ROOT / "docs" / "AUTHOR_NOTES_GUIDE.md"
    assert guide.exists(), "docs/AUTHOR_NOTES_GUIDE.md missing"
    txt = guide.read_text(encoding="utf-8")
    low = txt.lower()
    assert "placeholder 1" in low
    assert "placeholder 2" in low
    assert "EXAMPLE ONLY" in txt
    assert "do not copy" in low
    assert "resolver.py" in txt
    assert "loop.py" in txt
    assert "novnc" in low
    # README placeholders stay intact for the user to fill
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.count("[I will write:") >= 2
