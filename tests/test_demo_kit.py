"""
tests/test_demo_kit.py — Task 8 checks for demo.sh explanation, demo_replay.sh slideshow, and WALKTHROUGH_5MIN.md.
"""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_demo_sh_and_demo_replay_sh_present():
    demo_txt = (REPO_ROOT / "scripts" / "demo.sh").read_text(encoding="utf-8")
    low = demo_txt.lower()
    assert "what you just saw" in low
    assert "completed" in low
    assert "objective check" in low
    assert "demo_replay.sh" in demo_txt

    replay_sh = REPO_ROOT / "scripts" / "demo_replay.sh"
    assert replay_sh.exists(), "scripts/demo_replay.sh is missing"
    assert "replay_trace.py" in replay_sh.read_text(encoding="utf-8")


def test_replay_trace_builds_slideshow_in_numeric_step_order(tmp_path):
    from scripts.replay_trace import replay_trace_directory

    tdir = tmp_path / "run_demo_trace"
    tdir.mkdir()
    for step_idx in (1, 2, 10):
        (tdir / f"step_{step_idx}.png").write_bytes(b"PNGDATA")
        (tdir / f"step_{step_idx}.json").write_text(
            json.dumps(
                {
                    "step": step_idx,
                    "action": "click" if step_idx == 2 else "launch",
                    "thought": f"Step {step_idx} thought",
                    "policy_decision": "ALLOW",
                }
            ),
            encoding="utf-8",
        )

    out_html = tmp_path / "slideshow.html"
    frames = replay_trace_directory(tdir, delay=0.0, output_html=out_html, quiet=True)
    assert [f["step"] for f in frames] == [1, 2, 10]
    assert out_html.exists()
    html = out_html.read_text(encoding="utf-8")
    assert "step_1.png" in html and "step_10.png" in html


def test_walkthrough_5min_sections_and_10_questions():
    wt = REPO_ROOT / "docs" / "WALKTHROUGH_5MIN.md"
    assert wt.exists(), "docs/WALKTHROUGH_5MIN.md missing"
    txt = wt.read_text(encoding="utf-8")
    low = txt.lower()
    for term in (
        "look",
        "guard",
        "think",
        "policy gate",
        "act",
        "record",
        "atspi_exact",
        "atspi_fuzzy",
        "atspi_role_label",
        "ocr",
        "template",
        "floor",
        "perturbation",
        "verify_no_fabrication.py",
        "not proven",
    ):
        assert term in low, f"WALKTHROUGH_5MIN.md missing required topic: {term}"

    for q in range(1, 11):
        assert f"### {q}." in txt, f"WALKTHROUGH_5MIN.md missing question ### {q}."

    idx = (REPO_ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    assert "WALKTHROUGH_5MIN.md" in idx
