"""
agent/platform/base.py — Abstract OS desktop backend for cross-platform automation.

Phase 8 experiment (off main branch). Standardizes screen geometry, screenshot
capture, accessibility tree retrieval, mouse/keyboard synthesis, and safe process
launch across Linux X11 (xdotool/scrot/pyatspi) and Windows UIA
(pywinauto/mss/pyautogui).
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple


class DesktopBackend(ABC):
    """OS abstraction interface for screenshot, input, and accessibility inspection."""

    name: str = "base"

    @abstractmethod
    def get_screen_resolution(self) -> Tuple[int, int]:
        """Returns active primary screen (width, height) in physical pixels."""

    @abstractmethod
    def take_screenshot(self) -> Tuple[bytes, str]:
        """Captures full screen screenshot, returning (png_bytes, base64_png_str)."""

    @abstractmethod
    def get_ui_tree(
        self,
        target_app: Optional[str] = None,
        max_nodes: int = 120,
        time_budget: float = 4.0,
    ) -> List[Dict[str, Any]]:
        """Returns normalized interactive accessibility widgets."""

    @abstractmethod
    def click(self, x_px: int, y_px: int, button: int = 1) -> Dict[str, Any]:
        """Clicks physical pixel coordinate."""

    @abstractmethod
    def double_click(self, x_px: int, y_px: int) -> Dict[str, Any]:
        """Double-clicks physical pixel coordinate."""

    @abstractmethod
    def right_click(self, x_px: int, y_px: int) -> Dict[str, Any]:
        """Right-clicks physical pixel coordinate."""

    @abstractmethod
    def mouse_move(self, x_px: int, y_px: int) -> Dict[str, Any]:
        """Moves mouse cursor to physical pixel coordinate."""

    @abstractmethod
    def type_text(self, text: str, delay_ms: int = 20) -> Dict[str, Any]:
        """Types literal text string."""

    @abstractmethod
    def press_key(self, key: str) -> Dict[str, Any]:
        """Presses single key or '+'-separated shortcut chord."""

    @abstractmethod
    def key_chord(self, *keys: str) -> Dict[str, Any]:
        """Presses modifier+key chord."""

    @abstractmethod
    def scroll(self, clicks: int, direction: str = "down") -> Dict[str, Any]:
        """Scrolls vertically by click notches."""

    @abstractmethod
    def launch_process(self, command: str) -> Dict[str, Any]:
        """Launches an allowlisted desktop application without shell injection."""

    def denormalize_coords(self, x_norm: int, y_norm: int) -> Tuple[int, int]:
        """Converts [0, 1000] normalized coordinates to clamped physical pixel coordinates."""
        w, h = self.get_screen_resolution()
        x_px = max(0, min(w - 1, int(round((x_norm / 1000.0) * w))))
        y_px = max(0, min(h - 1, int(round((y_norm / 1000.0) * h))))
        return x_px, y_px

    def normalize_coords(self, x_px: int, y_px: int) -> Tuple[int, int]:
        """Converts physical pixel coordinates to clamped [0, 1000] normalized coordinates."""
        w, h = self.get_screen_resolution()
        x_norm = max(0, min(1000, int(round((x_px / float(w)) * 1000.0))))
        y_norm = max(0, min(1000, int(round((y_px / float(h)) * 1000.0))))
        return x_norm, y_norm
