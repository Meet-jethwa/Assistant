"""
common.py — Common helpers for eval task setup, verification, and parameterization.
"""

import os
import shutil
import subprocess
from pathlib import Path


def get_suffix(ctx=None) -> str:
    """Returns filename suffix from perturbation context if present."""
    if ctx is not None and hasattr(ctx, "file_suffix"):
        return ctx.file_suffix
    return ""


def clean_process(proc_name: str) -> None:
    """Safely terminates running GUI instances without matching caller scripts.

    Uses graceful window/daemon shutdown (`thunar -q`, `wmctrl -i -c`) followed by
    case-insensitive exact process matching (`pkill -9 -i -x`), never `pkill -f`.
    """
    low = proc_name.strip().lower()
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")

    if low == "thunar":
        try:
            subprocess.run(["thunar", "-q"], env=env, capture_output=True, timeout=3)
        except Exception:
            pass

    # Close any open X11 windows whose title mentions the target app
    try:
        res = subprocess.run(["wmctrl", "-l"], env=env, capture_output=True, text=True, timeout=2)
        if res.returncode == 0:
            for line in res.stdout.strip().splitlines():
                if low in line.lower() and "xfce4-panel" not in line.lower() and "desktop" not in line.lower():
                    wid = line.split()[0] if line.split() else ""
                    if wid.startswith("0x"):
                        subprocess.run(["wmctrl", "-i", "-c", wid], env=env, capture_output=True, timeout=2)
    except Exception:
        pass

    # Exact case-insensitive process kill (never `-f`, which can kill pytest/python callers)
    targets = [proc_name]
    if low == "firefox":
        targets.append("firefox-esr")
    elif low == "thunar":
        targets.append("Thunar")

    for target in targets:
        try:
            subprocess.run(["pkill", "-9", "-i", "-x", target], capture_output=True, timeout=5)
        except Exception:
            pass


def clean_mousepad_cache() -> None:
    """Cleans editor cache to prevent state carry-over."""
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
