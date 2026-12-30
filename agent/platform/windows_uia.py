"""
agent/platform/windows_uia.py — Experimental Windows backend (pywinauto + mss + pyautogui).

Maps Windows UI Automation (UIA) widgets, mss fast primary-monitor screenshots,
and pyautogui mouse/keyboard synthesis behind `DesktopBackend` so `resolver.py`
and `SemanticSkillAgent` can target Notepad and Windows Explorer.
"""

import base64
import io
import os
import shlex
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    Image = None
    HAS_PIL = False

from agent.platform.base import DesktopBackend

try:
    import mss
    HAS_MSS = True
except ImportError:
    mss = None
    HAS_MSS = False

try:
    import pyautogui
    HAS_PYAUTOGUI = True
except ImportError:
    pyautogui = None
    HAS_PYAUTOGUI = False

try:
    from pywinauto import Desktop as WinDesktop
    HAS_PYWINAUTO = True
except ImportError:
    WinDesktop = None
    HAS_PYWINAUTO = False


_KEY_MAP = {
    "return": "enter",
    "enter": "enter",
    "esc": "esc",
    "escape": "esc",
    "backspace": "backspace",
    "tab": "tab",
    "space": "space",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "home": "home",
    "end": "end",
    "delete": "delete",
    "ctrl": "ctrl",
    "control": "ctrl",
    "control_l": "ctrl",
    "alt": "alt",
    "alt_l": "alt",
    "shift": "shift",
    "shift_l": "shift",
    "super_l": "win",
    "win": "win",
    "f1": "f1",
    "f2": "f2",
    "f3": "f3",
    "f4": "f4",
    "f5": "f5",
}

_UIA_ROLE_MAP = {
    "button": "push button",
    "edit": "text",
    "document": "text",
    "menuitem": "menu item",
    "menu": "menu",
    "listitem": "list item",
    "treeitem": "tree item",
    "list": "list",
    "tabitem": "page tab",
    "tab": "page tab list",
    "combobox": "combo box",
    "window": "frame",
    "pane": "panel",
    "text": "label",
}

_WIN_APP_ALIASES = {
    "text_editor": ("notepad",),
    "notepad": ("notepad",),
    "file_manager": ("explorer", "file explorer", "desktop", "folder"),
    "explorer": ("explorer", "file explorer"),
}

ALLOWED_WINDOWS_EXECUTABLES = {
    "notepad",
    "notepad.exe",
    "explorer",
    "explorer.exe",
    "cmd",
    "cmd.exe",
    "calc",
    "calc.exe",
}
_NO_ARGS_WINDOWS_EXECUTABLES = {"cmd", "cmd.exe", "calc", "calc.exe"}
_CONSOLE_WINDOWS_EXECUTABLES = {"cmd", "cmd.exe"}


def map_win_key(key: str) -> str:
    """Normalizes cross-platform key token for pyautogui."""
    raw = (key or "").strip()
    return _KEY_MAP.get(raw.lower(), raw.lower())


def map_uia_role(control_type: Optional[str]) -> str:
    """Normalizes UIA control_type strings to cross-platform resolver roles."""
    ct = (control_type or "").strip().lower()
    return _UIA_ROLE_MAP.get(ct, ct or "unknown")


class WindowsUIABackend(DesktopBackend):
    """Windows desktop backend combining mss (capture), pywinauto (UIA), and pyautogui (input)."""

    name = "windows_uia"

    def __init__(self, monitor_index: int = 1):
        self.monitor_index = monitor_index
        self.last_process: Optional[subprocess.Popen] = None

    def get_screen_resolution(self) -> Tuple[int, int]:
        if HAS_MSS:
            try:
                with mss.MSS() as sct:
                    idx = self.monitor_index if self.monitor_index < len(sct.monitors) else 0
                    mon = sct.monitors[idx]
                    return int(mon["width"]), int(mon["height"])
            except Exception:
                pass
        if HAS_PYAUTOGUI:
            sz = pyautogui.size()
            return int(sz[0]), int(sz[1])
        raise RuntimeError("Neither mss nor pyautogui is available to determine screen geometry.")

    def take_screenshot(self) -> Tuple[bytes, str]:
        if not HAS_PIL or Image is None:
            raise RuntimeError("Pillow (PIL) is not installed for WindowsUIABackend screenshots.")
        if not HAS_MSS:
            raise RuntimeError("mss is not installed for WindowsUIABackend screenshots.")
        try:
            with mss.MSS() as sct:
                idx = self.monitor_index if self.monitor_index < len(sct.monitors) else 0
                raw = sct.grab(sct.monitors[idx])
                img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        except Exception as e:
            raise RuntimeError(
                f"Windows screenshot capture failed (desktop may be locked or non-interactive): {e}"
            ) from e

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        b64_str = base64.b64encode(png_bytes).decode("utf-8")
        return png_bytes, b64_str

    def _window_matches_app(self, win_title: str, class_name: str, target_app: Optional[str]) -> bool:
        if not target_app:
            return True
        aliases = _WIN_APP_ALIASES.get(target_app.lower(), (target_app.lower(),))
        hay = f"{win_title} {class_name}".lower()
        return any(a in hay for a in aliases)

    def get_ui_tree(
        self,
        target_app: Optional[str] = None,
        max_nodes: int = 120,
        time_budget: float = 4.0,
    ) -> List[Dict[str, Any]]:
        if not HAS_PYWINAUTO:
            return []
        try:
            screen_w, screen_h = self.get_screen_resolution()
        except Exception:
            screen_w, screen_h = 1920, 1080

        deadline = time.time() + max(0.5, time_budget)
        elements: List[Dict[str, Any]] = []
        desk = WinDesktop(backend="uia")

        try:
            top_windows = desk.windows()
        except Exception:
            return []

        for win in top_windows:
            if time.time() > deadline or len(elements) >= max_nodes:
                break
            try:
                title = str(win.window_text() or "")
                cls_name = str(getattr(win.element_info, "class_name", "") or "")
            except Exception:
                continue

            if not self._window_matches_app(title, cls_name, target_app):
                continue

            app_tag = (target_app or title or cls_name or "windows").lower()
            try:
                descendants = win.descendants()
            except Exception:
                descendants = []

            for el in [win] + list(descendants):
                if time.time() > deadline or len(elements) >= max_nodes:
                    break
                try:
                    r = el.rectangle()
                    w = int(r.width())
                    h = int(r.height())
                    x = int(r.left)
                    y = int(r.top)
                    if w <= 0 or h <= 0:
                        continue
                    ct = getattr(el.element_info, "control_type", None)
                    role = map_uia_role(ct)
                    name = str(el.window_text() or "").strip()
                    visible = bool(el.is_visible()) if hasattr(el, "is_visible") else True
                    if not name and role not in ("text", "list", "page tab list", "frame"):
                        continue

                    elements.append({
                        "name": name,
                        "role": role,
                        "bbox": [x, y, w, h],
                        "bbox_norm": [
                            max(0, min(1000, int(round((x / screen_w) * 1000)))),
                            max(0, min(1000, int(round((y / screen_h) * 1000)))),
                            max(0, min(1000, int(round((w / screen_w) * 1000)))),
                            max(0, min(1000, int(round((h / screen_h) * 1000)))),
                        ],
                        "visible": visible,
                        "showing": visible,
                        "path": f"windows/{app_tag}/{role}",
                    })
                except Exception:
                    continue

        return elements

    def _safe_xy(self, x_px: int, y_px: int) -> Tuple[int, int]:
        try:
            w, h = self.get_screen_resolution()
        except Exception:
            w, h = 1920, 1080
        # Keep 1px away from screen corners so pyautogui corner failsafe is not tripped inadvertently
        return max(1, min(w - 2, int(x_px))), max(1, min(h - 2, int(y_px)))

    def click(self, x_px: int, y_px: int, button: int = 1) -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        sx, sy = self._safe_xy(x_px, y_px)
        btn = {1: "left", 2: "middle", 3: "right"}.get(button, "left")
        try:
            pyautogui.click(sx, sy, button=btn)
            return {"ok": True, "x": sx, "y": sy, "button": btn}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def double_click(self, x_px: int, y_px: int) -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        sx, sy = self._safe_xy(x_px, y_px)
        try:
            pyautogui.doubleClick(sx, sy)
            return {"ok": True, "x": sx, "y": sy}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def right_click(self, x_px: int, y_px: int) -> Dict[str, Any]:
        return self.click(x_px, y_px, button=3)

    def mouse_move(self, x_px: int, y_px: int) -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        sx, sy = self._safe_xy(x_px, y_px)
        try:
            pyautogui.moveTo(sx, sy)
            return {"ok": True, "x": sx, "y": sy}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def type_text(self, text: str, delay_ms: int = 20) -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        try:
            interval = max(0.0, delay_ms / 1000.0)
            lines = text.split("\n")
            for idx, part in enumerate(lines):
                if part:
                    pyautogui.write(part, interval=interval)
                if idx < len(lines) - 1:
                    pyautogui.press("enter")
            return {"ok": True, "text": text}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def press_key(self, key: str) -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        try:
            if "+" in key:
                parts = [map_win_key(p) for p in key.split("+") if p.strip()]
                pyautogui.hotkey(*parts)
                return {"ok": True, "keys": parts}
            mapped = map_win_key(key)
            pyautogui.press(mapped)
            return {"ok": True, "key": mapped}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def key_chord(self, *keys: str) -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        try:
            parts = [map_win_key(k) for k in keys if k.strip()]
            pyautogui.hotkey(*parts)
            return {"ok": True, "keys": parts}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def scroll(self, clicks: int, direction: str = "down") -> Dict[str, Any]:
        if not HAS_PYAUTOGUI:
            return {"ok": False, "error": "pyautogui is not installed"}
        try:
            amount = -abs(int(clicks)) * 120 if direction == "down" else abs(int(clicks)) * 120
            pyautogui.scroll(amount)
            return {"ok": True, "clicks": clicks, "direction": direction}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def launch_process(self, command: str) -> Dict[str, Any]:
        try:
            args = shlex.split(command, posix=False)
            if not args:
                return {"ok": False, "error": "empty launch command"}
            raw_exe = args[0].strip("\"'")
            if any(sep in raw_exe for sep in ("/", "\\", ":")):
                return {"ok": False, "error": f"Executable paths are not permitted in Windows allowlist: '{raw_exe}'"}
            exe = raw_exe.lower()
            if exe not in ALLOWED_WINDOWS_EXECUTABLES:
                return {"ok": False, "error": f"Executable '{exe}' not in Windows allowlist {sorted(ALLOWED_WINDOWS_EXECUTABLES)}"}
            cleaned_args = [a.strip("\"'") for a in args]
            if exe in _NO_ARGS_WINDOWS_EXECUTABLES and len(cleaned_args) > 1:
                return {"ok": False, "error": f"Arguments are not permitted when launching '{exe}'"}
            popen_kwargs: Dict[str, Any] = {"shell": False}
            if exe in _CONSOLE_WINDOWS_EXECUTABLES:
                # Open cmd.exe in a separate console window so it does not take over the assistant CLI.
                popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            proc = subprocess.Popen(cleaned_args, **popen_kwargs)
            self.last_process = proc
            pid = proc.pid if isinstance(getattr(proc, "pid", None), int) else None
            out: Dict[str, Any] = {"ok": True, "command": cleaned_args, "pid": pid}
            if "creationflags" in popen_kwargs:
                out["creationflags"] = popen_kwargs["creationflags"]
            return out
        except Exception as e:
            return {"ok": False, "error": str(e)}
