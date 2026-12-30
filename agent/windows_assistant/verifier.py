"""
agent/windows_assistant/verifier.py — Closed-loop Windows launch verification (Stage 3).

Stdlib-only process polling via Popen.poll() + Win32 CreateToolhelp32Snapshot (ctypes)
so launcher-stub handoffs (e.g., calc.exe -> CalculatorApp.exe, explorer.exe) verify
cleanly with zero child-process spawning and zero extra dependencies.
"""

import ctypes
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
from typing import Any, Callable, Dict, Optional, Set, Tuple

from agent.windows_assistant.memory import redact_secrets

# shortcut: uses Win32 CreateToolhelp32Snapshot + Popen polling (stdlib); swap in psutil later if cross-OS metrics are needed.

LAUNCHED_VERIFIED = "LAUNCHED_VERIFIED"
LAUNCHED_UNVERIFIED = "LAUNCHED_UNVERIFIED"
FAILED = "FAILED"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTCOMES_LOG_PATH = REPO_ROOT / "data" / "action_outcomes.jsonl"

EXPECTED_IMAGES: Dict[str, Tuple[str, ...]] = {
    "notepad.exe": ("notepad.exe",),
    "calc.exe": ("calculatorapp.exe", "calc.exe", "applicationframehost.exe"),
    "explorer.exe": ("explorer.exe",),
    "cmd.exe": ("cmd.exe",),
}


@dataclass(frozen=True)
class VerificationResult:
    """Structured closed-loop post-launch check result."""

    status: str  # LAUNCHED_VERIFIED, LAUNCHED_UNVERIFIED, or FAILED
    executable: str
    pid: Optional[int]
    reason: str
    matched_image: Optional[str] = None


def list_running_processes() -> Dict[int, str]:
    """Returns {pid: lowercase_image_name} via Win32 Toolhelp32 snapshot (no subprocess)."""
    if os.name != "nt":
        return {}
    from ctypes import wintypes

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(wintypes.ULONG)),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)
    if snap in (None, 0, ctypes.c_void_p(-1).value):
        return {}

    running: Dict[int, str] = {}
    try:
        pe = _PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            running[int(pe.th32ProcessID)] = str(pe.szExeFile).lower()
            ok = k32.Process32NextW(snap, ctypes.byref(pe))
    finally:
        k32.CloseHandle(snap)
    return running


def _check_alive_match(
    exe_lower: str,
    pid: Optional[int],
    rc: Optional[int],
    running: Dict[int, str],
    pre_pids: Set[int],
) -> Optional[Tuple[int, str, str]]:
    expected = EXPECTED_IMAGES.get(exe_lower, (exe_lower,))
    if pid is not None and pid in running:
        return pid, running[pid], f"process alive (pid={pid})"
    for r_pid, img in running.items():
        if img in expected and r_pid not in pre_pids:
            return r_pid, img, f"verified spawned process '{img}' (pid={r_pid})"
    if rc in (0, 1) and exe_lower == "explorer.exe":
        # On Windows 11, explorer.exe returns exit code 1 after handing a new window to the running shell.
        for r_pid, img in running.items():
            if img in expected:
                return r_pid, img, f"verified running image '{img}' after Explorer shell handoff (pid={r_pid})"
    if rc == 0:
        for r_pid, img in running.items():
            if img in expected:
                return r_pid, img, f"verified running image '{img}' after launcher handoff (pid={r_pid})"
    return None


def verify_launch(
    executable: str,
    launch_result: Dict[str, Any],
    *,
    process: Optional[Any] = None,
    pre_pids: Optional[Set[int]] = None,
    timeout_s: float = 2.5,
    poll_interval_s: float = 0.25,
    settle_s: float = 0.20,
    probe_fn: Optional[Callable[[], Dict[int, str]]] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> VerificationResult:
    """Polls Popen + process snapshot to verify whether a launched app is actually running."""
    if not launch_result.get("ok"):
        return VerificationResult(
            status=FAILED,
            executable=executable,
            pid=None,
            reason=str(launch_result.get("error") or "launch failed"),
        )

    raw_pid = launch_result.get("pid")
    pid = raw_pid if isinstance(raw_pid, int) else None
    if pid is None and probe_fn is None:
        return VerificationResult(
            status=LAUNCHED_UNVERIFIED,
            executable=executable,
            pid=None,
            reason="no OS pid available to verify",
        )

    exe_lower = os.path.basename(executable).lower()
    seen_before = set(pre_pids or ())
    probe = probe_fn or list_running_processes
    start = clock_fn()

    while True:
        rc = process.poll() if process is not None and hasattr(process, "poll") else None
        explorer_handoff = exe_lower == "explorer.exe" and rc == 1
        if isinstance(rc, int) and rc != 0 and not explorer_handoff:
            return VerificationResult(
                status=FAILED,
                executable=executable,
                pid=pid,
                reason=f"process exited immediately with code {rc}",
            )

        try:
            running = probe()
        except PermissionError as e:
            return VerificationResult(
                status=FAILED,
                executable=executable,
                pid=pid,
                reason=f"permission denied probing process list: {e}",
            )
        except Exception as e:
            return VerificationResult(
                status=LAUNCHED_UNVERIFIED,
                executable=executable,
                pid=pid,
                reason=f"process probe error: {e}",
            )

        elapsed = clock_fn() - start
        match = _check_alive_match(exe_lower, pid, rc if isinstance(rc, int) else None, running, seen_before)
        if match is not None and (elapsed >= settle_s or match[0] != pid):
            matched_pid, img, note = match
            return VerificationResult(
                status=LAUNCHED_VERIFIED,
                executable=executable,
                pid=matched_pid,
                matched_image=img,
                reason=note,
            )

        if elapsed >= timeout_s:
            if explorer_handoff:
                return VerificationResult(
                    status=FAILED,
                    executable=executable,
                    pid=pid,
                    reason="explorer exited with code 1 and no explorer.exe process was running",
                )
            return VerificationResult(
                status=LAUNCHED_UNVERIFIED,
                executable=executable,
                pid=pid,
                reason=f"timed out after {timeout_s:.1f}s waiting for {executable}",
            )

        sleep_fn(poll_interval_s)


def log_action_outcome(
    *,
    raw_text: str,
    intent: Optional[str],
    executable: Optional[str],
    decision: Optional[str],
    verification_status: str,
    pid: Optional[int],
    reason: str,
    log_path: Path = DEFAULT_OUTCOMES_LOG_PATH,
) -> Path:
    """Appends one structured launch verification row into gitignored JSONL log."""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input": redact_secrets(raw_text.strip()),
        "intent": intent,
        "executable": executable,
        "decision": decision,
        "status": verification_status,
        "pid": pid,
        "reason": reason,
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path
