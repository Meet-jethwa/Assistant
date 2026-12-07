"""
tests/test_integrity.py — Unit tests verifying the anti-fabrication integrity verifier.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.verify_no_fabrication import verify_integrity, README_PATH


def test_verifier_passes_on_clean_repo():
    """Verify that verify_integrity passes on the genuine repository README."""
    assert verify_integrity(README_PATH) is True


def test_verifier_fails_on_tampered_rate(tmp_path):
    """Verify that tampering with any percentage number fails the check."""
    import re
    real_text = README_PATH.read_text(encoding="utf-8")
    # Dynamically tamper a real headline percentage inside the RESULTS block
    m = re.search(r"\*\*(\d+\.\d+%)\*\*", real_text)
    assert m is not None, "Expected headline percentage in README results block"
    original_rate = m.group(1)
    fake_rate = "99.9%" if original_rate != "99.9%" else "11.1%"
    tampered_text = real_text.replace(f"**{original_rate}**", f"**{fake_rate}**", 1)
    tampered_file = tmp_path / "README_tampered.md"
    tampered_file.write_text(tampered_text, encoding="utf-8")

    assert verify_integrity(tampered_file) is False


def test_verifier_fails_on_missing_markers(tmp_path):
    """Verify that removing generated results boundary markers fails the check."""
    real_text = README_PATH.read_text(encoding="utf-8")
    tampered_text = real_text.replace("<!-- RESULTS:START -->", "")
    tampered_file = tmp_path / "README_no_markers.md"
    tampered_file.write_text(tampered_text, encoding="utf-8")

    assert verify_integrity(tampered_file) is False


def test_verifier_fails_on_false_task_claims(tmp_path):
    """Verify that claiming '20 distinct synthetic tasks' when CSVs have fewer fails."""
    real_text = README_PATH.read_text(encoding="utf-8")
    tampered_text = real_text + "\nEvaluated on 20 distinct synthetic tasks.\n"
    tampered_file = tmp_path / "README_false_tasks.md"
    tampered_file.write_text(tampered_text, encoding="utf-8")

    assert verify_integrity(tampered_file) is False


def test_verifier_fails_on_tampered_csv_row(tmp_path):
    """Verify that flipping one success value in a copied CSV dir fails integrity."""
    import csv
    import shutil
    from evals.stats import find_canonical_result_csvs
    from scripts.verify_no_fabrication import RESULTS_DIR

    tmp_results = tmp_path / "results"
    tmp_results.mkdir(parents=True, exist_ok=True)
    for fname in ("summary.md", "by_round.csv", "control_by_round.csv", "policy_unit_tests.json"):
        src = RESULTS_DIR / fname
        if src.exists():
            shutil.copy2(src, tmp_results / fname)

    canonical = find_canonical_result_csvs(RESULTS_DIR)
    for (ag, pl), src_csv in canonical.items():
        if src_csv.parent != RESULTS_DIR:
            shutil.copytree(src_csv.parent, tmp_results / src_csv.parent.name)
        else:
            shutil.copy2(src_csv, tmp_results / src_csv.name)

    # Flip one GUI row success boolean in canonical raw_a_hostile.csv
    tmp_canonical = find_canonical_result_csvs(tmp_results)
    target_csv = tmp_canonical[("a", "hostile")]
    with open(target_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys())
    flipped = False
    for r in rows:
        if r.get("gui", "").strip().lower() in ("true", "1"):
            r["success"] = "False" if r["success"].strip().lower() == "true" else "True"
            flipped = True
            break
    assert flipped
    with open(target_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    assert verify_integrity(README_PATH, results_dir=tmp_results) is False
