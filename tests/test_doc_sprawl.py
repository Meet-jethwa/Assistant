"""
tests/test_doc_sprawl.py — Task 7 checks for single-entry-point README, docs/README.md index, and claim-to-evidence table.
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_docs_index_lists_supporting_docs():
    index_path = REPO_ROOT / "docs" / "README.md"
    assert index_path.exists(), "docs/README.md index is missing"
    txt = index_path.read_text(encoding="utf-8")
    for doc_name in (
        "ONE_PAGE.md",
        "EXPLAIN.md",
        "FAQ.md",
        "DEMO.md",
        "QUICKSTART.md",
        "KNOWN_ISSUES.md",
        "HYPOTHESES.md",
        "PROVENANCE.md",
        "REPRODUCE.md",
        "THIRD_PARTY.md",
        "AUTHOR_NOTES_GUIDE.md",
    ):
        assert doc_name in txt, f"{doc_name} missing from docs/README.md"


def test_readme_entry_point_top_links_demo_and_claim_table():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    top_block = readme.split("\n---", 1)[0]
    # Exclude badge images `[![]()]()` cleanly; count prose links to docs/files in top hero block
    top_no_badges = re.sub(r"\[!\[[^\]]*\]\([^\)]*\)\]\([^\)]*\)", "", top_block)
    top_links = re.findall(r"\[[^\]]+\]\([^\)]+\)", top_no_badges)
    assert len(top_links) <= 3, f"Too many links in README top block ({len(top_links)}): {top_links}"

    low = readme.lower()
    assert "claim-to-evidence" in low or "claim to evidence" in low
    assert "where to read more" in low
    assert "## try it live" in low
    assert "docker compose up -d" in low
    assert "scripts/demo.sh" in low
    assert "6080/vnc.html" in low
    # No video/GIF placeholder left behind
    assert "watch 60" not in low
    assert "demo (60" not in low
    assert "screen recording here" not in low


def test_no_broken_relative_markdown_links():
    md_files = [REPO_ROOT / "README.md"] + sorted((REPO_ROOT / "docs").glob("*.md"))
    broken = []
    for mf in md_files:
        txt = mf.read_text(encoding="utf-8")
        for m in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", txt):
            raw_target = m.group(1).strip().split("#", 1)[0]
            if not raw_target or raw_target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (mf.parent / raw_target).resolve()
            if not resolved.exists():
                broken.append(f"{mf.relative_to(REPO_ROOT)} -> {raw_target}")
    assert not broken, f"Broken markdown links found: {broken}"
