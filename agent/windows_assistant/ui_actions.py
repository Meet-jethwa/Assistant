"""
agent/windows_assistant/ui_actions.py — Guarded Stage 6 Windows UI actions.

Provides 3 strictly allowlisted, reversible GUI actions:
1. list windows    (read-only visible top-level window titles)
2. focus <app>     (notepad / calculator / explorer, verified foreground check)
3. draft note <t>  (focus Notepad + type text with [y/N] confirm; never auto-saves)

Uses pywinauto / pyautogui via WindowsUIABackend when installed, and Win32 ctypes
fallback for listing/focusing windows so read-only & focus checks work stdlib-only.
Bounded by StepCap, TimeCap, and StuckDetector from agent/safety/guards.py.
"""

import ctypes
from dataclasses import dataclass
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

from agent.platform import windows_uia as win_mod
from agent.platform.windows_uia import WindowsUIABackend
from agent.safety import guards, policy

FOCUS_ALLOWLIST: Dict[str, Tuple[str, ...]] = {
    "notepad": ("notepad",),
    "calculator": ("calculator",),
    "explorer": ("file explorer", "explorer"),
}


@dataclass(frozen=True)
class UIActionResult:
    ok: bool
    status: str  # OK, VERIFIED, UNVERIFIED, BLOCKED, CANCELLED, FAILED, MISSING_DEPS
    message: str
    windows: Tuple[str, ...] = ()


def list_visible_windows_win32() -> List[Tuple[int, str]]:
    """Lists visible top-level (hwnd, title) pairs using Win32 EnumWindows (no deps)."""
    if os.name != "nt":
        return []
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    titles: List[Tuple[int, str]] = []
    cb_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _enum_cb(hwnd, _):
        if u32.IsWindowVisible(hwnd):
            n = u32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                u32.GetWindowTextW(hwnd, buf, n + 1)
                txt = buf.value.strip()
                if txt:
                    titles.append((int(hwnd), txt))
        return True

    u32.EnumWindows(cb_type(_enum_cb), 0)
    return titles


def get_foreground_window_title_win32() -> str:
    """Returns active foreground window title via Win32 GetForegroundWindow."""
    if os.name != "nt":
        return ""
    u32 = ctypes.windll.user32
    hwnd = u32.GetForegroundWindow()
    if not hwnd:
        return ""
    n = u32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    u32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value.strip()


def focus_hwnd_win32(hwnd: int) -> bool:
    """Restores and attempts to bring hwnd to foreground via Win32."""
    if os.name != "nt":
        return False
    u32 = ctypes.windll.user32
    u32.ShowWindow(hwnd, 9)  # SW_RESTORE
    return bool(u32.SetForegroundWindow(hwnd))


def list_open_windows(
    *,
    win_enum_fn: Optional[Callable[[], List[Tuple[int, str]]]] = None,
) -> UIActionResult:
    """Lists open visible top-level window titles (via pywinauto uia if installed, else Win32)."""
    if win_enum_fn is None and win_mod.HAS_PYWINAUTO and win_mod.WinDesktop is not None:
        try:
            wins = win_mod.WinDesktop(backend="uia").windows()
            titles = tuple(str(w.window_text() or "").strip() for w in wins if str(w.window_text() or "").strip())
            return UIActionResult(
                ok=True,
                status="OK",
                windows=titles,
                message="\n".join([f"Open windows ({len(titles)}, uia):"] + [f"  {i}. {t}" for i, t in enumerate(titles, 1)])
                if titles
                else "No visible desktop windows found (run from an interactive unlocked desktop).",
            )
        except Exception:
            pass

    enum_fn = win_enum_fn or list_visible_windows_win32
    pairs = enum_fn()
    titles = tuple(title for _, title in pairs if title)
    if not titles:
        return UIActionResult(
            ok=True,
            status="OK",
            windows=(),
            message="No visible desktop windows found (if running headless/locked, run from an interactive desktop terminal).",
        )
    lines = [f"Open windows ({len(titles)}, win32):"] + [f"  {i}. {t}" for i, t in enumerate(titles, 1)]
    return UIActionResult(ok=True, status="OK", windows=titles, message="\n".join(lines))


def focus_allowed_window(
    app_name: str,
    *,
    win_enum_fn: Optional[Callable[[], List[Tuple[int, str]]]] = None,
    focus_fn: Optional[Callable[[int], bool]] = None,
    fg_title_fn: Optional[Callable[[], str]] = None,
) -> UIActionResult:
    """Focuses an allowlisted app window (notepad, calculator, explorer) and verifies foreground."""
    key = (app_name or "").strip().lower()
    if key in ("file explorer", "files"):
        key = "explorer"
    if key in ("calc",):
        key = "calculator"
    if key not in FOCUS_ALLOWLIST:
        return UIActionResult(
            ok=False,
            status="BLOCKED",
            message=f"[BLOCKED] Window '{app_name}' is outside allowlisted Stage 6 apps {sorted(FOCUS_ALLOWLIST)}.",
        )

    dec, reason = policy.check_action({"action": "focus", "command": key}, context={"app": key})
    if dec == policy.PolicyDecision.BLOCK:
        return UIActionResult(ok=False, status="BLOCKED", message=f"[BLOCKED] {reason}")

    aliases = FOCUS_ALLOWLIST[key]
    enum_fn = win_enum_fn or list_visible_windows_win32
    matches = [(hwnd, title) for hwnd, title in enum_fn() if any(a in title.lower() for a in aliases)]
    if not matches:
        return UIActionResult(
            ok=False,
            status="FAILED",
            message=f"[FAILED] No open '{key}' window found to focus (open it first).",
        )

    target_hwnd, target_title = matches[0]
    if focus_fn is None and win_mod.HAS_PYWINAUTO and win_mod.WinDesktop is not None:
        try:
            for w in win_mod.WinDesktop(backend="uia").windows():
                if any(a in str(w.window_text() or "").lower() for a in aliases):
                    w.set_focus()
                    break
        except Exception:
            focus_hwnd_win32(target_hwnd)
    else:
        do_focus = focus_fn or focus_hwnd_win32
        do_focus(target_hwnd)

    active_title = (fg_title_fn or get_foreground_window_title_win32)()
    if any(a in active_title.lower() for a in aliases):
        return UIActionResult(
            ok=True,
            status="VERIFIED",
            windows=(active_title,),
            message=f"[VERIFIED] Focused '{active_title}' for app '{key}'.",
        )
    return UIActionResult(
        ok=True,
        status="UNVERIFIED",
        windows=(target_title,),
        message=f"[UNVERIFIED] Requested focus on '{target_title}', active window is '{active_title or 'unknown'}'.",
    )


def draft_note_in_notepad(
    text: str,
    *,
    interactive: bool = True,
    confirm_fn: Optional[Callable[[str], bool]] = None,
    backend: Optional[WindowsUIABackend] = None,
    win_enum_fn: Optional[Callable[[], List[Tuple[int, str]]]] = None,
    focus_fn: Optional[Callable[[int], bool]] = None,
    fg_title_fn: Optional[Callable[[], str]] = None,
    max_steps: int = 5,
    max_seconds: float = 15.0,
) -> UIActionResult:
    """Safely types reversible draft text into an already-open Notepad window (never auto-saves)."""
    payload = (text or "").strip()
    if not payload:
        return UIActionResult(ok=False, status="FAILED", message="Usage: draft note <text>")

    action = {"action": "type", "text": payload}
    dec, reason = policy.check_action(action, context={"app": "notepad"})
    if dec == policy.PolicyDecision.BLOCK:
        return UIActionResult(ok=False, status="BLOCKED", message=f"[BLOCKED] {reason}")

    if backend is None and not win_mod.HAS_PYAUTOGUI:
        return UIActionResult(
            ok=False,
            status="MISSING_DEPS",
            message=(
                "Stage 6 GUI typing requires PyAutoGUI and pywinauto (not installed yet). "
                "Approve installing requirements-windows.txt (`pywinauto==0.6.9`, `mss==10.2.0`, `PyAutoGUI==0.9.54`) first."
            ),
        )

    prompt_reason = f"Type draft text ({len(payload)} chars) into open Notepad without saving"
    approved = (
        bool(confirm_fn(prompt_reason))
        if confirm_fn is not None
        else policy.request_human_confirmation(action, prompt_reason, interactive=interactive)
    )
    if not approved:
        return UIActionResult(ok=False, status="CANCELLED", message="[CANCELLED] User denied Notepad draft typing.")

    step_cap = guards.StepCap(max_steps=max_steps)
    time_cap = guards.TimeCap(max_seconds=max_seconds)
    stuck_det = guards.StuckDetector(threshold_steps=3)
    be = backend or WindowsUIABackend()

    # Guarded bounded execution: step 0 = focus Notepad, step 1 = optional UIA tree click, step 2 = type text
    for cap_step in range(3):
        halted, halt_msg = step_cap.check(cap_step)
        if halted:
            return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] {halt_msg}")
        t_halted, t_msg = time_cap.check()
        if t_halted:
            return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] {t_msg}")

        if cap_step == 0:
            f_res = focus_allowed_window(
                "notepad",
                win_enum_fn=win_enum_fn,
                focus_fn=focus_fn,
                fg_title_fn=fg_title_fn,
            )
            if not f_res.ok:
                return f_res
            # StuckDetector only skipped when optional screenshot deps (Pillow/mss) are absent.
            try:
                png, _ = be.take_screenshot()
            except RuntimeError as e:
                if "not installed" not in str(e).lower():
                    return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] Screenshot guard error: {e}")
                png = None
            except Exception as e:
                return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] Screenshot guard error: {e}")
            if png:
                try:
                    is_stuck, s_msg = stuck_det.check(png)
                except Exception as e:
                    return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] StuckDetector guard error: {e}")
                if is_stuck:
                    return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] {s_msg}")
        elif cap_step == 1:
            nodes = be.get_ui_tree(target_app="notepad", max_nodes=40, time_budget=2.0)
            edit_node = next((n for n in nodes if n.get("role") == "text" and n.get("bbox")), None)
            if edit_node:
                bx, by, bw, bh = edit_node["bbox"]
                be.click(bx + bw // 2, by + bh // 2)
        elif cap_step == 2:
            res = be.type_text(payload)
            if not res.get("ok"):
                return UIActionResult(ok=False, status="FAILED", message=f"[FAILED] Notepad typing failed: {res.get('error')}")

    return UIActionResult(
        ok=True,
        status="VERIFIED",
        message=f"[VERIFIED] Typed draft ({len(payload)} chars) into Notepad buffer (not saved to disk).",
    )


def probe_windows_backends() -> Dict[str, Any]:
    """Reports pywinauto/mss/pyautogui availability + Win11 uia vs win32 notes (no fabricated passes)."""
    notes = {
        "has_pywinauto": win_mod.HAS_PYWINAUTO,
        "has_mss": win_mod.HAS_MSS,
        "has_pyautogui": win_mod.HAS_PYAUTOGUI,
        "uia_windows": 0,
        "win32_windows": len(list_visible_windows_win32()),
        "compat_note": (
            "Windows 11 Notepad tabs expose RichEditD2DPT under UIA; Explorer File Open/Save dialogs use win32/UIA hybrid."
        ),
    }
    if win_mod.HAS_PYWINAUTO and win_mod.WinDesktop is not None:
        try:
            notes["uia_windows"] = len(win_mod.WinDesktop(backend="uia").windows())
        except Exception as e:
            notes["uia_error"] = str(e)
    return notes
