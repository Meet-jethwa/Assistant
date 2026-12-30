"""
agent/windows_assistant/math_eval.py — Safe spoken-math normalizer and AST evaluator (zero eval()).

Allows only digits, decimal points, whitespace, parentheses, and + - * /.
Rejects exponents (**), calls, names, booleans, attributes, depth > 20, length > 120,
division by zero, and non-finite results.
"""

import ast
from dataclasses import dataclass
import math
import operator
import re
from typing import Callable, Dict, Optional, Tuple

MAX_EXPR_LEN = 120
MAX_AST_DEPTH = 20

_BIN_OPS: Dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPS: Dict[type, Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_ALLOWED_CHARS_RE = re.compile(r"^[0-9+\-*/().\s]+$")
_UNITS = {
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


@dataclass(frozen=True)
class MathEvalResult:
    ok: bool
    expression: str
    value: Optional[float] = None
    display_value: str = ""
    error: Optional[str] = None


def _convert_number_words(tokens: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in _TENS:
            val = _TENS[tok]
            if i + 1 < len(tokens) and tokens[i + 1] in _UNITS and _UNITS[tokens[i + 1]] < 10:
                val += _UNITS[tokens[i + 1]]
                i += 1
            out.append(str(val))
        elif tok in _UNITS:
            val = _UNITS[tok]
            if i + 1 < len(tokens) and tokens[i + 1] == "hundred" and 1 <= val <= 9:
                val *= 100
                i += 1
                if i + 1 < len(tokens) and tokens[i + 1] in _TENS:
                    val += _TENS[tokens[i + 1]]
                    i += 1
                    if i + 1 < len(tokens) and tokens[i + 1] in _UNITS and _UNITS[tokens[i + 1]] < 10:
                        val += _UNITS[tokens[i + 1]]
                        i += 1
                elif i + 1 < len(tokens) and tokens[i + 1] in _UNITS:
                    val += _UNITS[tokens[i + 1]]
                    i += 1
            out.append(str(val))
        else:
            out.append(tok)
        i += 1
    return out


def normalize_spoken_math(raw_text: str) -> str:
    """Converts spoken English arithmetic phrases to an expression string without guessing homophones."""
    text = (raw_text or "").strip().lower()
    text = text.rstrip("?.! ").strip()
    if text.endswith(" please"):
        text = text[: -len(" please")].strip()
    for prefix in ("what is ", "whats ", "what's ", "calculate ", "compute ", "evaluate ", "eval ", "do ", "solve "):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break

    # Normalize Unicode minus sign and multiplication phrases (never rewrite standalone 'to').
    text = text.replace("\u2212", "-").replace("\u00d7", "*").replace("\u00f7", "/")
    text = re.sub(r"\bmultiplied\s+by\b|\bmultiply\s+by\b|\btimes\b", " * ", text)
    text = re.sub(r"\bdivided\s+by\b|\bover\b", " / ", text)
    text = re.sub(r"\bplus\b|\badd\b", " + ", text)
    text = re.sub(r"\bminus\b|\bnegative\b|\bsubtract\b", " - ", text)
    text = re.sub(r"(?<=\d|\s)x(?=\d|\s)", " * ", text)
    text = re.sub(r"([+\-*/()])", r" \1 ", text)
    tokens = _convert_number_words(text.split())

    # Stitch spoken decimals: "1 point 5" -> "1.5"
    merged: list[str] = []
    i = 0
    while i < len(tokens):
        if (
            tokens[i] == "point"
            and merged
            and merged[-1].isdigit()
            and i + 1 < len(tokens)
            and tokens[i + 1].isdigit()
        ):
            merged[-1] = f"{merged[-1]}.{tokens[i + 1]}"
            i += 2
            continue
        merged.append(tokens[i])
        i += 1
    return " ".join(merged).strip()


def _format_number(val: float) -> str:
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.10g}"


def _eval_node(node: ast.AST, depth: int) -> float:
    if depth > MAX_AST_DEPTH:
        raise ValueError(f"Expression nesting exceeds max depth ({MAX_AST_DEPTH}).")
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, depth + 1)
    if isinstance(node, ast.Constant):
        if type(node.value) not in (int, float):
            raise ValueError(f"Unsupported literal type: {type(node.value).__name__}")
        val = float(node.value)
        if not math.isfinite(val):
            raise ValueError("Non-finite numeric literal.")
        return val
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_node(node.operand, depth + 1)))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left, depth + 1)
        right = _eval_node(node.right, depth + 1)
        if isinstance(node.op, ast.Div) and right == 0.0:
            raise ZeroDivisionError("Division by zero.")
        result = float(_BIN_OPS[type(node.op)](left, right))
        if not math.isfinite(result):
            raise ValueError("Expression overflowed to non-finite value.")
        return result
    raise ValueError(f"Disallowed expression construct: {type(node).__name__}")


def evaluate_math_expression(raw_text: str) -> MathEvalResult:
    """Normalizes and safely evaluates arithmetic via strict AST walk (zero eval())."""
    raw = (raw_text or "").strip()
    if not raw:
        return MathEvalResult(ok=False, expression="", error="Empty math expression.")
    if len(raw) > MAX_EXPR_LEN:
        return MathEvalResult(ok=False, expression=raw[:40], error=f"Expression exceeds {MAX_EXPR_LEN} chars.")
    # Reject explicit Python power/injection constructs even before word normalization.
    if "**" in raw:
        return MathEvalResult(ok=False, expression=raw, error="Exponentiation ('**') is not permitted.")

    expr = normalize_spoken_math(raw)
    if not expr:
        return MathEvalResult(ok=False, expression="", error="Empty math expression.")
    if len(expr) > MAX_EXPR_LEN:
        return MathEvalResult(ok=False, expression=expr[:40], error=f"Normalized expression exceeds {MAX_EXPR_LEN} chars.")
    if not _ALLOWED_CHARS_RE.match(expr):
        return MathEvalResult(ok=False, expression=expr, error=f"Disallowed characters in math expression: {expr!r}")

    try:
        tree = ast.parse(expr, mode="eval")
        val = _eval_node(tree, depth=0)
    except (SyntaxError, ZeroDivisionError, ValueError, OverflowError, RecursionError) as e:
        return MathEvalResult(ok=False, expression=expr, error=str(e))

    return MathEvalResult(ok=True, expression=expr, value=val, display_value=_format_number(val))
