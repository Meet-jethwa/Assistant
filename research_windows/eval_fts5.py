"""
research_windows/eval_fts5.py — Experiment D: SQLite FTS5 BM25 ranking & edge-case checks.
"""

import csv
import math
from pathlib import Path
import sys
import tempfile
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import DocSearchIndex, validate_workspace_dir
from agent.windows_assistant.doc_search import _supports_weighted_bm25


def run_fts5_experiment(out_csv: Path) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        tmp = Path(td)
        ws = tmp / "ws"
        ws.mkdir()
        (ws / "python.md").write_text("short overview note common.\n", encoding="utf-8")
        (ws / "stuffing.md").write_text(("python " * 12) + "common.\n", encoding="utf-8")
        (ws / "common_only.md").write_text("common note without keyword.\n", encoding="utf-8")

        idx = DocSearchIndex(workspace_dir=ws, db_path=tmp / "fts.db")
        s1 = idx.index_docs()
        with idx._connect() as conn:
            weighted_ok = _supports_weighted_bm25(conn)
        rows.append({"check": "bm25_2col_not_unindexed", "passed": int(weighted_ok), "detail": f"weighted_supported={weighted_ok}"})

        hits = idx.search("python")
        title_wins = len(hits) == 2 and hits[0].rel_path == "python.md" and hits[0].score <= hits[1].score
        rows.append({"check": "title_weight_beats_body_stuffing", "passed": int(title_wins), "detail": f"order={[h.rel_path for h in hits]} scores={[round(h.score, 4) for h in hits]}"})

        # Ubiquitous term appears in 100% of docs (3/3): FTS5 clamps IDF >= 1e-6 (scores finite & <= 0).
        common_hits = idx.search("common")
        idf_ok = len(common_hits) == 3 and all(math.isfinite(h.score) and h.score <= 0.0 for h in common_hits)
        rows.append({"check": "ubiquitous_term_idf_floor", "passed": int(idf_ok), "detail": f"scores={[round(h.score, 6) for h in common_hits]}"})

        # Incremental add/update/delete consistency.
        (ws / "python.md").write_text("updated python tutorial common.\n", encoding="utf-8")
        (ws / "common_only.md").unlink()
        (ws / "fresh.txt").write_text("brand new note.\n", encoding="utf-8")
        s2 = idx.index_docs()
        inc_ok = (s1.total == 3 and s2.indexed == 1 and s2.updated == 1 and s2.removed == 1 and s2.total == 3)
        rows.append({"check": "incremental_add_update_delete", "passed": int(inc_ok), "detail": f"s2={s2}"})

        # Path traversal, ADS, and reserved name refusal.
        refused = 0
        for bad in (str(ws / ".." / "x"), str(tmp / "ws:ads"), str(tmp / "NUL")):
            try:
                validate_workspace_dir(bad)
            except ValueError:
                refused += 1
        rows.append({"check": "workspace_escape_ads_reserved_refused", "passed": int(refused == 3), "detail": f"refused={refused}/3"})

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    dest = REPO_ROOT / "results_windows" / "fts5_metrics.csv"
    for r in run_fts5_experiment(dest):
        print(r)
