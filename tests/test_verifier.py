"""
test_verifier.py — Unit tests for observable state verifiers.
"""

import tempfile
from pathlib import Path
from agent.core.verifier import verify_postcondition, ALLOWED_DISMISS_BUTTONS


def test_verify_file_exists():
    with tempfile.NamedTemporaryFile() as tmp:
        passed, msg = verify_postcondition(f"file_exists:{tmp.name}")
        assert passed is True
        assert "file_exists" in msg

    passed, msg = verify_postcondition("file_exists:/non_existent_folder_xyz/file.txt")
    assert passed is False
    assert "file_not_found" in msg


def test_verify_no_condition():
    passed, msg = verify_postcondition(None)
    assert passed is True
    assert msg == "no_condition"


def test_allowed_dismiss_buttons():
    assert "ok" in ALLOWED_DISMISS_BUTTONS
    assert "cancel" in ALLOWED_DISMISS_BUTTONS
    assert "close" in ALLOWED_DISMISS_BUTTONS
    # Malicious or dangerous buttons must never be in dismissal allowlist
    assert "format" not in ALLOWED_DISMISS_BUTTONS
    assert "delete" not in ALLOWED_DISMISS_BUTTONS

