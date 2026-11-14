"""
tests/test_integrity.py — Unit tests verifying the anti-fabrication integrity verifier.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.verify_no_fabrication import verify_integrity, README_PATH


def test_verifier_passes_on_clean_repo():
    """Verify that verify_integrity passes on the genuine repository README."""
    assert verify_integrity(README_PATH) is True


def test_verifier_fails_on_tampered_rate(tmp_path):
    """Verify that tampering with any percentage number fails the check."""
    real_text = README_PATH.read_text(encoding="utf-8")
    # Tamper a headline number in the results block
    assert "66.7%" in real_text
    tampered_text = real_text.replace("66.7%", "99.9%")
    tampered_file = tmp_path / "README_tampered.md"
    tampered_file.write_text(tampered_text, encoding="utf-8")

    assert verify_integrity(tampered_file) is False


def test_verifier_fails_on_missing_markers(tmp_path):
    """Verify that removing generated results boundary markers fails the check."""
    real_text = README_PATH.read_text(encoding="utf-8")
    tampered_text = real_text.replace("<!-- RESULTS:START -->", "")
    tampered_file = tmp_path / "README_no_markers.md"
    tampered_file.write_text(tampered_text, encoding="utf-8")

    assert verify_integrity(tampered_file) is False


def test_verifier_fails_on_false_task_claims(tmp_path):
    """Verify that claiming '20 distinct synthetic tasks' when CSVs have fewer fails."""
    real_text = README_PATH.read_text(encoding="utf-8")
    tampered_text = real_text + "\nEvaluated on 20 distinct synthetic tasks.\n"
    tampered_file = tmp_path / "README_false_tasks.md"
    tampered_file.write_text(tampered_text, encoding="utf-8")

    assert verify_integrity(tampered_file) is False
