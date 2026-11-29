"""
guards.py — Execution guards: StepCap, StuckDetector, TimeCap.

Why this file:
Prevents the agent from entering infinite loops, wasting system resources,
or getting frozen when a window fails to respond.
"""

import hashlib
import io
import time
from typing import List, Optional, Tuple

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


class StepCap:
    """Limits the total number of actions per run."""

    def __init__(self, max_steps: int = 25):
        self.max_steps = max_steps

    def check(self, current_step: int) -> Tuple[bool, Optional[str]]:
        if current_step >= self.max_steps:
            return True, f"StepCap reached ({current_step}/{self.max_steps} steps)"
        return False, None


class TimeCap:
    """Limits total execution time for a run in seconds."""

    def __init__(self, max_seconds: float = 120.0):
        self.max_seconds = max_seconds
        self.start_time = time.time()

    def check(self) -> Tuple[bool, Optional[str]]:
        elapsed = time.time() - self.start_time
        if elapsed > self.max_seconds:
            return True, f"TimeCap exceeded ({round(elapsed, 1)}s > {self.max_seconds}s)"
        return False, None


class StuckDetector:
    """Detects when the screen has not meaningfully changed for N consecutive steps.

    Compares quantized 64x40 grayscale screen thumbnails (absorbing minor cursor
    blinks affecting <= 3 cells out of 2560, while reliably detecting small
    modal dialogs and typed text inside input fields).  Falls back to MD5 byte
    fingerprints when PIL cannot decode the buffer.
    """

    def __init__(self, threshold_steps: int = 4, cell_diff_tolerance: int = 3):
        self.threshold_steps = threshold_steps
        self.cell_diff_tolerance = cell_diff_tolerance
        self.history_hashes: List[str] = []
        self._history_frames: List[Optional[bytes]] = []

    def _quantized_frame(self, png_bytes: bytes) -> Optional[bytes]:
        if HAS_PIL and png_bytes:
            try:
                img = Image.open(io.BytesIO(png_bytes)).convert("L")
                img_small = img.resize((64, 40), Image.Resampling.BOX)
                return bytes(p // 16 for p in img_small.getdata())
            except Exception:
                return None
        return None

    def compute_fingerprint(self, png_bytes: bytes) -> str:
        """Computes a compact perceptual fingerprint of the screenshot."""
        q_frame = self._quantized_frame(png_bytes)
        if q_frame is not None:
            return hashlib.sha256(q_frame).hexdigest()
        return hashlib.md5(png_bytes).hexdigest()

    def _frames_near_identical(self, idx_a: int, idx_b: int) -> bool:
        fa = self._history_frames[idx_a]
        fb = self._history_frames[idx_b]
        if fa is not None and fb is not None and len(fa) == len(fb):
            changed_cells = sum(1 for a, b in zip(fa, fb) if a != b)
            return changed_cells <= self.cell_diff_tolerance
        return self.history_hashes[idx_a] == self.history_hashes[idx_b]

    def check(self, png_bytes: bytes) -> Tuple[bool, Optional[str]]:
        """Returns (is_stuck, reason)."""
        q_frame = self._quantized_frame(png_bytes)
        fp = hashlib.sha256(q_frame).hexdigest() if q_frame is not None else hashlib.md5(png_bytes).hexdigest()
        self._history_frames.append(q_frame)
        self.history_hashes.append(fp)

        if len(self.history_hashes) >= self.threshold_steps:
            start = len(self.history_hashes) - self.threshold_steps
            base_idx = start
            if all(self._frames_near_identical(base_idx, j) for j in range(start + 1, len(self.history_hashes))):
                return True, f"Screen near-identical for {self.threshold_steps} consecutive steps (hash: {fp[:12]}...)"

        return False, None

    def reset_history(self):
        """Clears perceptual frame and hash history (e.g. after a recovery step)."""
        self.history_hashes.clear()
        self._history_frames.clear()

    def is_stuck(self, png_bytes: bytes) -> bool:
        """Returns True if the screen is stuck."""
        stuck, _ = self.check(png_bytes)
        return stuck


class RecoveryEngine:
    """Multi-tier bounded best-effort recovery state machine for stuck UI mitigation.

    When the StuckDetector signals a frozen UI state, this engine attempts a
    sequence of progressively broader interventions.  These actions are NOT
    guaranteed to be safe in all contexts:

    - Escape can dismiss unsaved dialogs (Tier 1, Tier 2).
    - The neutral-area click (Tier 2) targets the top-right margin (normalized
      950, 50) but may hit window controls on some window managers.
    - Alt+Tab (Tier 3) changes input focus away from the current window; this
      can misdirect subsequent actions if the expected window is no longer active.

    Recovery is therefore described as *bounded best-effort*, not non-destructive.
    After each recovery step, StuckDetector history must be cleared by the caller
    before resuming the main loop.
    """

    def __init__(self, max_retries: int = 3):
        self.attempts = 0
        self.max_retries = max_retries

    def reset(self):
        """Resets attempt counter when screen progresses."""
        self.attempts = 0

    def execute_recovery(self, actions_module) -> str:
        """Executes the next bounded best-effort recovery intervention.

        Each call advances to the next tier.  Callers must clear
        StuckDetector.reset_history() after each call to allow the detector
        to observe whether the intervention had any effect.
        """
        self.attempts += 1

        if self.attempts == 1:
            actions_module.press_key("Escape")
            return "RECOVERY_ESC"
        elif self.attempts == 2:
            # Click neutral top-right margin and clear focus
            if hasattr(actions_module, "execute_click"):
                actions_module.execute_click(950, 50)
            elif hasattr(actions_module, "click"):
                actions_module.click(1200, 40)
            actions_module.press_key("Escape")
            return "RECOVERY_NEUTRAL_CLICK"
        elif self.attempts == 3:
            if hasattr(actions_module, "key_chord"):
                actions_module.key_chord("alt+Tab")
            else:
                actions_module.press_key("alt+Tab")
            return "RECOVERY_ALT_TAB"

        return "RECOVERY_EXHAUSTED"

    def execute_recovery_step(self, actions_module) -> str:
        """Backwards-compatible alias for execute_recovery()."""
        res = self.execute_recovery(actions_module)
        if res == "RECOVERY_ESC":
            return "RECOVERY_ESC_PRESSED"
        elif res == "RECOVERY_NEUTRAL_CLICK":
            return "RECOVERY_NEUTRAL_FOCUS"
        elif res == "RECOVERY_EXHAUSTED":
            return "RECOVERY_FAILED"
        return res
