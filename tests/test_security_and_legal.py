"""
tests/test_security_and_legal.py — Task 6 checks for LICENSE, THIRD_PARTY.md, secrets, PII, and README security notice.
"""

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_license_and_third_party_docs():
    lic = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lic

    tp = REPO_ROOT / "docs" / "THIRD_PARTY.md"
    assert tp.exists(), "docs/THIRD_PARTY.md missing"
    tp_txt = tp.read_text(encoding="utf-8")

    for ln in (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            pkg = s.split("==")[0].strip()
            assert pkg in tp_txt, f"Package {pkg} missing from docs/THIRD_PARTY.md"


def test_readme_has_security_note_and_gitignore_ignores_env():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    low = readme.lower()
    assert "## security" in low
    assert "docker container" in low
    assert "do not run it against a real host desktop" in low
    assert "regex policy is not a security boundary" in low
    assert "docker limits the damage to the container and the mounted project folder" in low

    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in [line.strip() for line in gi]


def test_no_secrets_env_or_personal_paths_tracked():
    ls_files = subprocess.check_output(
        ["git", "ls-files"], cwd=str(REPO_ROOT)
    ).decode("utf-8", errors="replace").splitlines()

    for rel in ls_files:
        name = Path(rel).name
        assert name != ".env", f"Tracked .env file found: {rel}"
        p = REPO_ROOT / rel
        if not p.exists() or p.suffix.lower() in (".png", ".jpg", ".gif", ".ico", ".pyc"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        assert "C:\\Users\\meetj" not in txt, f"Personal home path leaked in {rel}"
        assert not re.search(r"sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}", txt), (
            f"Potential secret token matched in {rel}"
        )
