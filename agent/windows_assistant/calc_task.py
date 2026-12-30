"""
agent/windows_assistant/calc_task.py — Closed-loop Windows 11 Calculator UIA task (Stage 9).

Evaluates math safely via AST first (math_eval.py), drives Windows 11 Calculator
strictly via UI Automation IDs (never pixel coordinates), reads CalculatorResults,
and verifies abs(ui_value - ast_value) < 1e-6.
"""

from dataclasses import dataclass
import math
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from agent.platform import windows_uia as win_mod
from agent.safety import guards
from agent.windows_assistant.math_eval import evaluate_math_expression

VERIFIED_MATCH = "VERIFIED_MATCH"
MISMATCH = "MISMATCH"
FAILED = "FAILED"
TOOL_MISSING = "TOOL_MISSING"

CALC_AUTOMATION_IDS: Dict[str, str] = {
    "clear": "clearButton",
    "0": "num0Button",
    "1": "num1Button",
    "2": "num2Button",
    "3": "num3Button",
    "4": "num4Button",
    "5": "num5Button",
    "6": "num6Button",
    "7": "num7Button",
    "8": "num8Button",
    "9": "num9Button",
    ".": "decimalSeparatorButton",
    "+": "plusButton",
    "-": "minusButton",
    "*": "multiplyButton",
    "/": "divideButton",
    "=": "equalButton",
    "negate": "negateButton",
    "result": "CalculatorResults",
}

_DISPLAY_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")


@dataclass(frozen=True)
class CalcTaskResult:
    ok: bool
    status: str  # VERIFIED_MATCH, MISMATCH, FAILED, TOOL_MISSING
    expression: str
    expected_value: Optional[float]
    ui_value: Optional[float]
    message: str


def parse_calculator_results(raw_text: str) -> Optional[float]:
    """Strips 'Display is ', commas, and Unicode minus to parse a finite float."""
    cleaned = (raw_text or "").replace("Display is", "").replace(",", "").replace("\u2212", "-").strip()
    m = _DISPLAY_NUM_RE.search(cleaned)
    if not m:
        return None
    try:
        val = float(m.group(0))
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def expr_to_calc_buttons(expr: str) -> List[str]:
    """Maps a flat arithmetic expression (+ - * / digits .) into Win11 Calculator Automation IDs."""
    compact = "".join((expr or "").split())
    if not compact:
        raise ValueError("Empty expression.")
    if "(" in compact or ")" in compact:
        raise ValueError("Parentheses require Scientific Calculator mode; Standard button mapping only handles flat expressions.")

    buttons: List[str] = [CALC_AUTOMATION_IDS["clear"]]
    i = 0
    expect_operand = True
    while i < len(compact):
        ch = compact[i]
        if ch == "-" and expect_operand:
            # Read negative operand digits, then press negateButton.
            i += 1
            num_start = i
            while i < len(compact) and (compact[i].isdigit() or compact[i] == "."):
                buttons.append(CALC_AUTOMATION_IDS[compact[i]])
                i += 1
            if i == num_start:
                raise ValueError(f"Expected digits after unary '-' in '{compact}'.")
            buttons.append(CALC_AUTOMATION_IDS["negate"])
            expect_operand = False
            continue
        if ch.isdigit() or ch == ".":
            buttons.append(CALC_AUTOMATION_IDS[ch])
            expect_operand = False
            i += 1
            continue
        if ch in {"+", "-", "*", "/"} and not expect_operand:
            buttons.append(CALC_AUTOMATION_IDS[ch])
            expect_operand = True
            i += 1
            continue
        raise ValueError(f"Unsupported token '{ch}' in '{compact}'.")

    buttons.append(CALC_AUTOMATION_IDS["="])
    return buttons


def _drive_win11_calc_uia(
    button_ids: List[str],
    *,
    max_steps: int = 60,
    max_seconds: float = 15.0,
) -> Tuple[Optional[str], Optional[str]]:
    if not win_mod.HAS_PYWINAUTO or win_mod.WinDesktop is None:
        return None, "TOOL_MISSING: pywinauto is not installed."

    step_cap = guards.StepCap(max_steps=max_steps)
    time_cap = guards.TimeCap(max_seconds=max_seconds)
    try:
        desk = win_mod.WinDesktop(backend="uia")
        calc_win = next(
            (w for w in desk.windows() if "calculator" in str(w.window_text() or "").lower()),
            None,
        )
        if calc_win is None:
            return None, "No open Calculator window found."
        calc_win.set_focus()
        for idx, auto_id in enumerate(button_ids):
            s_halted, s_msg = step_cap.check(idx)
            if s_halted:
                return None, s_msg
            t_halted, t_msg = time_cap.check()
            if t_halted:
                return None, t_msg
            btn = calc_win.child_window(auto_id=auto_id, control_type="Button")
            btn.invoke()
        res_el = calc_win.child_window(auto_id=CALC_AUTOMATION_IDS["result"])
        return str(res_el.window_text() or ""), None
    except Exception as e:
        return None, f"Calculator UIA error: {e}"


def run_calculator_expression(
    expr_text: str,
    *,
    ensure_calc_open_fn: Optional[Callable[[], Tuple[bool, str]]] = None,
    uia_drive_fn: Optional[Callable[[List[str]], Tuple[Optional[str], Optional[str]]]] = None,
    max_steps: int = 60,
    max_seconds: float = 15.0,
) -> CalcTaskResult:
    """Evaluates arithmetic safely via AST, drives Win11 Calculator via UIA IDs, and verifies display."""
    math_res = evaluate_math_expression(expr_text)
    if not math_res.ok or math_res.value is None:
        return CalcTaskResult(
            ok=False,
            status=FAILED,
            expression=math_res.expression,
            expected_value=None,
            ui_value=None,
            message=f"[FAILED] Invalid math expression: {math_res.error}",
        )

    try:
        button_ids = expr_to_calc_buttons(math_res.expression)
    except ValueError as e:
        return CalcTaskResult(
            ok=False,
            status=FAILED,
            expression=math_res.expression,
            expected_value=math_res.value,
            ui_value=None,
            message=f"[FAILED] {e}",
        )

    if ensure_calc_open_fn is not None:
        opened, err = ensure_calc_open_fn()
        if not opened:
            return CalcTaskResult(
                ok=False,
                status=FAILED,
                expression=math_res.expression,
                expected_value=math_res.value,
                ui_value=None,
                message=f"[FAILED] Could not open Calculator: {err}",
            )

    if uia_drive_fn is None and (not win_mod.HAS_PYWINAUTO or win_mod.WinDesktop is None):
        return CalcTaskResult(
            ok=False,
            status=TOOL_MISSING,
            expression=math_res.expression,
            expected_value=math_res.value,
            ui_value=None,
            message=f"[TOOL_MISSING] pywinauto unavailable to drive Calculator UI (safe AST result: {math_res.display_value}).",
        )

    driver = uia_drive_fn or (lambda ids: _drive_win11_calc_uia(ids, max_steps=max_steps, max_seconds=max_seconds))
    raw_display, ui_err = driver(button_ids)
    if ui_err:
        status = TOOL_MISSING if ui_err.startswith("TOOL_MISSING") else FAILED
        return CalcTaskResult(
            ok=False,
            status=status,
            expression=math_res.expression,
            expected_value=math_res.value,
            ui_value=None,
            message=f"[{status}] {ui_err}",
        )

    ui_val = parse_calculator_results(raw_display or "")
    if ui_val is None:
        return CalcTaskResult(
            ok=False,
            status=FAILED,
            expression=math_res.expression,
            expected_value=math_res.value,
            ui_value=None,
            message=f"[FAILED] Could not parse CalculatorResults: {raw_display!r}",
        )

    if abs(ui_val - math_res.value) < 1e-6:
        return CalcTaskResult(
            ok=True,
            status=VERIFIED_MATCH,
            expression=math_res.expression,
            expected_value=math_res.value,
            ui_value=ui_val,
            message=f"The answer is {math_res.display_value}.",
        )

    return CalcTaskResult(
        ok=False,
        status=MISMATCH,
        expression=math_res.expression,
        expected_value=math_res.value,
        ui_value=ui_val,
        message=f"[MISMATCH] Calculator showed {ui_val}, expected {math_res.value}.",
    )
