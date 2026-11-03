"""
common.py — Common helpers for eval task setup, verification, and parameterization.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Optional


def get_suffix(ctx=None) -> str:
    """Returns filename suffix from perturbation context if present."""
    if ctx is not None and hasattr(ctx, "file_suffix"):
        return ctx.file_suffix
    return ""


def clean_process(proc_name: str) -> None:
    """Terminates any running instances of proc_name."""
    subprocess.run(["pkill", "-9", "-f", proc_name], capture_output=True)


def clean_mousepad_cache() -> None:
    """Cleans editor cache to prevent state carry-over."""
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)

