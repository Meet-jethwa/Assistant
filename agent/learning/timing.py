"""
timing.py — Per-app dynamic wait-time calibration based on observed startup latencies.

Why this file exists:
Baseline A relies on rigid, static sleep durations (e.g. 1.5s). Under system load
or hostile delay perturbations, fixed sleeps are either too short (causing race condition failures)
or too long (wasting time).
Timing calibration records the actual observed time until each app/window becomes ready,
and dynamically adjusts waits to a high percentile (p90) plus a safety margin.
"""

from typing import Optional
import numpy as np
from agent.learning.store import KnowledgeStore


class TimingCalibrator:
    """Dynamically calibrates action and window startup wait times."""

    def __init__(self, store: Optional[KnowledgeStore] = None):
        self.store = store or KnowledgeStore()

    def record_latency(self, app: str, operation: str, observed_seconds: float) -> None:
        """Records observed operation readiness latency."""
        key = f"latency_{operation}"
        # Look for existing item (either candidate or active)
        item = None
        for it in self.store.items.values():
            if it.type == "timing" and it.app == app and it.key == key:
                item = it
                break

        if item is None:
            item = self.store.upsert_candidate(
                item_type="timing",
                app=app,
                key=key,
                value={"observations": [observed_seconds], "calibrated_wait": round(observed_seconds + 0.3, 2)},
            )
        else:
            obs = item.value.get("observations", [])
            obs.append(observed_seconds)
            # Keep rolling window of last 20 observations
            obs = obs[-20:]
            # Compute 90th percentile + margin
            p90 = float(np.percentile(obs, 90))
            calibrated = round(p90 + 0.3, 2)
            item.value = {"observations": obs, "calibrated_wait": calibrated}
            if len(obs) >= 3 and item.status == "candidate":
                item.status = "active"
            self.store.save()

    def get_wait_time(self, app: str, operation: str, default_wait: float = 1.0) -> float:
        """Returns the calibrated wait time for an app operation, or default."""
        key = f"latency_{operation}"
        item = self.store.find_active("timing", app, key)
        if item and isinstance(item.value, dict):
            return item.value.get("calibrated_wait", default_wait)
        return default_wait

