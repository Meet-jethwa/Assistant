"""
perception.py — The robot's eyes (Screenshots & Accessibility Tree).

Why this file exists:
The robot needs to see the current state of the screen before deciding its next move.
- Phase 1: Captures the virtual screen (DISPLAY=:1) at 1280x800 resolution via scrot.
- Phase 4: Reads the accessibility tree (AT-SPI) to provide semantic UI elements
           (buttons, text entries, menus) alongside pixel coordinates.
"""

import base64
import os
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple

TARGET_WIDTH = 1280
TARGET_HEIGHT = 800
DEFAULT_DISPLAY = os.environ.get("DISPLAY", ":1")

# Setting: whether to query and pass UI tree to model
USE_UI_TREE = False


def take_screenshot() -> Tuple[bytes, str]:
    """Captures a screenshot of the virtual display.

    Returns:
        (png_bytes, base64_string)
    """
    env = os.environ.copy()
    env["DISPLAY"] = DEFAULT_DISPLAY

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_file:
        tmp_path = tmp_file.name

    try:
        cmd = ["scrot", "--overwrite", tmp_path]
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=10)
        if proc.returncode != 0:
            raise RuntimeError(f"scrot failed (exit {proc.returncode}): {proc.stderr}")

        with open(tmp_path, "rb") as f:
            png_bytes = f.read()

        if not png_bytes:
            raise RuntimeError("scrot generated an empty screenshot file.")

        b64_str = base64.b64encode(png_bytes).decode("utf-8")
        return png_bytes, b64_str

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def get_ui_tree() -> List[Dict[str, Any]]:
    """Retrieves a compact accessibility tree of interactive elements.

    Returns a short list of clickable or typeable UI elements:
    [{"role": "push button", "name": "Save", "bbox": [x, y, w, h]}, ...]

    Gracefully falls back to window inspection or an empty list if AT-SPI is unavailable.
    """
    if not USE_UI_TREE:
        return []

    elements: List[Dict[str, Any]] = []

    # Method 1: Try pyatspi if installed
    try:
        import pyatspi
        reg = pyatspi.Registry
        desktop = reg.getDesktop(0)

        def walk(acc, depth=0):
            if depth > 5 or len(elements) >= 30:
                return
            try:
                role = acc.getRoleName()
                name = acc.name or ""
                state = acc.getState()

                # Filter only visible and actionable elements
                is_visible = pyatspi.STATE_VISIBLE in state.getStates()
                is_interactive = any(
                    s in state.getStates()
                    for s in [pyatspi.STATE_FOCUSABLE, pyatspi.STATE_SELECTABLE, pyatspi.STATE_EDITABLE]
                )

                if is_visible and (is_interactive or role in ["push button", "menu item", "text", "page"]):
                    try:
                        comp = acc.queryComponent()
                        bbox = comp.getExtents(pyatspi.DESKTOP_COORDS)
                        # Filter elements with positive geometry
                        if bbox.width > 5 and bbox.height > 5:
                            elements.append({
                                "role": role,
                                "name": name[:50],
                                "bbox": [bbox.x, bbox.y, bbox.width, bbox.height],
                            })
                    except Exception:
                        pass

                for child in acc:
                    if child:
                        walk(child, depth + 1)
            except Exception:
                pass

        for app in desktop:
            if app:
                walk(app)

        if elements:
            return elements[:25]
    except Exception:
        pass

    # Method 2: Fallback to visible X11 window titles and geometry via xdotool
    try:
        env = os.environ.copy()
        env["DISPLAY"] = DEFAULT_DISPLAY
        res = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--name", "."],
            env=env,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0:
            wids = res.stdout.strip().split()
            for wid in wids[:10]:
                name_proc = subprocess.run(
                    ["xdotool", "getwindowname", wid],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                geom_proc = subprocess.run(
                    ["xdotool", "getwindowgeometry", wid],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                wname = name_proc.stdout.strip()
                if wname:
                    elements.append({
                        "role": "window",
                        "name": wname,
                        "wid": wid,
                    })
    except Exception:
        pass

    return elements
