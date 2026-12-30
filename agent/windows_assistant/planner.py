"""
agent/windows_assistant/planner.py — Deterministic quote-aware multi-intent splitter & TaskStep DAG.

Masks quoted spans before splitting on 'and then', 'then', 'and', ';'.
Runs raw safety checks on the FULL input AND every extracted clause BEFORE executing step 1.
"""

from dataclasses import dataclass
import re
from typing import Callable, List, Optional, Tuple

from agent.safety import guards

MAX_PLAN_INPUT_LEN = 500
_QUOTE_RE = re.compile(r'("([^"]*)"|\'([^\']*)\')')
_SPLIT_RE = re.compile(r"\s*(?:\band\s+then\b|\bthen\b|\band\b|;)\s*", re.IGNORECASE)
_CALC_TRIGGER_RE = re.compile(r"^(?:do|calculate|compute|evaluate|eval|solve|what\s+is|whats|what's)\s+(.+)$", re.IGNORECASE)
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")


@dataclass(frozen=True)
class TaskStep:
    step_id: int
    kind: str  # launch, calc_eval, ui_action, doc_search, memory, unknown
    target: str
    raw_clause: str
    depends_on: Tuple[int, ...] = ()


@dataclass(frozen=True)
class PlanResult:
    ok: bool
    blocked: bool
    steps: Tuple[TaskStep, ...]
    reason: Optional[str] = None


def split_compound_clauses(raw_text: str) -> List[str]:
    """Splits compound commands while preserving quoted text spans verbatim."""
    cleaned = _ZERO_WIDTH_RE.sub("", (raw_text or "").strip())
    if not cleaned:
        return []

    placeholders: List[str] = []

    def _mask(match: re.Match) -> str:
        idx = len(placeholders)
        placeholders.append(match.group(0))
        return f"__QUOTED_{idx}__"

    masked = _QUOTE_RE.sub(_mask, cleaned)
    parts = [p.strip() for p in _SPLIT_RE.split(masked) if p.strip()]
    restored: List[str] = []
    for part in parts:
        for idx, original in enumerate(placeholders):
            part = part.replace(f"__QUOTED_{idx}__", original)
        restored.append(part)
    return restored


def _classify_clause(clause: str, match_launch_fn: Callable[[str], Optional[str]]) -> Tuple[str, str]:
    lower = clause.strip().lower()
    if lower.startswith("draft note ") or lower.startswith("focus ") or lower in {"list windows", "windows", "probe windows uia"}:
        return "ui_action", clause.strip()
    if lower == "index docs" or lower.startswith("search "):
        return "doc_search", clause.strip()
    if any(lower.startswith(p) for p in ("remember ", "recall ", "forget ")) or lower in {"memory list", "memory clear", "history"}:
        return "memory", clause.strip()

    calc_m = _CALC_TRIGGER_RE.match(clause.strip())
    if calc_m:
        return "calc_eval", calc_m.group(1).strip()

    intent = match_launch_fn(clause)
    if intent is not None:
        return "launch", intent

    return "unknown", clause.strip()


def build_task_plan(
    raw_text: str,
    *,
    danger_check_fn: Callable[[str], Optional[str]],
    match_launch_fn: Callable[[str], Optional[str]],
) -> PlanResult:
    """Builds a fail-closed ordered TaskStep DAG (blocks ALL steps if any clause is unsafe)."""
    cleaned = _ZERO_WIDTH_RE.sub("", (raw_text or "").strip())
    if not cleaned:
        return PlanResult(ok=True, blocked=False, steps=())
    if len(cleaned) > MAX_PLAN_INPUT_LEN:
        return PlanResult(ok=False, blocked=True, steps=(), reason=f"Input exceeds max length ({MAX_PLAN_INPUT_LEN}).")

    # Safety check FIRST on the complete raw input.
    full_block = danger_check_fn(cleaned)
    if full_block:
        return PlanResult(ok=False, blocked=True, steps=(), reason=full_block)

    # Keep single 'draft note ...' commands intact even when they contain unquoted 'and'.
    if cleaned.lower().startswith("draft note ") and ";" not in cleaned:
        clauses = [cleaned]
    else:
        clauses = split_compound_clauses(cleaned)

    # Safety check on EVERY split clause BEFORE accepting any step.
    for clause in clauses:
        clause_block = danger_check_fn(clause)
        if clause_block:
            return PlanResult(ok=False, blocked=True, steps=(), reason=clause_block)

    steps: List[TaskStep] = []
    for idx, clause in enumerate(clauses, start=1):
        kind, target = _classify_clause(clause, match_launch_fn)
        deps = (idx - 1,) if idx > 1 else ()
        steps.append(TaskStep(step_id=idx, kind=kind, target=target, raw_clause=clause, depends_on=deps))
    return PlanResult(ok=True, blocked=False, steps=tuple(steps))


def execute_task_plan(
    plan: PlanResult,
    step_executor: Callable[[TaskStep], bool],
    *,
    max_steps: int = 8,
    max_seconds: float = 30.0,
) -> Tuple[bool, str]:
    """Executes TaskStep DAG sequentially bounded by StepCap and TimeCap."""
    if not plan.ok:
        return False, plan.reason or "Plan blocked."
    step_cap = guards.StepCap(max_steps=max_steps)
    time_cap = guards.TimeCap(max_seconds=max_seconds)
    for idx, step in enumerate(plan.steps):
        s_halted, s_msg = step_cap.check(idx)
        if s_halted:
            return False, s_msg
        t_halted, t_msg = time_cap.check()
        if t_halted:
            return False, t_msg
        if not step_executor(step):
            return False, f"Step {step.step_id} ({step.kind}) failed."
    return True, f"Completed {len(plan.steps)} step(s)."
