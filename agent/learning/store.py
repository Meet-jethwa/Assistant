"""
store.py — Persistent knowledge store for verified learned mechanisms.

Why this file exists:
Stores all learned items (locator strategies, calibrated timings, bandit arms)
in a structured JSON format with explicit lifecycle provenance:
- status: "candidate" -> "active" -> "retired"
- evidence_runs: list of run_ids and outcomes
- created_at: ISO timestamp
- provenance: task_id, app, and environmental conditions
"""

import json
import os
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class KnowledgeItem:
    id: str
    type: str                   # "locator", "timing", "bandit_arm", "demonstrated_skill"
    app: str
    key: str                    # e.g., "mousepad_save_button", "window_ready:mousepad"
    value: Any                  # learned payload (e.g., preferred strategy, calibrated wait duration)
    status: str = "candidate"   # "candidate", "active", "retired"
    evidence_runs: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance: Dict[str, Any] = field(default_factory=dict)


class KnowledgeStore:
    """Manages persistent JSON storage of learned capabilities."""

    def __init__(self, store_path: Optional[str] = None):
        if store_path is None:
            store_path = os.environ.get(
                "KNOWLEDGE_STORE_PATH",
                str(Path(__file__).resolve().parent / "learned_knowledge.json"),
            )
        self.store_path = Path(store_path)
        self.items: Dict[str, KnowledgeItem] = {}
        self.load()

    def load(self) -> None:
        if not self.store_path.exists():
            self.items = {}
            return
        try:
            with open(self.store_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for item_id, item_dict in data.items():
                self.items[item_id] = KnowledgeItem(**item_dict)
        except Exception:
            self.items = {}

    def save(self) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        serializable = {k: asdict(v) for k, v in self.items.items()}
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2)

    def get(self, item_id: str) -> Optional[KnowledgeItem]:
        return self.items.get(item_id)

    def find_active(self, item_type: str, app: str, key: str) -> Optional[KnowledgeItem]:
        for it in self.items.values():
            if it.type == item_type and it.app == app and it.key == key and it.status == "active":
                return it
        return None

    def upsert_candidate(self, item_type: str, app: str, key: str, value: Any, provenance: Optional[Dict] = None) -> KnowledgeItem:
        # Check existing
        for it in self.items.values():
            if it.type == item_type and it.app == app and it.key == key:
                it.value = value
                if provenance:
                    it.provenance.update(provenance)
                self.save()
                return it

        item_id = f"{item_type}_{app}_{key}_{int(time.time())}"
        new_item = KnowledgeItem(
            id=item_id,
            type=item_type,
            app=app,
            key=key,
            value=value,
            status="candidate",
            provenance=provenance or {},
        )
        self.items[item_id] = new_item
        self.save()
        return new_item

    def list_items(self, status: Optional[str] = None) -> List[KnowledgeItem]:
        if status is None:
            return list(self.items.values())
        return [it for it in self.items.values() if it.status == status]

