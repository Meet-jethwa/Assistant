"""
actions.py — The robot's hands.

Why this file exists:
The AI model outputs text decisions like 'click(x=100, y=200)' or 'type("hello")'.
This file translates those high-level decisions into actual OS-level mouse and keyboard
events using `xdotool` on the virtual screen (DISPLAY=:1).

Safety rule for this file:
Functions must NEVER raise unhandled exceptions and crash the agent loop.
They return {"ok": True} or {"ok": False, "error": "<reason>"}.
"""

import os
import subprocess
import time
from typing import Any, Dict

# Ensure we always target the virtual display :1
DEFAULT_DISPLAY = os.environ.get("DISPLAY", ":1")


def _get_win_backend():
    """Returns WindowsUIABackend when AGENT_PLATFORM=windows, else None."""
    try:
        from agent.platform import WindowsUIABackend, is_windows_backend_active
        if is_windows_backend_active():
            return WindowsUIABackend()
    except Exception:
        pass
    return None


def get_screen_resolution() -> tuple[int, int]:
    """Queries active display dimensions via Windows backend or Linux xdotool.

    Raises RuntimeError if the display geometry cannot be determined.
    Callers that need a safe fallback should catch RuntimeError explicitly
    and supply a known resolution; silent fallback is intentionally removed
    so that callers are aware when they are operating without valid display info.
    """
    win = _get_win_backend()
    if win is not None:
        return win.get_screen_resolution()

    env = os.environ.copy()
    env["DISPLAY"] = DEFAULT_DISPLAY
    try:
        output = subprocess.check_output(
            ["xdotool", "getdisplaygeometry"],
            env=env,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).decode().strip()
        width, height = map(int, output.split())
        return width, height
    except Exception as e:
        raise RuntimeError(
            f"Cannot determine display geometry from xdotool: {e}. "
            "Ensure DISPLAY is set correctly and xdotool is installed."
        ) from e


# Alias matching get_active_display_geometry
get_active_display_geometry = get_screen_resolution


def denormalize_coords(x_norm: int, y_norm: int) -> tuple[int, int]:
    """Converts 0-1000 scale coordinates to actual screen pixel coordinates."""
    screen_w, screen_h = get_screen_resolution()
    
    # Scale and round
    x_px = int(round((x_norm / 1000.0) * screen_w))
    y_px = int(round((y_norm / 1000.0) * screen_h))
    
    # Clamp bounds to screen boundaries
    x_px = max(0, min(screen_w - 1, x_px))
    y_px = max(0, min(screen_h - 1, y_px))
    
    return x_px, y_px


# Alias matching denormalize
denormalize = denormalize_coords


def normalize_coords(x_px: int, y_px: int) -> tuple[int, int]:
    """Converts screen pixel coordinates to 0-1000 scale normalized coordinates."""
    screen_w, screen_h = get_screen_resolution()
    x_norm = int(round((x_px / float(screen_w)) * 1000.0))
    y_norm = int(round((y_px / float(screen_h)) * 1000.0))
    x_norm = max(0, min(1000, x_norm))
    y_norm = max(0, min(1000, y_norm))
    return x_norm, y_norm


def _run_xdotool(args: list[str]) -> Dict[str, Any]:
    """Helper to run an xdotool command on the virtual display.

    Why this helper: All actions share the same error-handling, timeout,
    and display environment logic.
    """
    env = os.environ.copy()
    env["DISPLAY"] = DEFAULT_DISPLAY
    cmd = ["xdotool"] + args
    try:
        # 10s timeout prevents the agent from hanging indefinitely if a window blocks
        result = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return {"ok": True}
        else:
            return {"ok": False, "error": result.stderr.strip() or f"Exit code {result.returncode}"}
    except FileNotFoundError:
        return {"ok": False, "error": "xdotool is not installed on this system"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Command timed out: {' '.join(cmd)}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def mouse_move(x: int, y: int) -> Dict[str, Any]:
    """Moves the mouse cursor to (x, y) coordinates on screen."""
    win = _get_win_backend()
    if win is not None:
        return win.mouse_move(x, y)
    return _run_xdotool(["mousemove", "--sync", str(x), str(y)])


def click(x: int, y: int, button: int = 1) -> Dict[str, Any]:
    """Moves to (x, y) and performs a click.

    button 1 = left, button 2 = middle, button 3 = right.
    """
    win = _get_win_backend()
    if win is not None:
        return win.click(x, y, button=button)
    return _run_xdotool(["mousemove", "--sync", str(x), str(y), "click", str(button)])


def double_click(x: int, y: int) -> Dict[str, Any]:
    """Double-clicks at (x, y), e.g. to open icons or select words."""
    win = _get_win_backend()
    if win is not None:
        return win.double_click(x, y)
    # --repeat 2 --delay 100 ensures the desktop registers it as a double-click
    return _run_xdotool(["mousemove", "--sync", str(x), str(y), "click", "--repeat", "2", "--delay", "100", "1"])


def right_click(x: int, y: int) -> Dict[str, Any]:
    """Right-clicks at (x, y) to open context menus."""
    return click(x, y, button=3)


def type_text(text: str, delay_ms: int = 20) -> Dict[str, Any]:
    """Types plain text as keystrokes.

    Why delay_ms: Some GUI text inputs drop characters if sent instantly at 0ms delay.
    """
    if not text:
        return {"ok": True}
    win = _get_win_backend()
    if win is not None:
        return win.type_text(text, delay_ms=delay_ms)
    return _run_xdotool(["type", "--delay", str(delay_ms), text])


def press_key(key: str) -> Dict[str, Any]:
    """Presses a single key or key combination (chord like 'ctrl+s' or 'Return').

    Why translation: Claude often suggests 'Return' or 'enter' or 'BackSpace'.
    We normalize common synonyms to xdotool keysyms.
    """
    win = _get_win_backend()
    if win is not None:
        return win.press_key(key)
    key_map = {
        "enter": "Return",
        "return": "Return",
        "esc": "Escape",
        "escape": "Escape",
        "backspace": "BackSpace",
        "tab": "Tab",
        "space": "space",
        "up": "Up",
        "down": "Down",
        "left": "Left",
        "right": "Right",
    }
    normalized_key = key_map.get(key.strip().lower(), key.strip())
    return _run_xdotool(["key", normalized_key])


def scroll(x: int, y: int, direction: str = "down", amount: int = 3) -> Dict[str, Any]:
    """Scrolls the mouse wheel up or down at coordinate (x, y).

    In X11: button 4 = wheel up, button 5 = wheel down.
    """
    win = _get_win_backend()
    if win is not None:
        move_res = win.mouse_move(x, y)
        if not move_res.get("ok"):
            return move_res
        return win.scroll(amount, direction=direction)
    # Move to the position first so the target window receives the scroll event
    move_res = mouse_move(x, y)
    if not move_res.get("ok"):
        return move_res

    button = 5 if direction.lower() == "down" else 4
    return _run_xdotool(["click", "--repeat", str(amount), str(button)])


def wait(seconds: float) -> Dict[str, Any]:
    """Pauses for a brief duration (e.g. to let an application window open)."""
    try:
        # Cap wait at 10 seconds to avoid wasting execution time
        safe_seconds = min(max(0.0, float(seconds)), 10.0)
        time.sleep(safe_seconds)
        return {"ok": True, "waited": safe_seconds}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def execute_click(x_norm: int, y_norm: int, button: int = 1) -> Dict[str, Any]:
    """Moves to normalized 0-1000 scale coordinates and clicks."""
    x_px, y_px = denormalize_coords(x_norm, y_norm)
    return click(x_px, y_px, button=button)


def execute_pixel_click(x_px: int, y_px: int, button: int = 1) -> Dict[str, Any]:
    """Clicks directly at real screen pixel coordinates."""
    return click(x_px, y_px, button=button)


def execute_double_click(x_norm: int, y_norm: int) -> Dict[str, Any]:
    """Double-clicks at normalized 0-1000 scale coordinates."""
    x_px, y_px = denormalize_coords(x_norm, y_norm)
    return double_click(x_px, y_px)


def move_cursor(x_norm: int, y_norm: int) -> Dict[str, Any]:
    """Moves the cursor to normalized 0-1000 scale coordinates."""
    x_px, y_px = denormalize_coords(x_norm, y_norm)
    return mouse_move(x_px, y_px)


def key_chord(chord: str) -> Dict[str, Any]:
    """Executes a key shortcut chord (e.g. 'ctrl+a', 'alt+Tab')."""
    return press_key(chord)

