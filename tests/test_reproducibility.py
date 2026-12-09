"""
tests/test_reproducibility.py — Task 5 checks for E2E tests, pinned container build, and REPRODUCE.md/QUICKSTART.md.
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_e2e_marker_and_tests_present():
    pytest_ini = (REPO_ROOT / "pytest.ini").read_text(encoding="utf-8")
    assert "markers" in pytest_ini and "e2e:" in pytest_ini

    e2e_file = REPO_ROOT / "tests" / "test_e2e.py"
    assert e2e_file.exists()
    txt = e2e_file.read_text(encoding="utf-8")
    assert txt.count("@pytest.mark.e2e") >= 3
    assert "skipif" in txt


def test_dockerfile_pinned_base_and_packages():
    df = (REPO_ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM\s+ubuntu:24\.04@sha256:[0-9a-f]{64}", df, re.MULTILINE)
    # Key GUI/accessibility apt packages pinned with exact '=' versions
    for pkg in ("xfce4=", "mousepad=", "thunar=", "xdotool=", "wmctrl=", "scrot=", "zenity=", "tesseract-ocr=", "python3-pyatspi="):
        assert pkg in df, f"Missing pinned apt package {pkg} in docker/Dockerfile"

    req = (REPO_ROOT / "docker" / "requirements.txt").read_text(encoding="utf-8")
    for line in req.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            assert "==" in s, f"Unpinned requirement line: {s}"


def test_reproduce_and_quickstart_docs():
    repro = REPO_ROOT / "docs" / "REPRODUCE.md"
    assert repro.exists()
    rtxt = repro.read_text(encoding="utf-8")
    assert "sha256:" in rtxt
    assert "4 hours" in rtxt or "~4" in rtxt
    assert "smoke test" in rtxt.lower()
    assert "10 minutes" in rtxt.lower()

    qtxt = (REPO_ROOT / "docs" / "QUICKSTART.md").read_text(encoding="utf-8")
    assert "docker exec" in qtxt
    assert "test_e2e.py" in qtxt
