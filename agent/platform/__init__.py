"""
agent/platform/__init__.py — Cross-platform desktop backend selector (Phase 8 experiment).
"""

import os
import sys
from typing import Optional

from agent.platform.base import DesktopBackend
from agent.platform.linux_x11 import LinuxX11Backend
from agent.platform.windows_uia import WindowsUIABackend


def is_windows_backend_active() -> bool:
    env_val = os.environ.get("AGENT_PLATFORM", "").strip().lower()
    return env_val in ("windows", "windows_uia", "win32")


def get_backend(name: Optional[str] = None) -> DesktopBackend:
    """Returns requested DesktopBackend ('linux', 'windows', or 'auto')."""
    target = (name or os.environ.get("AGENT_PLATFORM", "auto")).strip().lower()
    if target in ("windows", "windows_uia", "win32"):
        return WindowsUIABackend()
    if target in ("linux", "linux_x11"):
        return LinuxX11Backend()
    if sys.platform == "win32":
        return WindowsUIABackend()
    return LinuxX11Backend()


__all__ = [
    "DesktopBackend",
    "LinuxX11Backend",
    "WindowsUIABackend",
    "get_backend",
    "is_windows_backend_active",
]
