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

    Uses a downscaled perceptual hash or block hash of the screenshot.
    """

    def __init__(self, threshold_steps: int = 4):
        self.threshold_steps = threshold_steps
        self.history_hashes: List[str] = []

    def compute_fingerprint(self, png_bytes: bytes) -> str:
        """Computes a lightweight perceptual fingerprint of the screenshot."""
        if HAS_PIL and png_bytes:
            try:
                img = Image.open(io.BytesIO(png_bytes)).convert("L")
                # Downsample to 16x16 to absorb minor cursor blinks
                img_small = img.resize((16, 16), Image.Resampling.BOX)
                pixels = list(img_small.getdata())
                avg = sum(pixels) / len(pixels)
                bits = "".join("1" if p > avg else "0" for p in pixels)
                return hex(int(bits, 2))[2:].zfill(64)
            except Exception:
                pass

        # Robust fallback: MD5 hash of raw bytes
        return hashlib.md5(png_bytes).hexdigest()

    def check(self, png_bytes: bytes) -> Tuple[bool, Optional[str]]:
        """Returns (is_stuck, reason)."""
        fp = self.compute_fingerprint(png_bytes)
        self.history_hashes.append(fp)

        if len(self.history_hashes) >= self.threshold_steps:
            recent = self.history_hashes[-self.threshold_steps:]
            # Check if all recent hashes are identical
            if len(set(recent)) == 1:
                return True, f"Screen unchanged for {self.threshold_steps} consecutive steps (perceptual hash: {fp[:12]}...)"

        return False, None
