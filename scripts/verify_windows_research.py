"""
scripts/verify_windows_research.py — Verifies docs/PHASE9_RESEARCH_REPORT.md matches results_windows/*.csv verbatim.
"""

import csv
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent


def _expected_table(csv_path: Path) -> str:
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"Empty CSV: {csv_path}")
    cols = list(rows[0].keys())
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join([header, sep, *body])


def main() -> int:
    res_dir = REPO_ROOT / "results_windows"
    report_path = REPO_ROOT / "docs" / "PHASE9_RESEARCH_REPORT.md"
    if not report_path.exists():
        print(f"[FAIL] Missing report: {report_path}")
        return 1
    report_text = report_path.read_text(encoding="utf-8")

    csv_names = (
        "calibration_metrics.csv",
        "bandit_metrics.csv",
        "injection_metrics.csv",
        "fts5_metrics.csv",
    )
    missing = []
    for name in csv_names:
        csv_path = res_dir / name
        if not csv_path.exists():
            missing.append(f"missing CSV: {name}")
            continue
        tbl = _expected_table(csv_path)
        if tbl not in report_text:
            missing.append(f"table mismatch for {name}")

    if missing:
        for m in missing:
            print(f"[FAIL] {m}")
        return 1

    print("[PASS] All 4 results_windows CSV tables match docs/PHASE9_RESEARCH_REPORT.md verbatim.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
