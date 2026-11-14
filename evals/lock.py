"""
lock.py — Single-instance display lock to prevent concurrent evaluation runs.

Refuses to start if another evaluation run is currently active on the virtual display.
"""

import os
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

LOCK_FILE = Path(tempfile.gettempdir()) / "computer_agent_eval.lock"


def is_pid_alive(pid: int) -> bool:
    """Checks whether a process with the given PID is currently alive."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            h_process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not h_process:
                return False
            exit_code = ctypes.c_ulong()
            success = kernel32.GetExitCodeProcess(h_process, ctypes.byref(exit_code))
            kernel32.CloseHandle(h_process)
            return bool(success and exit_code.value == STILL_ACTIVE)
        except Exception:
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


@contextmanager
def eval_lock(lock_path: Path = LOCK_FILE):
    """Context manager acquiring an exclusive evaluation lock.

    Exits immediately with code 1 if another live process holds the lock.
    """
    if lock_path.exists():
        try:
            content = lock_path.read_text(encoding="utf-8").strip().splitlines()
            if content:
                holding_pid = int(content[0])
                cmdline = content[1] if len(content) > 1 else "unknown"
                if is_pid_alive(holding_pid):
                    sys.stderr.write(
                        f"\n[CONCURRENCY BLOCKED] Another evaluation run is already running!\n"
                        f"  Holding PID: {holding_pid}\n"
                        f"  Command:     {cmdline}\n"
                        f"  Lockfile:    {lock_path}\n"
                        f"Refusing to run concurrently on virtual display.\n\n"
                    )
                    sys.exit(1)
                else:
                    # Stale lock from a crashed process
                    sys.stderr.write(
                        f"[Lock] Cleaning up stale lock from terminated PID {holding_pid}.\n"
                    )
                    lock_path.unlink(missing_ok=True)
        except (ValueError, IOError) as err:
            sys.stderr.write(f"[Lock] Notice: Overwriting unreadable lock file ({err}).\n")
            lock_path.unlink(missing_ok=True)

    # Acquire lock
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w", encoding="utf-8") as f:
        f.write(f"{os.getpid()}\n{' '.join(sys.argv)}\n{time.time()}\n")
        f.flush()

    try:
        yield
    finally:
        try:
            if lock_path.exists():
                lines = lock_path.read_text(encoding="utf-8").strip().splitlines()
                if lines and int(lines[0]) == os.getpid():
                    lock_path.unlink(missing_ok=True)
        except Exception:
            pass
