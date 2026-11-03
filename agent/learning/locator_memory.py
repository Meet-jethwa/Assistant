"""
locator_memory.py — Remembers successful element locator strategies per app and target key.

Why this file exists:
When resolver successfully finds an element (e.g. via AT-SPI fuzzy matching or OCR),
this module records the winning strategy. On future runs, the agent tries the remembered
winning strategy first, reducing resolution latency and avoiding unnecessary fallback scans.
If a remembered strategy fails, it is demoted.
"""

from typing import Any, Dict, Optional
from agent.learning.store import KnowledgeStore


class LocatorMemory:
    """Manages strategy memory for UI element locators."""

    def __init__(self, store: Optional[KnowledgeStore] = None):
        self.store = store or KnowledgeStore()

    def record_success(self, app: str, target_key: str, winning_strategy: str, confidence: float, run_id: str) -> None:
        """Stores or reinforces the winning strategy for a target."""
        item = self.store.find_active("locator", app, target_key)
        if item is None:
            # Upsert as candidate
            item = self.store.upsert_candidate(
                item_type="locator",
                app=app,
                key=target_key,
                value={"strategy": winning_strategy, "confidence": confidence},
                provenance={"last_winning_run": run_id},
            )

        item.evidence_runs.append({
            "run_id": run_id,
            "strategy": winning_strategy,
            "success": True,
            "confidence": confidence,
        })
        # If candidate has 3 successful runs, promote to active
        if item.status == "candidate" and len([e for e in item.evidence_runs if e.get("success")]) >= 3:
            item.status = "active"
        self.store.save()

    def record_failure(self, app: str, target_key: str, failed_strategy: str, run_id: str) -> None:
        """Records a failure; demotes or retires if failure rate exceeds threshold."""
        item = self.store.find_active("locator", app, target_key)
        if item:
            item.evidence_runs.append({
                "run_id": run_id,
                "strategy": failed_strategy,
                "success": False,
            })
            recent_failures = sum(1 for e in item.evidence_runs[-3:] if not e.get("success"))
            if recent_failures >= 2:
                item.status = "retired"
            self.store.save()

    def get_preferred_strategy(self, app: str, target_key: str) -> Optional[str]:
        """Returns the active preferred strategy name, or None."""
        item = self.store.find_active("locator", app, target_key)
        if item and isinstance(item.value, dict):
            return item.value.get("strategy")
        return None

