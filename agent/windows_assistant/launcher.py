"""
agent/windows_assistant/launcher.py — Allowlisted Windows launcher + offline intent fallback.

Pipeline:
1. Built-in help/exit handling.
2. Safety gate FIRST on raw text (blocks shell operators, flags, destructive keywords before matching/ML).
3. Exact Stage 1 allowlist rule matching.
4. Optional offline scikit-learn classifier fallback (only when trained model exists and confidence >= threshold).
5. Unknown-command JSONL logger when neither rule nor confident ML model resolves an allowlisted intent.
6. policy.py ALLOW / CONFIRM / BLOCK gate + WindowsUIABackend.launch_process(..., shell=False).
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Callable, Dict, Optional, Tuple

from agent.platform.windows_uia import WindowsUIABackend
from agent.safety import policy
from agent.windows_assistant.calc_task import run_calculator_expression
from agent.windows_assistant.gmail_draft import compose_gmail_draft, open_gmail_draft
from agent.windows_assistant.doc_search import (
    DEFAULT_DOCS_DB_PATH,
    DEFAULT_DOCS_WORKSPACE,
    DocSearchIndex,
)
from agent.windows_assistant.intent_model import (
    DEFAULT_MIN_CONFIDENCE,
    DEFAULT_MODEL_PATH,
    load_optional_classifier,
)
from agent.windows_assistant.memory import DEFAULT_MEMORY_DB_PATH, MemoryStore, redact_secrets
from agent.windows_assistant.planner import build_task_plan
from agent.windows_assistant.ui_actions import (
    draft_note_in_notepad,
    focus_allowed_window,
    list_open_windows,
    probe_windows_backends,
)
from agent.windows_assistant.verifier import (
    DEFAULT_OUTCOMES_LOG_PATH,
    FAILED,
    list_running_processes,
    log_action_outcome,
    verify_launch,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_UNKNOWN_LOG_PATH = REPO_ROOT / "data" / "unknown_commands.jsonl"

_DANGEROUS_SYNTAX_RE = re.compile(r"([&|;><`$%]|\.\.|/(?:c|k)\b)", re.IGNORECASE)
_POLITE_PREFIXES = ("please ", "can you ", "could you ", "would you ")
_HELP_PHRASES = {"help", "commands", "status", "what can you do", "?"}
_EXIT_PHRASES = {"exit", "quit", "bye", "q"}


@dataclass(frozen=True)
class CommandSpec:
    """Allowlisted Stage 1/2 Windows launch target."""

    intent: str
    executable: str
    app: str
    description: str
    requires_confirm: bool = False
    aliases: Tuple[str, ...] = ()


@dataclass
class CommandOutcome:
    """Structured result returned by handle_command()."""

    ok: bool
    status: str  # launched, dry_run, help, exit, empty, blocked, cancelled, unknown, error
    message: str
    intent: Optional[str] = None
    executable: Optional[str] = None
    decision: Optional[str] = None
    route_source: Optional[str] = None  # builtin, rule, model, blocked, unknown
    confidence: Optional[float] = None
    verification_status: Optional[str] = None
    pid: Optional[int] = None
    logged_unknown: bool = False
    log_path: Optional[str] = None


COMMAND_SPECS: Dict[str, CommandSpec] = {
    "open_notepad": CommandSpec(
        intent="open_notepad",
        executable="notepad.exe",
        app="notepad",
        description="Open Windows Notepad",
        requires_confirm=False,
        aliases=(
            "open notepad",
            "launch notepad",
            "start notepad",
            "run notepad",
            "notepad",
            "open text editor",
            "text editor",
        ),
    ),
    "open_calculator": CommandSpec(
        intent="open_calculator",
        executable="calc.exe",
        app="calculator",
        description="Open Windows Calculator",
        requires_confirm=False,
        aliases=(
            "open calculator",
            "open calc",
            "launch calculator",
            "launch calc",
            "start calculator",
            "start calc",
            "run calculator",
            "run calc",
            "calculator",
            "calc",
        ),
    ),
    "open_explorer": CommandSpec(
        intent="open_explorer",
        executable="explorer.exe",
        app="explorer",
        description="Open Windows File Explorer",
        requires_confirm=False,
        aliases=(
            "open explorer",
            "open file explorer",
            "open files",
            "launch explorer",
            "launch file explorer",
            "start explorer",
            "start file explorer",
            "file explorer",
            "explorer",
        ),
    ),
    "open_cmd": CommandSpec(
        intent="open_cmd",
        executable="cmd.exe",
        app="cmd",
        description="Open Command Prompt in its own window (requires [y/N] confirmation)",
        requires_confirm=True,
        aliases=(
            "open cmd",
            "open command prompt",
            "launch cmd",
            "launch command prompt",
            "start cmd",
            "start command prompt",
            "run cmd",
            "run command prompt",
            "cmd",
            "command prompt",
        ),
    ),
}

_ALIAS_TO_INTENT: Dict[str, str] = {
    alias: spec.intent for spec in COMMAND_SPECS.values() for alias in spec.aliases
}


def _normalize_phrase(raw_text: str) -> str:
    """Normalizes spacing, casing, trailing punctuation, and polite prefixes without dropping arguments."""
    cleaned = " ".join((raw_text or "").strip().lower().split()).rstrip(".!?")
    for prefix in _POLITE_PREFIXES:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    if cleaned.endswith(" please"):
        cleaned = cleaned[: -len(" please")].strip()
    return cleaned


def check_dangerous_input(raw_text: str) -> Optional[str]:
    """Returns block reason if input contains shell metacharacters, flags, or blocked policy keywords."""
    text = (raw_text or "").strip()
    if not text:
        return None
    syntax_match = _DANGEROUS_SYNTAX_RE.search(text)
    if syntax_match:
        return f"Blocked unsafe shell syntax or flag matching '{syntax_match.group(1)}'"

    decision, reason = policy.check_action({"action": "launch", "command": text}, context={})
    if decision == policy.PolicyDecision.BLOCK:
        return reason
    return None


def match_command(raw_text: str) -> Optional[CommandSpec]:
    """Strictly matches normalized user text to an allowlisted CommandSpec."""
    normalized = _normalize_phrase(raw_text)
    intent = _ALIAS_TO_INTENT.get(normalized)
    if intent is None:
        return None
    return COMMAND_SPECS[intent]


def log_unknown_command(
    raw_text: str,
    log_path: Path = DEFAULT_UNKNOWN_LOG_PATH,
) -> Path:
    """Appends a clean JSONL row for future offline scikit-learn intent dataset labeling."""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "text": redact_secrets(raw_text.strip()),
        "label": "",
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def format_help_text() -> str:
    """Formats the list of allowlisted Windows commands."""
    lines = ["Allowed Windows commands:"]
    for spec in COMMAND_SPECS.values():
        confirm_tag = " [requires confirmation]" if spec.requires_confirm else ""
        lines.append(f"  - {spec.aliases[0]:<18} -> {spec.executable}{confirm_tag}")
    lines.append("  - remember k = v     -> save a local non-secret fact in SQLite")
    lines.append("  - recall k / memory list / forget k / memory clear / history")
    lines.append("  - index docs / search <query>  -> offline FTS5 workspace search")
    lines.append("  - list windows / focus <app> / draft note <text>  -> guarded UI")
    lines.append("  - help / status      -> show this command list")
    lines.append("  - exit / quit / q    -> close the assistant CLI")
    return "\n".join(lines)


def _try_ui_command(
    stripped: str,
    *,
    dry_run: bool,
    interactive: bool,
    confirm_fn: Optional[Callable[[Any, str], bool]] = None,
    backend: Optional[WindowsUIABackend],
) -> Optional[CommandOutcome]:
    lower = stripped.lower()
    if not (
        lower in {"list windows", "windows", "probe windows uia"}
        or lower.startswith("focus ")
        or lower.startswith("draft note ")
    ):
        return None

    if dry_run:
        return CommandOutcome(
            ok=True,
            status="dry_run",
            intent="ui_action",
            decision="ALLOW",
            route_source="builtin",
            message=f"[DRY-RUN] Would run Stage 6 UI action {stripped!r}.",
        )

    if lower in {"list windows", "windows"}:
        res = list_open_windows()
        return CommandOutcome(ok=res.ok, status="ui_action", intent="list_windows", decision="ALLOW", route_source="builtin", verification_status=res.status, message=res.message)

    if lower == "probe windows uia":
        info = probe_windows_backends()
        return CommandOutcome(ok=True, status="ui_action", intent="probe_windows_uia", decision="ALLOW", route_source="builtin", message=json.dumps(info, indent=2))

    if lower.startswith("focus "):
        target = stripped[len("focus "):].strip()
        res = focus_allowed_window(target)
        return CommandOutcome(
            ok=res.ok,
            status="ui_action" if res.ok else ("blocked" if res.status == "BLOCKED" else "error"),
            intent="focus_window",
            decision=res.status if res.status == "BLOCKED" else "ALLOW",
            route_source="builtin",
            verification_status=res.status,
            message=res.message,
        )

    text = stripped[len("draft note "):].strip()
    ui_confirm = (lambda r: confirm_fn(text, r)) if confirm_fn is not None else None
    res = draft_note_in_notepad(text, interactive=interactive, confirm_fn=ui_confirm, backend=backend)
    return CommandOutcome(
        ok=res.ok,
        status="ui_action" if res.ok else ("cancelled" if res.status == "CANCELLED" else ("blocked" if res.status == "BLOCKED" else "error")),
        intent="draft_note",
        decision="CONFIRM" if res.status in {"VERIFIED", "CANCELLED"} else res.status,
        route_source="builtin",
        verification_status=res.status,
        message=res.message,
    )


def _try_doc_command(
    stripped: str,
    *,
    docs_dir: Optional[Path],
    docs_db_path: Optional[Path],
    dry_run: bool,
) -> Optional[CommandOutcome]:
    lower = stripped.lower()
    if not (lower == "index docs" or lower.startswith("search ")):
        return None

    ws = docs_dir or DEFAULT_DOCS_WORKSPACE
    db = docs_db_path or DEFAULT_DOCS_DB_PATH
    if dry_run:
        return CommandOutcome(
            ok=True,
            status="dry_run",
            intent="doc_search",
            decision="ALLOW",
            route_source="builtin",
            message=f"[DRY-RUN] Would run document command {stripped!r} in {ws} (index={db}).",
        )

    try:
        idx = DocSearchIndex(workspace_dir=ws, db_path=db)
    except ValueError as e:
        return CommandOutcome(ok=False, status="blocked", intent="doc_search", decision="BLOCK", route_source="builtin", message=f"[BLOCKED] {e}")

    if lower == "index docs":
        s = idx.index_docs()
        return CommandOutcome(
            ok=True,
            status="doc_search",
            intent="index_docs",
            decision="ALLOW",
            route_source="builtin",
            message=(
                f"Indexed workspace {s.workspace}: new={s.indexed}, updated={s.updated}, "
                f"unchanged={s.unchanged}, removed={s.removed}, total={s.total}."
            ),
        )

    query = stripped[len("search "):].strip()
    if lower.startswith("search docs "):
        query = stripped[len("search docs "):].strip()
    if not query:
        return CommandOutcome(ok=False, status="doc_search", intent="doc_search", route_source="builtin", message="Usage: search <query>")

    if idx.count_indexed() == 0:
        return CommandOutcome(
            ok=True,
            status="doc_search",
            intent="search_docs",
            decision="ALLOW",
            route_source="builtin",
            message=f"No indexed documents yet. Add .txt/.md files in {ws} and run 'index docs'.",
        )

    hits = idx.search(query)
    if not hits:
        return CommandOutcome(ok=True, status="doc_search", intent="search_docs", decision="ALLOW", route_source="builtin", message=f"No matches found for {query!r}.")

    lines = [f"Found {len(hits)} document match(es) for {query!r}:"]
    for i, h in enumerate(hits, start=1):
        lines.append(f"  {i}. {h.rel_path}: {h.snippet}")
    return CommandOutcome(ok=True, status="doc_search", intent="search_docs", decision="ALLOW", route_source="builtin", message="\n".join(lines))


_GMAIL_DRAFT_RE = re.compile(
    r"^(?:open\s+gmail\s+and\s+)?(?:write|draft|compose)\s+(?:an?\s+)?(?:e?mail)\s+to\s+([A-Za-z0-9._-]+)(?:\s+(?:about|regarding|for)\s+(.+))?$",
    re.IGNORECASE,
)


def _try_contact_or_gmail_command(
    stripped: str,
    *,
    memory_path: Optional[Path],
    dry_run: bool,
) -> Optional[CommandOutcome]:
    lower = stripped.lower()
    db_target = memory_path or DEFAULT_MEMORY_DB_PATH

    if lower.startswith("add contact "):
        parts = stripped[len("add contact "):].strip().split()
        if len(parts) != 2:
            return CommandOutcome(ok=False, status="contacts", intent="add_contact", route_source="builtin", message="Usage: add contact <name> <email>")
        name, email = parts
        if dry_run:
            return CommandOutcome(ok=True, status="dry_run", intent="add_contact", decision="ALLOW", route_source="builtin", message=f"[DRY-RUN] Would save contact '{name}' <{email}>.")
        ok, msg = MemoryStore(db_target).add_contact(name, email)
        return CommandOutcome(ok=ok, status="contacts", intent="add_contact", decision="ALLOW" if ok else "BLOCK", route_source="builtin", message=msg)

    if lower == "contacts":
        if dry_run:
            return CommandOutcome(ok=True, status="dry_run", intent="contacts", decision="ALLOW", route_source="builtin", message="[DRY-RUN] Would list saved contacts.")
        rows = MemoryStore(db_target).list_contacts()
        if not rows:
            return CommandOutcome(ok=True, status="contacts", intent="contacts", decision="ALLOW", route_source="builtin", message="No contacts saved yet. Use: add contact <name> <email>")
        lines = ["Saved contacts:"] + [f"  - {n} <{e}>" for n, e in rows]
        return CommandOutcome(ok=True, status="contacts", intent="contacts", decision="ALLOW", route_source="builtin", message="\n".join(lines))

    if lower.startswith("remove contact "):
        name = stripped[len("remove contact "):].strip()
        if dry_run:
            return CommandOutcome(ok=True, status="dry_run", intent="remove_contact", decision="ALLOW", route_source="builtin", message=f"[DRY-RUN] Would remove contact '{name}'.")
        removed = MemoryStore(db_target).remove_contact(name)
        return CommandOutcome(ok=removed, status="contacts", intent="remove_contact", decision="ALLOW", route_source="builtin", message=f"Removed contact '{name}'." if removed else f"No contact named '{name}'.")

    m = _GMAIL_DRAFT_RE.match(stripped)
    if not m:
        return None

    target_name = m.group(1).strip()
    topic = (m.group(2) or "quick note").strip()
    matches = MemoryStore(db_target).lookup_contacts(target_name)
    if not matches:
        return CommandOutcome(ok=False, status="contacts", intent="gmail_draft", route_source="builtin", message=f"No contact found for '{target_name}'. Add one with: add contact {target_name} <email>")
    if len(matches) > 1:
        names = ", ".join(n for n, _ in matches)
        return CommandOutcome(ok=False, status="contacts", intent="gmail_draft", route_source="builtin", message=f"Ambiguous contact '{target_name}': {names}. Please use the exact contact name.")

    rec_name, rec_email = matches[0]
    draft = compose_gmail_draft(to_email=rec_email, recipient_name=rec_name, topic=topic)
    if not draft.ok:
        return CommandOutcome(ok=False, status="blocked", intent="gmail_draft", decision="BLOCK", route_source="builtin", message=f"[BLOCKED] {draft.error}")

    if dry_run:
        note = " (truncated to fit URL limit)" if draft.truncated else ""
        return CommandOutcome(ok=True, status="dry_run", intent="gmail_draft", decision="ALLOW", route_source="builtin", message=f"[DRY-RUN] Would open Gmail DRAFT (never auto-sent) to {draft.to} | su={draft.subject!r}{note}")

    opened = open_gmail_draft(draft)
    note = " Body was truncated to fit URL length cap." if draft.truncated else ""
    return CommandOutcome(
        ok=opened,
        status="gmail_draft" if opened else "error",
        intent="gmail_draft",
        decision="ALLOW",
        route_source="builtin",
        message=(f"Opened Gmail draft tab for {draft.to} (draft-only; review and send manually).{note}" if opened else "[FAILED] Could not open browser for Gmail draft."),
    )


def _try_memory_command(
    stripped: str,
    *,
    memory_path: Optional[Path],
    dry_run: bool,
) -> Optional[CommandOutcome]:
    lower = stripped.lower()
    if not (
        lower.startswith("remember ")
        or lower.startswith("recall ")
        or lower.startswith("forget ")
        or lower in {"memory list", "memory clear", "history"}
        or lower.startswith("history ")
    ):
        return None

    db_target = memory_path or DEFAULT_MEMORY_DB_PATH
    if dry_run:
        return CommandOutcome(
            ok=True,
            status="dry_run",
            intent="memory",
            decision="ALLOW",
            route_source="builtin",
            message=f"[DRY-RUN] Would run memory command {stripped!r} against {db_target}.",
        )

    store = MemoryStore(db_target)
    if lower.startswith("remember "):
        rest = stripped[len("remember "):].strip()
        if "=" not in rest:
            return CommandOutcome(ok=False, status="memory", intent="memory", route_source="builtin", message="Usage: remember <key> = <value>")
        k, v = rest.split("=", 1)
        ok, msg = store.remember(k, v)
        return CommandOutcome(ok=ok, status="memory", intent="memory_remember", decision="ALLOW" if ok else "BLOCK", route_source="builtin", message=msg)

    if lower.startswith("recall "):
        k = stripped[len("recall "):].strip()
        val = store.recall(k)
        msg = f"{k} = {val}" if val is not None else f"No memory stored for '{k}'."
        return CommandOutcome(ok=val is not None, status="memory", intent="memory_recall", decision="ALLOW", route_source="builtin", message=msg)

    if lower == "memory list":
        facts = store.list_facts()
        if not facts:
            return CommandOutcome(ok=True, status="memory", intent="memory_list", decision="ALLOW", route_source="builtin", message="Memory is empty.")
        lines = ["Stored memory facts:"] + [f"  - {k} = {v}" for k, v, _ in facts]
        return CommandOutcome(ok=True, status="memory", intent="memory_list", decision="ALLOW", route_source="builtin", message="\n".join(lines))

    if lower == "memory clear":
        fn, hn = store.clear_all()
        return CommandOutcome(ok=True, status="memory", intent="memory_clear", decision="ALLOW", route_source="builtin", message=f"Cleared {fn} fact(s) and {hn} history item(s).")

    if lower.startswith("forget "):
        k = stripped[len("forget "):].strip()
        removed = store.forget(k)
        msg = f"Forgot '{k}'." if removed else f"No memory stored for '{k}'."
        return CommandOutcome(ok=removed, status="memory", intent="memory_forget", decision="ALLOW", route_source="builtin", message=msg)

    limit = 10
    if lower.startswith("history "):
        arg = stripped[len("history "):].strip()
        if arg.isdigit():
            limit = max(1, min(100, int(arg)))
    rows = store.recent_history(limit=limit)
    if not rows:
        return CommandOutcome(ok=True, status="memory", intent="history", decision="ALLOW", route_source="builtin", message="No command history recorded yet.")
    lines = [f"Recent command history (last {len(rows)}):"]
    for r in rows:
        ver = f" [{r['verification_status']}]" if r.get("verification_status") else ""
        lines.append(f"  - {r['timestamp'][:19]} | {r['status']}{ver} | {r['raw_text']}")
    return CommandOutcome(ok=True, status="memory", intent="history", decision="ALLOW", route_source="builtin", message="\n".join(lines))


def _resolve_intent_with_fallback(
    stripped: str,
    *,
    classifier: Optional[Any],
    model_path: Optional[Path],
    min_confidence: Optional[float],
) -> Tuple[Optional[CommandSpec], str, Optional[float], Optional[str]]:
    """Resolves via exact rule match first, then optional offline ML model."""
    spec = match_command(stripped)
    if spec is not None:
        return spec, "rule", 1.0, None

    active_clf = classifier if classifier is not None else load_optional_classifier(model_path)
    if active_clf is None:
        return None, "unknown", None, "not in allowlist"

    pred = active_clf.predict(stripped, min_confidence=min_confidence)
    if pred.intent in COMMAND_SPECS:
        return COMMAND_SPECS[pred.intent], "model", pred.confidence, None

    reason = pred.rejected_reason or f"model predicted '{pred.raw_intent}' ({pred.confidence:.2f})"
    return None, "unknown", pred.confidence, reason


def handle_command(
    raw_text: str,
    *,
    dry_run: bool = False,
    interactive: bool = True,
    confirm_fn: Optional[Callable[[CommandSpec, str], bool]] = None,
    backend: Optional[WindowsUIABackend] = None,
    log_path: Path = DEFAULT_UNKNOWN_LOG_PATH,
    classifier: Optional[Any] = None,
    model_path: Optional[Path] = DEFAULT_MODEL_PATH,
    min_confidence: Optional[float] = DEFAULT_MIN_CONFIDENCE,
    outcome_log_path: Optional[Path] = DEFAULT_OUTCOMES_LOG_PATH,
    probe_fn: Optional[Callable[[], Dict[int, str]]] = None,
    memory_path: Optional[Path] = None,
    docs_dir: Optional[Path] = None,
    docs_db_path: Optional[Path] = None,
) -> CommandOutcome:
    """Validates, routes (rule -> optional ML fallback), safety-checks, and executes one command."""
    stripped = (raw_text or "").strip()
    if not stripped:
        return CommandOutcome(ok=True, status="empty", message="")

    normalized = _normalize_phrase(stripped)
    if normalized in _EXIT_PHRASES or stripped.lower() in _EXIT_PHRASES:
        return CommandOutcome(ok=True, status="exit", intent="exit", route_source="builtin", message="Goodbye.")
    if normalized in _HELP_PHRASES or stripped.lower() in _HELP_PHRASES:
        return CommandOutcome(
            ok=True,
            status="help",
            intent="help",
            decision="ALLOW",
            route_source="builtin",
            message=format_help_text(),
        )

    # 1. Pre-match danger filter ALWAYS runs before rule matching or ML model inference.
    block_reason = check_dangerous_input(stripped)
    if block_reason:
        msg = f"[BLOCKED] {block_reason}"
        if dry_run:
            msg += f" | input={stripped!r} | safety=BLOCK | route=blocked | decision=BLOCK"
        if memory_path is not None and not dry_run:
            MemoryStore(memory_path).record_history(stripped, None, "blocked", "BLOCK")
        return CommandOutcome(
            ok=False,
            status="blocked",
            decision="BLOCK",
            route_source="blocked",
            message=msg,
        )

    cg_outcome = _try_contact_or_gmail_command(stripped, memory_path=memory_path, dry_run=dry_run)
    if cg_outcome is not None:
        return cg_outcome

    mem_outcome = _try_memory_command(stripped, memory_path=memory_path, dry_run=dry_run)
    if mem_outcome is not None:
        return mem_outcome

    doc_outcome = _try_doc_command(stripped, docs_dir=docs_dir, docs_db_path=docs_db_path, dry_run=dry_run)
    if doc_outcome is not None:
        if memory_path is not None and not dry_run:
            MemoryStore(memory_path).record_history(stripped, doc_outcome.intent, doc_outcome.status)
        return doc_outcome

    ui_outcome = _try_ui_command(
        stripped,
        dry_run=dry_run,
        interactive=interactive,
        confirm_fn=confirm_fn,
        backend=backend,
    )
    if ui_outcome is not None:
        if memory_path is not None and not dry_run:
            MemoryStore(memory_path).record_history(stripped, ui_outcome.intent, ui_outcome.status, ui_outcome.verification_status)
        return ui_outcome

    # Optional Stage 9 compound calculator flow: "open calculator and do <expr>"
    plan = build_task_plan(
        stripped,
        danger_check_fn=check_dangerous_input,
        match_launch_fn=lambda c: (match_command(c).intent if match_command(c) is not None else None),
    )
    if plan.ok and len(plan.steps) == 2 and plan.steps[0].kind == "launch" and plan.steps[0].target == "open_calculator" and plan.steps[1].kind == "calc_eval":
        expr_text = plan.steps[1].target
        if dry_run:
            return CommandOutcome(
                ok=True,
                status="dry_run",
                intent="calc_eval",
                executable="calc.exe",
                decision="ALLOW",
                route_source="planner",
                message=f"[DRY-RUN] Would open calc.exe and evaluate {expr_text!r} via UIA.",
            )

        def _ensure_calc() -> Tuple[bool, str]:
            launch_res = handle_command(
                "open calculator",
                dry_run=False,
                interactive=interactive,
                confirm_fn=confirm_fn,
                backend=backend,
                log_path=log_path,
                outcome_log_path=outcome_log_path,
                probe_fn=probe_fn,
                model_path=None,
            )
            return launch_res.ok, launch_res.message

        c_res = run_calculator_expression(expr_text, ensure_calc_open_fn=_ensure_calc)
        if memory_path is not None:
            MemoryStore(memory_path).record_history(stripped, "calc_eval", "calc" if c_res.ok else "error", c_res.status)
        return CommandOutcome(
            ok=c_res.ok,
            status="calc" if c_res.ok else "error",
            intent="calc_eval",
            executable="calc.exe",
            decision="ALLOW",
            route_source="planner",
            verification_status=c_res.status,
            message=c_res.message,
        )

    # 2. Exact rule matching first, then optional offline scikit-learn classifier fallback.
    spec, route_source, confidence, unknown_reason = _resolve_intent_with_fallback(
        stripped,
        classifier=classifier,
        model_path=model_path,
        min_confidence=min_confidence,
    )
    if spec is None:
        written_path = log_unknown_command(stripped, log_path=log_path)
        detail = unknown_reason or "not in allowlist"
        msg = f"[UNKNOWN] '{stripped}' is not in the Stage 1 allowlist ({detail}; nothing launched; logged to {written_path})."
        if dry_run:
            conf_str = f", conf={confidence:.2f}" if confidence is not None else ""
            msg += f" | input={stripped!r} | safety=ALLOW | route=unknown({detail}{conf_str}) | decision=UNKNOWN"
        if memory_path is not None and not dry_run:
            MemoryStore(memory_path).record_history(stripped, "unknown", "unknown")
        return CommandOutcome(
            ok=False,
            status="unknown",
            decision="UNKNOWN",
            route_source="unknown",
            confidence=confidence,
            logged_unknown=True,
            log_path=str(written_path),
            message=msg,
        )

    # 3. Run policy gate against the resolved executable and app context.
    action = {"action": "launch", "command": spec.executable}
    p_decision, p_reason = policy.check_action(action, context={"app": spec.app})
    if p_decision == policy.PolicyDecision.BLOCK:
        return CommandOutcome(
            ok=False,
            status="blocked",
            intent=spec.intent,
            executable=spec.executable,
            decision="BLOCK",
            route_source=route_source,
            confidence=confidence,
            message=f"[BLOCKED] {p_reason}",
        )

    needs_confirm = (p_decision == policy.PolicyDecision.CONFIRM) or spec.requires_confirm
    if needs_confirm:
        reason = p_reason if p_decision == policy.PolicyDecision.CONFIRM else f"Explicit confirmation required for {spec.executable}"
        if confirm_fn is not None:
            approved = bool(confirm_fn(spec, reason))
        else:
            approved = policy.request_human_confirmation(action, reason, interactive=interactive)
        if not approved:
            if memory_path is not None and not dry_run:
                MemoryStore(memory_path).record_history(stripped, spec.intent, "cancelled", "CONFIRM")
            return CommandOutcome(
                ok=False,
                status="cancelled",
                intent=spec.intent,
                executable=spec.executable,
                decision="CONFIRM",
                route_source=route_source,
                confidence=confidence,
                message=f"[CANCELLED] User denied launch of {spec.executable}.",
            )

    decision_str = p_decision.value if p_decision != policy.PolicyDecision.ALLOW else ("CONFIRM" if needs_confirm else "ALLOW")
    route_label = (
        f"model({spec.intent}, conf={confidence:.2f})"
        if route_source == "model" and confidence is not None
        else f"rule({spec.intent})"
    )

    if dry_run:
        console_note = (
            f" (creationflags={getattr(subprocess, 'CREATE_NEW_CONSOLE', 0)})"
            if spec.executable == "cmd.exe"
            else ""
        )
        return CommandOutcome(
            ok=True,
            status="dry_run",
            intent=spec.intent,
            executable=spec.executable,
            decision=decision_str,
            route_source=route_source,
            confidence=confidence,
            message=(
                f"[DRY-RUN] Would launch {spec.executable}{console_note} "
                f"| input={stripped!r} | safety=ALLOW | route={route_label} | decision={decision_str}."
            ),
        )

    launcher = backend or WindowsUIABackend()
    probe = probe_fn or list_running_processes
    try:
        pre_pids = set(probe().keys())
    except PermissionError as e:
        pre_pids = set()
        res = {"ok": False, "error": f"permission denied probing process list: {e}"}
    except Exception:
        pre_pids = set()
        res = None
    else:
        res = None

    if res is None:
        res = launcher.launch_process(spec.executable)

    ver = verify_launch(
        spec.executable,
        res,
        process=getattr(launcher, "last_process", None),
        pre_pids=pre_pids,
        probe_fn=probe_fn,
    )
    should_log_outcome = outcome_log_path is not None and (
        outcome_log_path != DEFAULT_OUTCOMES_LOG_PATH
        or ver.pid is not None
        or ver.status == FAILED
    )
    if should_log_outcome:
        log_action_outcome(
            raw_text=stripped,
            intent=spec.intent,
            executable=spec.executable,
            decision=decision_str,
            verification_status=ver.status,
            pid=ver.pid,
            reason=ver.reason,
            log_path=outcome_log_path,
        )

    if memory_path is not None:
        MemoryStore(memory_path).record_history(
            stripped,
            spec.intent,
            "error" if ver.status == FAILED else "launched",
            ver.status,
        )

    if ver.status == FAILED:
        return CommandOutcome(
            ok=False,
            status="error",
            intent=spec.intent,
            executable=spec.executable,
            decision=decision_str,
            route_source=route_source,
            confidence=confidence,
            verification_status=ver.status,
            pid=ver.pid,
            message=f"[FAILED] {spec.executable}: {ver.reason}",
        )

    return CommandOutcome(
        ok=True,
        status="launched",
        intent=spec.intent,
        executable=spec.executable,
        decision=decision_str,
        route_source=route_source,
        confidence=confidence,
        verification_status=ver.status,
        pid=ver.pid,
        message=f"[{ver.status}] {spec.executable} ({ver.reason}; intent={spec.intent}, source={route_label}, policy={decision_str}).",
    )
