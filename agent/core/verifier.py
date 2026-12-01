"""
verifier.py — Observable state verifiers and unexpected popup interruption handling.

Why this file exists:
An agent cannot merely assume an action succeeded because xdotool returned code 0.
The verifier checks observable OS reality:
- Is the expected window focused and visible (via wmctrl / AT-SPI)?
- Did the expected file appear on disk?
- Is the modal dialog closed?
- Does expected text exist in the active buffer or screen (via OCR)?

Interruption Handler:
If an unexpected popup (e.g., zenity dialog, notification modal) appears,
it dismisses it using an allowlist of safe buttons ('OK', 'Close', 'Cancel')
and records the interruption before re-attempting the step.
"""

import subprocess
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

from agent.core import actions, perception

ALLOWED_DISMISS_BUTTONS = ["ok", "close", "cancel", "dismiss", "acknowledge"]
_POPUP_TITLE_KEYWORDS = ("system notice", "zenity", "indexing", "warning", "notice", "attention")


def check_and_dismiss_popups() -> Optional[Dict[str, str]]:
    """Checks for unexpected modal dialogs or notification windows and dismisses them safely."""
    import os

    env = os.environ.copy()
    env["DISPLAY"] = env.get("DISPLAY", ":1")

    # 1. Fast X11 window check (~10ms) before doing any uncached D-Bus AT-SPI walk
    wmctrl_lines = []
    has_candidate_popup = False
    wmctrl_ok = False
    try:
        res = subprocess.run(["wmctrl", "-l"], env=env, capture_output=True, text=True, timeout=2)
        if res.returncode == 0:
            wmctrl_ok = True
            wmctrl_lines = res.stdout.strip().splitlines()
            has_candidate_popup = any(
                any(k in line.lower() for k in _POPUP_TITLE_KEYWORDS)
                for line in wmctrl_lines
            )
    except Exception:
        pass

    # Only walk AT-SPI uncached if wmctrl found a candidate modal window (or wmctrl is unavailable)
    tree = perception.get_ui_tree(use_cache=not has_candidate_popup if wmctrl_ok else True)
    popup_wid = next(
        (line.split()[0] for line in wmctrl_lines if any(k in line.lower() for k in _POPUP_TITLE_KEYWORDS) and line.split()),
        "",
    )
    for el in tree:
        role = el.get("role", "").lower()
        name = el.get("name", "").lower()

        if role in ["dialog", "alert", "window"] and any(t in name for t in _POPUP_TITLE_KEYWORDS):
            parent_path = el.get("path", "")
            for child in tree:
                c_role = child.get("role", "").lower()
                c_name = child.get("name", "").lower()
                c_path = child.get("path", "")
                if parent_path and c_path and not c_path.startswith(parent_path):
                    continue
                if c_role in ["push button", "button"] and any(b in c_name for b in ALLOWED_DISMISS_BUTTONS):
                    if popup_wid.startswith("0x"):
                        subprocess.run(["wmctrl", "-i", "-a", popup_wid], env=env, capture_output=True, timeout=2)
                        time.sleep(0.15)
                    bbox = child.get("bbox", [640, 400, 20, 20])
                    cx = bbox[0] + bbox[2] // 2
                    cy = bbox[1] + bbox[3] // 2
                    actions.click(cx, cy)
                    time.sleep(0.5)
                    return {
                        "popup_title": name,
                        "button_dismissed": c_name,
                        "method": "atspi_button_click",
                    }

    # 2. Check X11 window list for zenity or unexpected dialog
    for line in wmctrl_lines:
        l_lower = line.lower()
        if "system notice" in l_lower or "zenity" in l_lower:
            wid = line.split()[0] if line.split() else ""
            if wid.startswith("0x"):
                subprocess.run(["wmctrl", "-i", "-a", wid], env=env, capture_output=True, timeout=2)
                time.sleep(0.15)
            actions.press_key("Return")
            time.sleep(0.4)
            return {
                "popup_title": line,
                "button_dismissed": "Return",
                "method": "x11_key_dismiss",
            }

    return None


def verify_postcondition(condition_spec: Optional[str]) -> Tuple[bool, str]:
    """Verifies observable state against condition specification."""
    if not condition_spec:
        return (True, "no_condition")

    cond = condition_spec.strip()

    # Case: window_focused:<name>
    if cond.startswith("window_focused:"):
        target_name = cond.split(":", 1)[1].strip().lower()
        try:
            res = subprocess.run(["xdotool", "getactivewindow", "getwindowname"], capture_output=True, text=True, timeout=2)
            active_name = res.stdout.strip().lower()
            if target_name in active_name:
                return (True, f"window_focused_match:{active_name}")
            return (False, f"window_not_focused: active='{active_name}', expected='{target_name}'")
        except Exception as e:
            return (False, f"xdotool_error: {e}")

    # Case: window_exists:<name>
    elif cond.startswith("window_exists:"):
        target_name = cond.split(":", 1)[1].strip().lower()
        try:
            res = subprocess.run(["wmctrl", "-l"], capture_output=True, text=True, timeout=2)
            if target_name in res.stdout.lower():
                return (True, f"window_exists:{target_name}")
            return (False, f"window_missing:{target_name}")
        except Exception as e:
            return (False, f"wmctrl_error: {e}")

    # Case: file_exists:<path>
    elif cond.startswith("file_exists:"):
        path_str = cond.split(":", 1)[1].strip()
        f_path = Path(path_str)
        if f_path.exists():
            return (True, f"file_exists:{path_str}")
        return (False, f"file_not_found:{path_str}")

    # Case: text_on_screen:<query>
    elif cond.startswith("text_on_screen:"):
        query = cond.split(":", 1)[1].strip()
        ocr_hits = perception.ocr_find(query)
        if ocr_hits:
            return (True, f"ocr_match:{query}")
        return (False, f"ocr_text_missing:{query}")

    return (True, f"unhandled_condition_passed:{cond}")

