"""
test_lock.py — Unit test asserting eval_lock refuses concurrent execution.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
PROJECT_ROOT = Path(__file__).resolve().parent.parent.as_posix()

from evals.lock import eval_lock


def test_lock_allows_single_process():
    with tempfile.NamedTemporaryFile(suffix=".lock", delete=False) as tf:
        lock_p = Path(tf.name)

    try:
        # First process acquires cleanly
        with eval_lock(lock_p):
            assert lock_p.exists()
            content = lock_p.read_text(encoding="utf-8").strip().splitlines()
            assert int(content[0]) == os.getpid()

        # Lock is released upon context exit
        assert not lock_p.exists()
    finally:
        lock_p.unlink(missing_ok=True)


def test_lock_refuses_concurrent_process():
    with tempfile.NamedTemporaryFile(suffix=".lock", delete=False) as tf:
        lock_p = Path(tf.name)

    try:
        with eval_lock(lock_p):
            # Spawn a second process attempting to acquire the same lock
            code = (
                f"import sys; from pathlib import Path; "
                f"sys.path.insert(0, '{PROJECT_ROOT}'); "
                f"from evals.lock import eval_lock; "
                f"eval_lock(Path(r'{lock_p}')).__enter__()"
            )
            proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
            # The second process MUST fail with exit code 1
            assert proc.returncode == 1
            assert "CONCURRENCY BLOCKED" in proc.stderr
    finally:
        lock_p.unlink(missing_ok=True)


if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parent.parent.as_posix()
    test_lock_allows_single_process()
    test_lock_refuses_concurrent_process()
    print("ALL LOCK TESTS PASSED")
