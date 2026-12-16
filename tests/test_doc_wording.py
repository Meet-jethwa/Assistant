"""
tests/test_doc_wording.py — Verifies Task 4 honest claims, narrow framing, and headline ordering.
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_no_preregistered_overclaim_and_uses_self_committed_wording():
    for rel in ("README.md", "docs/ONE_PAGE.md", "docs/EXPLAIN.md", "docs/FAQ.md", "docs/PROVENANCE.md"):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert not re.search(r"pre-?registered", txt, re.IGNORECASE), f"{rel} still uses 'pre-registered'"
        assert "were hypotheses committed" not in txt.lower(), f"{rel} still has doubled 'were hypotheses committed'"
        if rel != "docs/PROVENANCE.md":
            assert "self-committed, not independently timestamped" in txt, (
                f"{rel} missing self-committed disclaimer"
            )


def test_readme_and_summary_narrow_claim_ai_section_and_headline_order():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    summary = (REPO_ROOT / "results" / "summary.md").read_text(encoding="utf-8")

    author_note = (
        "The hostile perturbation, tasks and checks were written by the author and tuned during development. "
        "B/C execute pre-authored per-task skills; they are not open-ended planners."
    )
    narrow_claim = (
        "On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, "
        "launch delays, popups and changed filenames on 7 authored tasks where a fixed-pixel replay does not."
    )
    assert author_note in readme
    assert author_note in summary
    assert narrow_claim in readme
    assert narrow_claim in summary
    assert "A-rel+ launched the app in 21/45 runs" in readme
    assert "release-v0.4.1" in readme
    assert "## How this was built (AI-assisted)" in readme
    assert "**What I designed:**" in readme
    assert "**What I verified" in readme or "What was verified live" in readme
    assert "[I will write:" not in readme
    assert "mock OS/display calls" in readme
    assert "container benchmark runs" in readme

    # Headline order in summary.md: GUI-only hostile -> fair-baseline ablation -> severe exploratory
    pos_hostile = summary.find("GUI-Only Hostile")
    pos_ablation = summary.find("Fair-Baseline Ablation")
    pos_severe = summary.find("Severe Condition")
    assert 0 <= pos_hostile < pos_ablation < pos_severe
    assert "exploratory, not significant" in summary.lower()

    # Deliberate floor explanation appears BEFORE "0/105 vs Agent B 105/105" comparison
    pos_floor = summary.lower().find("deliberate floor")
    pos_cmp = summary.find("0/105")
    assert 0 <= pos_floor < pos_cmp
