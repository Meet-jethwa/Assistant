"""
agent/platform/linux_x11.py — Linux X11 + XFCE + AT-SPI backend adapter.
"""

import shlex
import subprocess
from typing import Any, Dict, List, Optional, Tuple

from agent.platform.base import DesktopBackend


class LinuxX11Backend(DesktopBackend):
    """Wraps existing xdotool / scrot / pyatspi primitives under DesktopBackend."""

    name = "linux_x11"

    def get_screen_resolution(self) -> Tuple[int, int]:
        from agent.core import actions
        return actions.get_screen_resolution()

    def take_screenshot(self) -> Tuple[bytes, str]:
        from agent.core import perception
        return perception.take_screenshot()

    def get_ui_tree(
        self,
        target_app: Optional[str] = None,
        max_nodes: int = 120,
        time_budget: float = 4.0,
    ) -> List[Dict[str, Any]]:
        from agent.core import perception
        return perception.get_ui_tree(
            target_app=target_app,
            max_nodes=max_nodes,
            time_budget=time_budget,
        )

    def click(self, x_px: int, y_px: int, button: int = 1) -> Dict[str, Any]:
        from agent.core import actions
        return actions.click(x_px, y_px, button=button)

    def double_click(self, x_px: int, y_px: int) -> Dict[str, Any]:
        from agent.core import actions
        return actions.double_click(x_px, y_px)

    def right_click(self, x_px: int, y_px: int) -> Dict[str, Any]:
        from agent.core import actions
        return actions.right_click(x_px, y_px)

    def mouse_move(self, x_px: int, y_px: int) -> Dict[str, Any]:
        from agent.core import actions
        return actions.mouse_move(x_px, y_px)

    def type_text(self, text: str, delay_ms: int = 20) -> Dict[str, Any]:
        from agent.core import actions
        return actions.type_text(text, delay_ms=delay_ms)

    def press_key(self, key: str) -> Dict[str, Any]:
        from agent.core import actions
        return actions.press_key(key)

    def key_chord(self, *keys: str) -> Dict[str, Any]:
        from agent.core import actions
        return actions.key_chord(*keys)

    def scroll(self, clicks: int, direction: str = "down") -> Dict[str, Any]:
        from agent.core import actions
        return actions.scroll(clicks, direction=direction)

    def launch_process(self, command: str) -> Dict[str, Any]:
        try:
            args = shlex.split(command)
            if not args:
                return {"ok": False, "error": "empty command"}
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "command": command}
        except Exception as e:
            return {"ok": False, "error": str(e)}
