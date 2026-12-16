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


def test_quickstart_has_8_windows_steps_and_common_problems_table():
    qtxt = (REPO_ROOT / "docs" / "QUICKSTART.md").read_text(encoding="utf-8")
    low = qtxt.lower()
    for token in (
        "docker --version",
        "git --version",
        "python --version",
        "pytest -q",
        "verify_no_fabrication.py",
        "docker compose build",
        "docker compose up -d",
        "docker ps",
        "xdpyinfo",
        "6080/vnc.html",
        "run_demo.py",
        "test_e2e.py",
        "--repeats 3",
        "docker compose down",
        "common problems",
        "line endings",
        "playwright",
        "no matching manifest",
    ):
        assert token in low, f"QUICKSTART.md missing expected item: {token}"
