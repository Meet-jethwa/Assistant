"""
tests/test_provenance.py — Regression tests ensuring report headers & verifier check real run commits.
"""

import csv
import json
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.verify_no_fabrication import RESULTS_DIR, README_PATH, verify_integrity


def test_verifier_fails_when_report_run_commit_differs_from_manifest(tmp_path):
    """If summary.md / README.md claims a different run commit than manifest.json, verify_integrity must FAIL."""
    tmp_results = tmp_path / "results"
    shutil.copytree(RESULTS_DIR, tmp_results)

    fake_summary = tmp_results / "summary.md"
    txt = fake_summary.read_text(encoding="utf-8")
    # Replace the run commit with a bogus report-time commit while leaving manifests untouched (1698880)
    assert "1698880" in txt
    tampered_summary = txt.replace("1698880", "89c67d5")
    fake_summary.write_text(tampered_summary, encoding="utf-8")

    tampered_readme = tmp_path / "README.md"
    tampered_readme.write_text(
        README_PATH.read_text(encoding="utf-8").replace("1698880", "89c67d5"),
        encoding="utf-8",
    )

    assert verify_integrity(tampered_readme, results_dir=tmp_results) is False


def test_make_report_lists_multiple_run_commits_with_warning(tmp_path):
    """When run manifests contain differing commits, make_report lists all commits and adds a warning."""
    from evals import make_report

    tmp_results = tmp_path / "results"
    shutil.copytree(RESULTS_DIR, tmp_results)

    manifests = sorted(tmp_results.glob("run_2026*/manifest.json"))
    assert len(manifests) >= 2
    d = json.loads(manifests[0].read_text(encoding="utf-8"))
    d["commit"] = "deadbee"
    manifests[0].write_text(json.dumps(d, indent=2), encoding="utf-8")

    # Also update commit_hash in that run's CSV so manifest and CSV agree on deadbee
    csv_p = manifests[0].parent / d["csv_file"]
    rows = list(csv.DictReader(csv_p.read_text(encoding="utf-8").splitlines()))
    fields = list(rows[0].keys())
    for r in rows:
        r["commit_hash"] = "deadbee"
    with open(csv_p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    with patch.object(make_report, "RESULTS_DIR", tmp_results):
        summary = make_report.generate_summary_markdown()

    assert "Runs executed at: `1698880, deadbee`" in summary
    assert "Report generated at:" in summary
    assert "WARNING" in summary.upper()
