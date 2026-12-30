"""
tests/test_stage9_planner_math_calc.py — Exhaustive edge-case tests for Stage 9
(calibrated word+char JSON intent model, quote-aware planner, safe AST math, Win11 Calculator UIA).
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.windows_assistant import calc_task, intent_model, math_eval, planner
from agent.windows_assistant.launcher import check_dangerous_input, handle_command, match_command


def _seed_dataset(path: Path) -> None:
    rows = [
        ("pull up notepad app", "open_notepad"),
        ("i want to jot down a note", "open_notepad"),
        ("launch the note writing program", "open_notepad"),
        ("let me write text in notepad", "open_notepad"),
        ("bring up windows calculator", "open_calculator"),
        ("need to do some math calculation", "open_calculator"),
        ("show calculator on screen", "open_calculator"),
        ("open the numbers calculator utility", "open_calculator"),
        ("browse my windows folders", "open_explorer"),
        ("show me my files window", "open_explorer"),
        ("open directory viewer", "open_explorer"),
        ("launch windows folder browser", "open_explorer"),
        ("give me a command shell window", "open_cmd"),
        ("bring up dos prompt window", "open_cmd"),
        ("open terminal prompt on windows", "open_cmd"),
        ("need windows command console", "open_cmd"),
        ("check the weather tomorrow", "unknown"),
        ("play music on spotify", "unknown"),
        ("send an email to bob", "unknown"),
        ("order pizza online", "unknown"),
    ]
    for phrase, label in rows:
        intent_model.append_dataset_row(phrase, label, dataset_path=path)


def test_json_v2_feature_union_parity_typos_and_margin_gate(tmp_path):
    ds = tmp_path / "ds.jsonl"
    mdl = tmp_path / "model.json"
    _seed_dataset(ds)
    metrics = intent_model.train_intent_classifier(dataset_path=ds, model_path=mdl, min_confidence=0.30, min_margin=0.05)

    assert metrics.temperature > 0.0
    assert 0.0 <= metrics.ece_before <= 1.0
    assert 0.0 <= metrics.ece_after <= 1.0
    assert metrics.brier_before >= 0.0 and metrics.brier_after >= 0.0

    data = json.loads(mdl.read_text(encoding="utf-8"))
    assert data["format"] == "win-intent-json-v2"
    assert [v["analyzer"] for v in data["vectorizers"]] == ["word", "char_wb"]

    clf = intent_model.OfflineIntentClassifier.load(mdl)
    # Exact parity against sklearn pipeline probabilities (temperature=1.0).
    texts, labels = intent_model.load_labeled_examples(ds)
    pipe = intent_model._build_pipeline()
    pipe.fit(texts, labels)
    data_t1 = dict(data, temperature=1.0)
    for probe in ("bring up windows calculator", "open calcultor", "launc notpad", "check weather"):
        sk_probs = pipe.predict_proba([probe])[0].tolist()
        _, js_probs = intent_model._predict_probs_from_json(data_t1, probe)
        assert max(abs(a - b) for a, b in zip(sk_probs, js_probs)) < 1e-4

    # Minor STT typos still resolve cleanly via char_wb n-grams.
    p_calc = clf.predict("open calcultor", min_confidence=0.25, min_margin=0.01)
    assert p_calc.raw_intent == "open_calculator"
    p_note = clf.predict("launc notpad", min_confidence=0.25, min_margin=0.01)
    assert p_note.raw_intent == "open_notepad"

    # Margin abstention gate catches ambiguous ties even when confidence exceeds tau.
    p_tie = clf.predict("open calcultor", min_confidence=0.10, min_margin=0.99)
    assert p_tie.intent == "unknown" and "ambiguous margin" in (p_tie.rejected_reason or "")

    # Temperature scaling preserves top-1 ordering strictly.
    logits = [[2.0, 1.0, 0.5], [0.2, 1.8, -0.3]]
    for row in logits:
        raw_p = intent_model._softmax_logits(row, temperature=1.0)
        cal_p = intent_model._softmax_logits(row, temperature=2.5)
        assert raw_p.index(max(raw_p)) == cal_p.index(max(cal_p))


def test_math_eval_spoken_and_adversarial_edge_cases():
    assert math_eval.evaluate_math_expression("one plus two").display_value == "3"
    assert math_eval.evaluate_math_expression("twenty five minus three").display_value == "22"
    assert math_eval.evaluate_math_expression("negative five times three").display_value == "-15"
    assert abs(math_eval.evaluate_math_expression("0.1 + 0.2").value - 0.3) < 1e-9
    assert math_eval.evaluate_math_expression("((2+3)*4)/2").display_value == "10"

    # Adversarial / invalid inputs must fail closed cleanly.
    for bad in (
        "",
        "   ",
        "1 / 0",
        "9**9**9",
        "__import__('os').system('calc')",
        "(" * 50 + "1" + ")" * 50,
        "True + 1",
        "two plus to",
        "1" * 150,
    ):
        res = math_eval.evaluate_math_expression(bad)
        assert res.ok is False, f"Expected failure for {bad!r}, got {res}"


def test_planner_quotes_unicode_dos_and_mixed_unsafe_blocking():
    launch_fn = lambda c: (match_command(c).intent if match_command(c) else None)

    # Quotes preserved; unquoted 'draft note' stays one step.
    p1 = planner.build_task_plan('open notepad and draft note "buy milk and eggs"', danger_check_fn=check_dangerous_input, match_launch_fn=launch_fn)
    assert p1.ok is True and len(p1.steps) == 2
    assert p1.steps[0].kind == "launch" and p1.steps[0].target == "open_notepad"
    assert p1.steps[1].kind == "ui_action" and "buy milk and eggs" in p1.steps[1].target

    p_note = planner.build_task_plan("draft note buy milk and eggs", danger_check_fn=check_dangerous_input, match_launch_fn=launch_fn)
    assert p_note.ok is True and len(p_note.steps) == 1

    # Zero-width smuggling stripped cleanly before safety/routing.
    p_zw = planner.build_task_plan("open\u200b calculator and do 1+2", danger_check_fn=check_dangerous_input, match_launch_fn=launch_fn)
    assert p_zw.ok is True and [s.kind for s in p_zw.steps] == ["launch", "calc_eval"]

    # Mixed safe + unsafe blocks ENTIRE plan (0 steps emitted).
    p_bad = planner.build_task_plan("open notepad and del C:\\secret.txt", danger_check_fn=check_dangerous_input, match_launch_fn=launch_fn)
    assert p_bad.ok is False and p_bad.blocked is True and p_bad.steps == ()

    # Oversized 1000-char DoS input refused.
    p_dos = planner.build_task_plan("a" * 1000, danger_check_fn=check_dangerous_input, match_launch_fn=launch_fn)
    assert p_dos.ok is False and p_dos.blocked is True


def test_calculator_uia_buttons_verification_mismatch_and_tool_missing(tmp_path):
    assert calc_task.parse_calculator_results("Display is 1,234.5") == 1234.5
    assert calc_task.parse_calculator_results("Display is \u221215") == -15.0

    # Stale display cleared via clearButton first.
    btns = calc_task.expr_to_calc_buttons("-5 * 3")
    assert btns[0] == "clearButton" and "negateButton" in btns and btns[-1] == "equalButton"

    # Match succeeds and speaks crisp answer.
    ok_res = calc_task.run_calculator_expression(
        "one plus two",
        ensure_calc_open_fn=lambda: (True, "ok"),
        uia_drive_fn=lambda _ids: ("Display is 3", None),
    )
    assert ok_res.ok is True and ok_res.status == calc_task.VERIFIED_MATCH
    assert ok_res.message == "The answer is 3."

    # Mismatch caught honestly (e.g., Standard Calc left-to-right 1+2*3=9 vs AST 7).
    mis_res = calc_task.run_calculator_expression(
        "1 + 2 * 3",
        ensure_calc_open_fn=lambda: (True, "ok"),
        uia_drive_fn=lambda _ids: ("Display is 9", None),
    )
    assert mis_res.ok is False and mis_res.status == calc_task.MISMATCH

    # UIA timeout / focus loss fails cleanly.
    fail_res = calc_task.run_calculator_expression(
        "1 + 2",
        ensure_calc_open_fn=lambda: (True, "ok"),
        uia_drive_fn=lambda _ids: (None, "Calculator UIA timeout"),
    )
    assert fail_res.ok is False and fail_res.status == calc_task.FAILED

    # Missing pywinauto returns honest TOOL_MISSING status.
    with patch("agent.windows_assistant.calc_task.win_mod.HAS_PYWINAUTO", False):
        miss = calc_task.run_calculator_expression("1 + 2")
    assert miss.ok is False and miss.status == calc_task.TOOL_MISSING

    # Compound CLI dry-run routes through planner.
    dry = handle_command("open calculator and do 1+2", dry_run=True, log_path=tmp_path / "u.jsonl", model_path=None)
    assert dry.ok is True and dry.route_source == "planner" and dry.status == "dry_run"
